"""Step 18 (read-only diagnostic): is the learned DISTANCE weight biased, and why?

Run:  python step18_distance_bias.py
Reads:  outputs/candidates.csv, outputs/learner_results.csv, outputs/learner_weights.csv
Writes: outputs/diagnostics/distance_bias.csv  (one row per repeat x profile)

For medium noise, 100% training data, every repeat (seeds 0-9) and profile 1-8:
  1. the C chosen by step 11 and the learned distance weight (rescaled to sum 1 over varying features)
  2. the same fit with C fixed at 1000 (the weakest regularisation in the grid)
  3. a fit on the LOW-noise choices (tau 0.02) with C = 1000
  4. correlation between the distance difference and each other feature difference, over the training comparisons
The data, split, reference values and simulated choices are rebuilt exactly as step 11 builds them (same seeds),
and fit 1 is checked against the saved step 11 outputs before anything is reported.
"""
import os
import warnings

os.environ.pop("CONFIG_OVERRIDES", None)          # always the main run

import numpy as np                                # noqa: E402
import pandas as pd                               # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import log_loss              # noqa: E402

import config                                     # noqa: E402
from common import ban_key, split_journeys        # noqa: E402
from profiles import PROFILES                     # noqa: E402
from step11_learner import C_GRID, FEATURES, N_REPEATS, NOISE, SPLIT, Cands  # noqa: E402

warnings.filterwarnings("ignore")
OUT = config.OUTPUTS / "diagnostics"
NOISE_NAMES = list(NOISE)                         # index = the ni used in step 11's random seeds


def choices(seed, pid, nname, du):
    ni = NOISE_NAMES.index(nname)
    tau = NOISE[nname]
    return (np.random.default_rng([seed, pid, ni]).random(len(du)) < 1 / (1 + np.exp(-du / tau))).astype(int)


def train_order(seed, pid, nname, m_tr):
    ni = NOISE_NAMES.index(nname)
    return np.random.default_rng([seed, pid, ni, 99]).permutation(np.where(m_tr)[0])


def fit(X, y, C):
    return LogisticRegression(C=C, fit_intercept=False, max_iter=1000).fit(X, y).coef_[0]


def fit_select(dX, y, sub, m_va):
    """Step 11's C selection: lowest validation log-loss over C_GRID (first C wins a tie)."""
    best = None
    for C in C_GRID:
        m = LogisticRegression(C=C, fit_intercept=False, max_iter=1000).fit(dX[sub], y[sub])
        if m_va.any() and len(np.unique(y[m_va])) == 2:
            loss = log_loss(y[m_va], m.predict_proba(dX[m_va])[:, 1], labels=[0, 1])
        else:
            loss = log_loss(y[sub], m.predict_proba(dX[sub])[:, 1], labels=[0, 1])
        if best is None or loss < best[0]:
            best = (loss, C, m.coef_[0].copy())
    return best[1], best[2]


def rescaled(beta, varying):
    w = np.clip(-beta[varying], 0, None)
    return w / w.sum() if w.sum() > 0 else np.full(varying.sum(), np.nan)


def main():
    cand = pd.read_csv(config.OUTPUTS / "candidates.csv")
    sets = {key: Cands(g) for key, g in cand.groupby("ban_set")}
    all_ods = np.array(sorted(cand["od_id"].unique()))
    LR = pd.read_csv(config.OUTPUTS / "learner_results.csv")
    LW = pd.read_csv(config.OUTPUTS / "learner_weights.csv")
    saved_C = LR[(LR.noise == "medium") & (LR.train_frac == 1.0)].set_index(["seed", "profile"])["C"]
    saved_w = LW[(LW.noise == "medium") & (LW.feature == "distance")].set_index(["seed", "profile"])["learned_weight"]

    rows = []
    for seed in range(N_REPEATS):
        train, val, test = split_journeys(all_ods, seed, SPLIT)
        ref = np.max([S.R[np.isin(S.od, train)].max(axis=0) for S in sets.values()], axis=0)
        ref = np.where(ref > 0, ref, 1.0)
        for pid, p in PROFILES.items():
            S = sets[ban_key(p["bans"])]
            X = np.minimum(S.R / ref, 1.0)
            dX = X[S.I] - X[S.J]
            w = np.array([p["weights"].get(f, 0.0) for f in FEATURES])
            du = -(dX @ w)
            m_tr, m_va = np.isin(S.OD, train), np.isin(S.OD, val)
            varying = dX[m_tr].std(axis=0) > 1e-12
            vf = [f for f, v in zip(FEATURES, varying) if v]
            di = vf.index("distance")
            w_true = (w[varying] / w[varying].sum())[di]

            y_med = choices(seed, pid, "medium", du)
            sub_med = train_order(seed, pid, "medium", m_tr)          # 100% training = all, in step 11's order
            C_sel, beta_sel = fit_select(dX, y_med, sub_med, m_va)
            w1 = rescaled(beta_sel, varying)[di]
            w2 = rescaled(fit(dX[sub_med], y_med[sub_med], 1000), varying)[di]
            y_low = choices(seed, pid, "low", du)
            sub_low = train_order(seed, pid, "low", m_tr)
            w3 = rescaled(fit(dX[sub_low], y_low[sub_low], 1000), varying)[di]

            row = dict(seed=seed, profile=pid, n_train_comparisons=int(m_tr.sum()), varying=",".join(vf),
                       true_distance_weight=w_true, C_chosen=C_sel, C_saved_step11=saved_C[(seed, pid)],
                       w_dist_chosenC_medium=w1, w_dist_saved_step11=saved_w[(seed, pid)],
                       w_dist_C1000_medium=w2, w_dist_C1000_low=w3)
            d0 = dX[m_tr, 0]
            for k, f in enumerate(FEATURES[1:], start=1):
                row[f"corr_dist_{f}"] = float(np.corrcoef(d0, dX[m_tr, k])[0, 1]) if varying[k] else np.nan
            rows.append(row)

    df = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "distance_bias.csv", index=False)

    # replication check: fit 1 must reproduce step 11
    c_ok = (df.C_chosen == df.C_saved_step11).mean()
    w_err = (df.w_dist_chosenC_medium - df.w_dist_saved_step11).abs().max()
    print(f"Replication of step 11 (medium, 100%): C identical in {100 * c_ok:.1f}% of {len(df)} fits; "
          f"largest distance-weight difference {w_err:.2e}")

    print("\nChosen C (count of repeats), medium noise, 100% training:")
    print(pd.crosstab(df.profile, df.C_chosen).to_string())

    pd.set_option("display.width", 200)
    print("\nMean over 10 repeats (weights rescaled over varying features; correlations over training comparisons)")
    for pid, g in df.groupby("profile"):
        t = pd.DataFrame({
            "value": [g.true_distance_weight.iloc[0], g.w_dist_chosenC_medium.mean(), g.w_dist_C1000_medium.mean(),
                      g.w_dist_C1000_low.mean(), g.corr_dist_gradient.mean(), g.corr_dist_steps.mean(),
                      g.corr_dist_kerb.mean()],
            "sd_repeats": [np.nan, g.w_dist_chosenC_medium.std(), g.w_dist_C1000_medium.std(), g.w_dist_C1000_low.std(),
                           g.corr_dist_gradient.std(), g.corr_dist_steps.std(), g.corr_dist_kerb.std()]},
            index=["true distance weight (rescaled)", "1. learned, chosen C, medium",
                   "2. learned, C=1000, medium", "3. learned, C=1000, low noise",
                   "4. corr(d distance, d gradient)", "4. corr(d distance, d steps)", "4. corr(d distance, d kerb)"])
        print(f"\nProfile {pid}: {PROFILES[pid]['name']}  (varying: {g.varying.iloc[0]}; "
              f"{int(g.n_train_comparisons.mean())} training comparisons on average)")
        print(t.round(3).to_string(na_rep="n/a"))
    print(f"\nsaved {OUT.relative_to(config.ROOT)}/distance_bias.csv")


if __name__ == "__main__":
    main()
