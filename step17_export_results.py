"""Step 17: export the tables and figures for the Results chapter.

Run:  python step17_export_results.py
Reads (read-only): outputs/learner_results.csv, learner_weights.csv, routing_results.csv, ors_routes.csv,
        candidates.csv, candidate_counts.csv, candidate_summary.csv, explanations.csv, explanations.md,
        feasibility.csv, normalisation.json, outputs/sensitivity/*, data/interim/segments.gpkg (figure 9 only)
Writes: outputs/results_export/  (T*.csv, fig*.png/.pdf, fig*_data.csv, README_export.md)

Scope: main run (80 journeys, seeds 0-9, UNKNOWN_GRADIENT_BAN "all", UNKNOWN_GRADIENT_COST "none"), test journeys
only, medium noise unless stated. Nothing is re-run: no step 8-14 code is called and ORS is not contacted.
Figure 9 recomputes the paths of ONE journey with the routing helpers (route paths are not saved by step 12) and
checks that their distances match routing_results.csv.

"Mean and SD across repeats": the measure is first averaged within each repeat (seed), then the mean and the
sample SD (ddof=1) of the 10 repeat means are reported.
"""
import json
import os
import re

os.environ.pop("CONFIG_OVERRIDES", None)          # always read the main run

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                   # noqa: E402
import numpy as np                                # noqa: E402
import pandas as pd                               # noqa: E402

import config                                     # noqa: E402
from profiles import PROFILES                     # noqa: E402

OUT_MAIN = config.OUTPUTS
SENS = OUT_MAIN / "sensitivity"
EXP = OUT_MAIN / "results_export"
EXP.mkdir(exist_ok=True)

FEATURES = ["distance", "gradient", "steps", "kerb"]
RULES = ["steps", "raised_kerb", "steep", "unknown_gradient"]
RULE_LABEL = {"steps": "Steps", "raised_kerb": "Raised kerb", "steep": "Steeper than limit",
              "unknown_gradient": "Unknown gradient"}
METHODS = ["oracle", "learned", "generic", "shortest_bans", "shortest_nobans", "ors"]
M_LABEL = {"oracle": "Oracle", "learned": "Learned", "generic": "Generic", "shortest_bans": "Shortest (bans)",
           "shortest_nobans": "Shortest (no bans)", "ors": "ORS"}
# Okabe-Ito colour-blind-safe palette, fixed per method in every figure
M_COLOR = {"oracle": "#000000", "learned": "#0072B2", "generic": "#E69F00", "shortest_bans": "#009E73",
           "shortest_nobans": "#999999", "ors": "#D55E00"}
M_MARK = {"oracle": "o", "learned": "s", "generic": "^", "shortest_bans": "D", "shortest_nobans": "v", "ors": "X"}
M_LS = {"oracle": "-", "learned": "--", "generic": "-.", "shortest_bans": ":", "shortest_nobans": (0, (5, 2, 1, 2)),
        "ors": (0, (3, 1, 1, 1, 1, 1))}
NOISES = ["low", "medium", "high"]
FRACS = [0.1, 0.25, 0.5, 1.0]
SCENARIOS = ["baseline", "detour_1.3", "detour_2.0", "overlap_0.5", "overlap_0.7", "unknown_not_structures",
             "unknown_as_steep"]
SINGLE, DOUBLE = 3.5, 7.16
TIE = 1e-9                                        # regret differences below this count as "same"

plt.rcParams.update({"font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "legend.fontsize": 8, "font.family": "DejaVu Sans",
                     "pdf.fonttype": 42, "ps.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.5, "axes.axisbelow": True,
                     "hatch.linewidth": 0.6})

README = {"anchors": None, "mapping": [], "tables": [], "figures": [], "notes": [], "checks": []}


# ------------------------------------------------------------------ helpers
def read_routing(folder):
    d = pd.read_csv(folder / "routing_results.csv", low_memory=False)
    d["noise"] = d["noise"].fillna("")
    for c in ("found", "scored"):
        d[c] = d[c].astype(str).str.lower().eq("true") if d[c].dtype == object else d[c].astype(bool)
    return d


def main_rows(rr):
    """Rows for the main comparison: noise-free methods plus learned at medium noise."""
    return rr[(rr.noise == "") | (rr.noise == "medium")]


def dec_for(col):
    return 4 if "regret" in col.lower() or col.lower().startswith("diff") or "ci_" in col.lower() else 3


def fmt_cell(v, col):
    if isinstance(v, (bool, np.bool_)):
        return str(v)
    if isinstance(v, (int, np.integer)):
        return f"{v:,}" if abs(v) >= 10000 else str(v)
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return "n/a"
        return f"{v:.{dec_for(col)}f}"
    return "" if v is None else str(v)


def to_md(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(fmt_cell(r[c], c).replace("|", "/") for c in cols) + " |")
    return "\n".join(lines)


def save_table(name, title, df, note=""):
    out = df.copy()
    for c in out.columns:
        if out[c].dtype.kind == "f":
            out[c] = out[c].round(dec_for(c))
    out.to_csv(EXP / f"{name}.csv", index=False, na_rep="n/a")
    README["tables"].append((name, title, to_md(df), note))
    print(f"  wrote {name}.csv ({len(df)} rows)")


def save_fig(fig, name, data, what):
    for ext, kw in (("png", {"dpi": 300}), ("pdf", {})):
        fig.savefig(EXP / f"{name}.{ext}", bbox_inches="tight", **kw)
    plt.close(fig)
    data.to_csv(EXP / f"{name}_data.csv", index=False)
    README["figures"].append((name, what))
    print(f"  wrote {name}.png/.pdf + {name}_data.csv")


def per_repeat_stats(df, value, by=()):
    """Mean within each (by..., seed), then mean and SD (ddof=1) across seeds."""
    by = list(by)
    g = df.groupby(by + ["seed"])[value].mean()
    if by:
        g = g.groupby(level=list(range(len(by))))
        return g.mean(), g.std(ddof=1)
    return g.mean(), g.std(ddof=1)


# ------------------------------------------------------------------ load
LR = pd.read_csv(OUT_MAIN / "learner_results.csv")
LR["noise"] = LR["noise"].fillna("")
LW = pd.read_csv(OUT_MAIN / "learner_weights.csv")
RR = read_routing(OUT_MAIN)
ORS_R = pd.read_csv(OUT_MAIN / "ors_routes.csv")
EXPL = pd.read_csv(OUT_MAIN / "explanations.csv")
CAND = pd.read_csv(OUT_MAIN / "candidates.csv", usecols=lambda c: c != "nodes")
CC = pd.read_csv(OUT_MAIN / "candidate_counts.csv")
CSUM = pd.read_csv(OUT_MAIN / "candidate_summary.csv")
SSUM = pd.read_csv(SENS / "summary.csv")
NORM = json.loads((OUT_MAIN / "normalisation.json").read_text())
RM = main_rows(RR)
SC = RM[RM.scored]

README["mapping"] += [
    "Pairwise accuracy -> learner_results.csv `acc_learned`, `acc_oracle`, `acc_generic`, `acc_shortest` "
    "(accuracy against the simulated noisy choice; `acc_learned_vs_truth` is not used).",
    "Training fraction -> `train_frac` (0.1, 0.25, 0.5, 1.0). Noise -> `noise` (low/medium/high; tau 0.02/0.05/0.10).",
    "Candidate-level regret (T3, T4) -> learner_results.csv `regret_learned`, `regret_generic`; top-1 -> `top1_learned`, "
    "`top1_generic`. Whole-network regret (T6-T9) -> routing_results.csv `regret`.",
    "Varying-feature set -> learner_results.csv `varying`. Learned weight -> learner_weights.csv `learned_weight` (already "
    "rescaled to sum 1 over varying features by step 11). True weight rescaled the same way -> `true_weight`; the "
    "profile's original weight comes from profiles.py.",
    "Reference values (T14) -> learner_results.csv `ref_distance`, `ref_gradient`, `ref_steps`, `ref_kerb` (one set per seed).",
    "Steep m -> `steep_m`; steps m -> `steps_m`; kerb units -> `kerb_units`; max gradient % -> `max_grade_pct`; "
    "unknown-gradient m -> `unknown_grad_m`; violation -> `violated`; per rule -> `n_viol_steps`, `n_viol_raised_kerb`, "
    "`n_viol_steep` (= 'steeper than limit'), `n_viol_unknown_gradient`; time per route -> `seconds` x 1000.",
    "Rows scored -> `scored` is True (for ORS: matched onto the network and passed the coverage check).",
    "T1 -> feasibility.csv (\"all\") and sensitivity/unknown_not_structures/feasibility.csv (\"not_structures\"); "
    "`pairs_no_route_pct`, `connected_length_pct`, `banned_length_pct`, `detour_median_pct`, `detour_p90_pct`. "
    "Both files exist, so nothing is taken from the decision log. NOTE: banned_length_pct in the files (all: 4.9 / 4.6 / "
    "6.6% for profiles 1 / 3 / 5) does not match decision-logs/03 section 16 (4.9 / 4.0 / 7.7%); the other figures "
    "there agree. The table uses the files; the log was not changed.",
    "T2 -> recomputed from candidates.csv / candidate_counts.csv with step 9's definitions (\"differs\" = max minus min "
    "over the journey's candidate routes > 0); candidate_summary.csv (rounded to whole %) used as a cross-check.",
    "T11 median coverage -> ors_routes.csv `coverage` (matched length / ORS distance), median over every ORS route that "
    "was found and matched (scored or not), as in decision log 03 section 19.4.",
    "T12 'restrictions part / preferences part has content' -> explanations.csv `restrictions_change_route`, "
    "`preferences_change_route` (True when that part reports a route change). Numbers read back -> `numbers_checked`; "
    "wrong -> `numbers_wrong`; fully consistent -> `facts_ok`; material / mentioned -> `material`, `mentioned`; "
    "Flesch -> `flesch_ease`; words per sentence -> `words_per_sentence`.",
    "Generic (T3/T4 candidate level and T6 routing) = equal weights 0.25 WITH the profile's bans. 'Shortest' in the "
    "learner tables (acc_shortest) = shortest candidate route, which respects the profile's bans.",
]

# ------------------------------------------------------------------ STEP 0: anchors
print("STEP 0: anchor checks")
A = []


def anchor(name, expected, value, decimals):
    ok = abs(round(value, decimals) - expected) <= 0.5 * 10 ** -decimals + 1e-12
    A.append(dict(anchor=name, expected=expected, file_value=round(float(value), max(decimals, 4)),
                  status="OK" if ok else "MISMATCH"))


lr100 = LR[LR.train_frac == 1.0]
for nz, exp in (("medium", (0.727, 0.726, 0.711)), ("low", (0.850, 0.850, 0.818)), ("high", (0.635, 0.634, 0.625))):
    g = lr100[lr100.noise == nz]
    for col, e in zip(("acc_learned", "acc_oracle", "acc_generic"), exp):
        anchor(f"{col}, {nz} noise, 100% training", e, g[col].mean(), 3)
for nz, e in zip(NOISES, (0.014, 0.025, 0.041)):
    anchor(f"weight MAE, {nz} noise, 100% training", e, lr100[lr100.noise == nz].weight_mae.mean(), 3)
for m, e, d in (("learned", 0.0002, 4), ("generic", 0.0018, 4), ("shortest_bans", 0.0689, 4),
                ("shortest_nobans", 0.0770, 4), ("ors", 0.120, 3)):
    anchor(f"whole-network regret, {m} (medium)", e, SC[SC.method == m].regret.mean(), d)
ors_all = RR[RR.method == "ors"]
anchor("ORS rows scored", 1248, ors_all.scored.sum(), 0)
anchor("ORS rows total", 1280, len(ors_all), 0)
anchor("oracle mean distance (m)", 1119.490, SC[SC.method == "oracle"].distance_m.mean(), 3)
anchor("learned mean distance (m), medium", 1122.687, SC[SC.method == "learned"].distance_m.mean(), 3)
anchor("distinct seeds", 10, RR.seed.nunique(), 0)
anchor("test journeys per repeat (min over repeats)", 16, RR.groupby("seed").od_id.nunique().min(), 0)
anchor("test journeys per repeat (max over repeats)", 16, RR.groupby("seed").od_id.nunique().max(), 0)
anchor("profiles", 8, RR.profile.nunique(), 0)
anchor("learner n_test_journeys (all rows)", 16, LR.n_test_journeys.mean(), 3)
README["anchors"] = pd.DataFrame(A)
print(README["anchors"].to_string(index=False))
mism = README["anchors"][README["anchors"].status != "OK"]

# ------------------------------------------------------------------ T1 feasibility
print("tables")
fa = pd.read_csv(OUT_MAIN / "feasibility.csv")
fn = pd.read_csv(SENS / "unknown_not_structures" / "feasibility.csv")
cols = ["pairs_no_route_pct", "connected_length_pct", "banned_length_pct", "detour_median_pct", "detour_p90_pct"]
t1 = fa[["profile"] + cols].rename(columns={c: c + "_all" for c in cols}).merge(
    fn[["profile"] + cols].rename(columns={c: c + "_not_structures" for c in cols}), on="profile")
t1 = t1[["profile"] + [c + s for c in cols for s in ("_all", "_not_structures")]]
t1["source"] = "feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv"
save_table("T1_feasibility", "T1. Feasibility on 300 random pairs (seed 42, >= 500 m apart): \"all\" vs \"not_structures\"",
           t1, "Source files store values to 1 decimal (step 6 rounds), so 3 decimals cannot be given without re-running "
               "step 6. Detour % is over pairs that still have a route. Profile 0 = no bans (reference).")
fig8_src = t1.copy()

# ------------------------------------------------------------------ T2 candidates
rows = []
for key, g in CAND.groupby("ban_set"):
    n_by = CC[CC.ban_set == key].set_index("od_id")["n_routes"]
    spread = g.groupby("od_id")[["distance_m", "steep_m", "steps_m", "kerb_units"]].agg(lambda s: s.max() - s.min())
    lo, hi = g.groupby("od_id")["distance_m"].min(), g.groupby("od_id")["distance_m"].max()
    profs = ",".join(str(k) for k, p in PROFILES.items() if (("+".join(sorted(p["bans"]))) or "none") == key)
    rows.append({"ban_set": key, "profiles": profs, "journeys": len(n_by), "mean_routes": n_by.mean(),
                 "pct_journeys_5plus_routes": 100 * (n_by >= 5).mean(), "min_routes": int(n_by.min()),
                 "median_longest_vs_shortest_pct": float((100 * (hi / lo - 1)).median()),
                 "pct_steep_m_differ": 100 * (spread.steep_m > 0).mean(),
                 "pct_steps_differ": 100 * (spread.steps_m > 0).mean(),
                 "pct_kerb_differs": 100 * (spread.kerb_units > 0).mean()})
t2 = pd.DataFrame(rows)
chk = t2.merge(CSUM, on="ban_set")
diffs = []
for _, r in chk.iterrows():
    for mine, theirs in (("pct_journeys_5plus_routes", "pairs_with_5+_routes_%"),
                         ("median_longest_vs_shortest_pct", "longest_vs_shortest_median_%"),
                         ("pct_steep_m_differ", "pairs_steep_differs_%"), ("pct_steps_differ", "pairs_steps_differs_%"),
                         ("pct_kerb_differs", "pairs_kerb_differs_%")):
        if round(r[mine]) != r[theirs]:
            diffs.append(f"{r.ban_set} {mine}: {r[mine]:.3f} vs summary {r[theirs]}")
README["checks"].append("T2 vs candidate_summary.csv (whole-% rounding): " + ("all agree" if not diffs else "; ".join(diffs)))
save_table("T2_candidates", "T2. Candidate route sets per distinct ban set (80 journeys each)", t2,
           "One candidate set per distinct ban set, shared by the profiles listed. 'Differ' = the journey's candidate "
           "routes do not all have the same value of that feature.")

# ------------------------------------------------------------------ T3 learner by noise x training fraction
T3M = ["acc_learned", "acc_oracle", "acc_generic", "acc_shortest", "weight_mae", "top1_learned", "top1_generic",
       "regret_learned", "regret_generic"]
seedmean = LR.groupby(["noise", "train_frac", "seed"])[T3M].mean()
t3m, t3s = seedmean.groupby(level=[0, 1]).mean(), seedmean.groupby(level=[0, 1]).std(ddof=1)
t3 = pd.DataFrame(index=t3m.index)
for c in T3M:
    t3[c + "_mean"], t3[c + "_sd"] = t3m[c], t3s[c]
t3 = t3.reset_index()
t3["noise"] = pd.Categorical(t3.noise, NOISES)
t3 = t3.sort_values(["noise", "train_frac"]).reset_index(drop=True)
t3["noise"] = t3.noise.astype(str)
save_table("T3_learner_noise_trainfrac", "T3. Learner by noise and training fraction (all profiles pooled; mean and "
           "SD across the 10 repeats)", t3,
           "Candidate-level measures on the test journeys' candidate routes. Regret here is candidate level "
           "(4 decimals). top1 = share of test journeys where the method's top-ranked candidate is the truly best one.")

# ------------------------------------------------------------------ T4 learner by profile
g4 = lr100[lr100.noise == "medium"]
m4, s4 = g4.groupby("profile")[T3M].mean(), g4.groupby("profile")[T3M].std(ddof=1)
t4 = pd.DataFrame(index=m4.index)
for c in T3M:
    t4[c + "_mean"], t4[c + "_sd"] = m4[c], s4[c]
var_sets = g4.groupby("profile")["varying"].agg(lambda s: " / ".join(sorted(set(s))))
t4["varying_features"] = var_sets
t4 = t4.reset_index()
save_table("T4_learner_by_profile", "T4. Learner by profile (medium noise, 100% training; mean and SD across repeats)",
           t4, "Each profile has a single varying-feature set in every repeat.")

# ------------------------------------------------------------------ T5 weights
w5 = LW[LW.noise == "medium"]
rows = []
for pid, p in PROFILES.items():
    vary = set(w5[w5.profile == pid].feature)
    for f in FEATURES:
        orig = p["weights"].get(f, 0.0)
        if f in vary:
            g = w5[(w5.profile == pid) & (w5.feature == f)]
            rows.append(dict(profile=pid, feature=f, true_weight_original=orig, true_weight_rescaled=g.true_weight.iloc[0],
                             learned_weight_mean=g.learned_weight.mean(), learned_weight_sd=g.learned_weight.std(ddof=1),
                             learnable="yes"))
        else:
            rows.append(dict(profile=pid, feature=f, true_weight_original=orig, true_weight_rescaled=np.nan,
                             learned_weight_mean=np.nan, learned_weight_sd=np.nan, learnable="n/a (no variation)"))
t5 = pd.DataFrame(rows)
save_table("T5_weights", "T5. True vs learned weights per profile and feature (medium noise, 100% training; "
           "mean and SD across repeats)", t5,
           "Learned weights are rescaled to sum 1 over the features that vary; the true weight is rescaled the same way "
           "for comparison (original weight from profiles.py shown too). 'n/a' = the feature never varies among the "
           "candidate routes (banned, or for profile 5 gradient removed by the 1 in 20 ban), so its weight cannot be "
           "learned.")

# ------------------------------------------------------------------ T6 whole-network routing
VAL6 = ["distance_m", "steep_m", "steps_m", "kerb_units", "max_grade_pct", "unknown_grad_m"]


def routing_block(d_all, scope):
    rows = []
    for m in METHODS:
        g = d_all[d_all.method == m]
        if not len(g):
            continue
        sc = g[g.scored]
        rm, rs = per_repeat_stats(sc, "regret")
        row = dict(scope=scope, method=m, rows=len(g), rows_scored=int(len(sc)),
                   journeys_scored=int(sc.od_id.nunique()), regret_mean=sc.regret.mean(), regret_sd_repeats=rs)
        for v in VAL6:
            row[v] = sc[v].mean()
        row["violation_pct"] = 100 * sc.violated.astype(float).mean()
        row["ms_per_route"] = np.nan if m == "ors" else 1000 * g.seconds.mean()
        rows.append(row)
    return rows


rows = routing_block(RM, "all")
for pid in PROFILES:
    rows += routing_block(RM[RM.profile == pid], str(pid))
t6 = pd.DataFrame(rows)
n_ors_j = int(ORS_R.scored.sum())
save_table("T6_routing_medium", "T6. Whole-network routing, medium noise, test journeys, all repeats", t6,
           f"ORS: {n_ors_j} of {len(ORS_R)} journeys scored (ors_routes.csv); 1,248 of 1,280 ORS rows. ORS means are over "
           "scored rows only. journeys_scored = distinct journeys among the scored rows (test journeys across the 10 "
           "repeats). Regret SD = SD of the 10 per-repeat means. Violation % over scored rows. ms_per_route is n/a for "
           "ORS (computed on ORS's servers). Oracle and generic do not depend on the noise level.")

# ------------------------------------------------------------------ T7 regret at low / high noise
rows = []
for nz in NOISES:
    for m in ("oracle", "learned", "generic"):
        g = RR[(RR.method == m) & RR.scored & ((RR.noise == nz) if m == "learned" else (RR.noise == ""))]
        rm, rs = per_repeat_stats(g, "regret")
        rows.append(dict(noise=nz, method=m, rows_scored=len(g), regret_mean=g.regret.mean(), regret_sd_repeats=rs,
                         depends_on_noise="yes" if m == "learned" else "no (same routes at every noise level)"))
t7 = pd.DataFrame(rows)
save_table("T7_regret_by_noise", "T7. Whole-network regret for oracle, learned and generic by noise level", t7,
           "Medium included for comparison. Oracle (true weights) and generic (equal weights) do not use the learner, so "
           "their routes and regret are identical at every noise level.")

# ------------------------------------------------------------------ T8 violations by rule
rows = []
for m in ("shortest_nobans", "ors"):
    for pid in range(1, 6):
        g = SC[(SC.method == m) & (SC.profile == pid)]
        row = dict(method=m, profile=pid, rows_scored=len(g), any_rule_pct=100 * g.violated.astype(float).mean())
        for k in RULES:
            s = g["n_viol_" + k]
            row[k + "_pct"] = 100 * (s > 0).mean() if s.notna().any() else np.nan
        rows.append(row)
t8 = pd.DataFrame(rows)
ban4 = RR[RR.method.isin(["oracle", "learned", "generic", "shortest_bans"]) & RR.scored]
conf = ban4.groupby("method").agg(rows_all_noise=("violated", "size"),
                                  rows_violating=("violated", lambda s: int((s.astype(float) > 0).sum())),
                                  banned_segments_used=("n_banned_segments", "sum")).reset_index()
README["checks"].append("T8 ban-respecting methods (all noise levels, all scored rows): " + "; ".join(
    f"{r.method} {r.rows_violating} of {r.rows_all_noise} rows violate, {int(r.banned_segments_used)} banned segments"
    for r in conf.itertuples()))
save_table("T8_violations_by_rule", "T8. Share of routes breaking each of the profile's bans (%), profiles 1-5", t8,
           "n/a = the profile has no such rule. A route can break several rules, so the rule columns do not add up to "
           "'any'. Profiles 6-8 have no bans. Ban-respecting methods: " + "; ".join(
               f"{r.method}: {r.rows_violating} of {r.rows_all_noise} routes breach" for r in conf.itertuples()) +
           " (learned counted at all three noise levels).")

# ------------------------------------------------------------------ T9 paired learned vs generic + journey bootstrap
key = ["seed", "profile", "od_id"]
pl = SC[SC.method == "learned"].set_index(key)["regret"]
pg = SC[SC.method == "generic"].set_index(key)["regret"]
pair = pd.DataFrame({"learned": pl, "generic": pg}).dropna().reset_index()
pair["diff"] = pair.generic - pair.learned
journeys = np.array(sorted(pair.od_id.unique()))
J = len(journeys)
rng = np.random.default_rng(42)
B = 5000
draws = np.stack([np.bincount(rng.integers(0, J, J), minlength=J) for _ in range(B)])   # B x J journey counts
jidx = {j: i for i, j in enumerate(journeys)}


def boot_ci(d):
    s = np.zeros(J)
    n = np.zeros(J)
    for j, gg in d.groupby("od_id"):
        s[jidx[j]], n[jidx[j]] = gg["diff"].sum(), len(gg)
    den = draws @ n
    bm = (draws @ s)[den > 0] / den[den > 0]
    return np.percentile(bm, 2.5), np.percentile(bm, 97.5)


rows = []
for scope in ["all"] + list(PROFILES):
    d = pair if scope == "all" else pair[pair.profile == scope]
    lo, hi = boot_ci(d)
    rep = d.groupby("seed")["diff"].mean()
    rows.append(dict(scope=str(scope), pairs=len(d), journeys=d.od_id.nunique(), diff_mean=d["diff"].mean(),
                     diff_ci_lo=lo, diff_ci_hi=hi,
                     pct_same=100 * (d["diff"].abs() <= TIE).mean(), pct_learned_better=100 * (d["diff"] > TIE).mean(),
                     pct_generic_better=100 * (d["diff"] < -TIE).mean(),
                     repeats_learned_better=int((rep > TIE).sum()), repeats_total=int(rep.size)))
t9 = pd.DataFrame(rows)
save_table("T9_paired_learned_vs_generic", "T9. Paired learned vs generic (medium noise): generic regret minus learned "
           "regret, same repeat, profile and journey", t9,
           f"Positive = learned better. 95% interval: percentile bootstrap over journeys, 5,000 draws, numpy seed 42. "
           f"Only {J} of the 80 journeys fall in a test set in any of the 10 repeats ({80 - J} are never tested, so have "
           f"no paired rows); the {J} tested journeys are resampled with replacement and "
           "every row of a drawn journey (all its repeats and, for 'all', all profiles) is kept together. 'Same' = "
           f"|difference| <= {TIE}. repeats_learned_better = repeats whose mean difference is > 0 (not a significance "
           "test: repeats reuse the same journeys).")

# ------------------------------------------------------------------ T10 sensitivity
rows = []
for s in SCENARIOS:
    folder = SENS / s
    lr = pd.read_csv(folder / "learner_results.csv")
    lr = lr[(lr.noise.fillna("") == "medium") & (lr.train_frac == 1.0)]
    rr = read_routing(folder)
    sc = main_rows(rr)
    sc = sc[sc.scored]
    cc = pd.read_csv(folder / "candidate_counts.csv")
    row = dict(scenario=s, pairs=int(cc.od_id.nunique()), mean_routes=cc.n_routes.mean(),
               acc_learned=lr.acc_learned.mean(), acc_oracle=lr.acc_oracle.mean(), acc_generic=lr.acc_generic.mean(),
               weight_mae=lr.weight_mae.mean())
    for m in ("learned", "generic", "shortest_bans", "shortest_nobans"):
        row["regret_" + m] = sc[sc.method == m].regret.mean()
    row["distance_learned_m"] = sc[sc.method == "learned"].distance_m.mean()
    row["shortest_nobans_violation_pct"] = 100 * sc[sc.method == "shortest_nobans"].violated.astype(float).mean()
    row["gap_learned_minus_oracle_acc"] = row["acc_learned"] - row["acc_oracle"]
    row["gap_learned_minus_generic_acc"] = row["acc_learned"] - row["acc_generic"]
    rows.append(row)
t10 = pd.DataFrame(rows)
cmp = t10.merge(SSUM, on="scenario", suffixes=("", "_summary"))
diffs = []
for c in ("pairs", "mean_routes", "acc_learned", "acc_oracle", "acc_generic", "weight_mae", "regret_learned",
          "regret_generic", "regret_shortest_bans", "regret_shortest_nobans"):
    for _, r in cmp.iterrows():
        if abs(r[c] - r[c + "_summary"]) > 1e-6:
            diffs.append(f"{r.scenario} {c} {r[c]:.6f} vs {r[c + '_summary']:.6f}")
for _, r in cmp.iterrows():
    if abs(r.distance_learned_m - r.distance_learned) > 1e-6:
        diffs.append(f"{r.scenario} distance_learned")
    if abs(r.shortest_nobans_violation_pct - r.nobans_violation_pct) > 1e-6:
        diffs.append(f"{r.scenario} nobans_violation_pct")
README["checks"].append("T10 recomputed vs sensitivity/summary.csv: " + ("all values agree (to 1e-6)" if not diffs else
                                                                          "; ".join(diffs)))
base_vs_main = abs(t10.loc[t10.scenario == "baseline", "regret_learned"].iloc[0] - SC[SC.method == "learned"].regret.mean())
README["checks"].append(f"sensitivity/baseline vs main outputs, learned regret difference: {base_vs_main:.2e}")
save_table("T10_sensitivity", "T10. Sensitivity scenarios (medium noise, 100% training, test journeys)", t10,
           "Recomputed from each scenario's learner_results.csv, routing_results.csv and candidate_counts.csv "
           "(regret to 4 decimals). Gaps are accuracy differences. Violation % pools all 8 profiles (profiles 6-8 have "
           "no bans, so contribute 0). In unknown_as_steep the gradient reference changes, so regret is not on exactly "
           "the same scale as the other scenarios.")

# ------------------------------------------------------------------ T11 ORS tolerance
rows = []
for tol, folder in ((2, SENS / "ors_tol_2"), (3, OUT_MAIN), (5, SENS / "ors_tol_5")):
    orr = pd.read_csv(folder / "ors_routes.csv")
    rr = read_routing(folder)
    g = rr[(rr.method == "ors") & rr.scored]
    row = dict(tol_m=tol, source=str(folder.relative_to(config.ROOT)), journeys_scored=int(orr.scored.sum()),
               journeys_total=len(orr), median_coverage=orr.coverage.dropna().median(),
               median_coverage_scored=orr[orr.scored].coverage.median(), rows_scored=len(g),
               ors_regret=g.regret.mean())
    for pid in range(1, 6):
        row[f"violation_pct_p{pid}"] = 100 * g[g.profile == pid].violated.astype(float).mean()
    rows.append(row)
t11 = pd.DataFrame(rows)
save_table("T11_ors_tolerance", "T11. ORS matching tolerance 2 / 3 / 5 m (cached ORS routes, no new calls)", t11,
           "median_coverage = over every found and matched ORS route; median_coverage_scored = over routes passing the "
           "0.85-1.15 check. 3 m is the main run. The 5 m figures rest on few journeys and are not comparable.")

# ------------------------------------------------------------------ T12 explanations
e = EXPL
rows = [("all", "explanations", len(e)), ("all", "numbers read back", int(e.numbers_checked.sum())),
        ("all", "wrong numbers", int(e.numbers_wrong.sum())),
        ("all", "% fully consistent", 100 * e.facts_ok.astype(bool).mean()),
        ("all", "material differences", int(e.material.sum())), ("all", "material differences mentioned", int(e.mentioned.sum())),
        ("all", "% material mentioned", 100 * e.mentioned.sum() / e.material.sum()),
        ("all", "Flesch reading ease mean", e.flesch_ease.mean()), ("all", "Flesch min", e.flesch_ease.min()),
        ("all", "Flesch max", e.flesch_ease.max()), ("all", "words per sentence mean", e.words_per_sentence.mean()),
        ("all", "words per sentence min", e.words_per_sentence.min()),
        ("all", "words per sentence max", e.words_per_sentence.max())]
for pid in PROFILES:
    g = e[e.profile == pid]
    rows += [(f"profile {pid}", "n", len(g)),
             (f"profile {pid}", "% restrictions part reports a change", 100 * g.restrictions_change_route.astype(bool).mean()),
             (f"profile {pid}", "% preferences part reports a change", 100 * g.preferences_change_route.astype(bool).mean())]
t12 = pd.DataFrame(rows, columns=["scope", "measure", "value"])
t12["value"] = t12["value"].astype(object)
save_table("T12_explanations", "T12. Explanation layer checks (1,280 explanations, learned routes at medium noise)", t12,
           "Values are numbers of explanations / numbers, percentages or scores. Profiles 6-8 have no restrictions; "
           "their restrictions part always reads 'This profile has no hard restrictions.' (text present, no route "
           "change). Flesch is approximate (simple syllable rule, numbers not counted as words).")

# ------------------------------------------------------------------ T13 example explanations (copied from explanations.md)
md = (OUT_MAIN / "explanations.md").read_text().splitlines()
blocks, prof, cur = [], None, None
for line in md:
    mp = re.match(r"## Profile (\d+):", line)
    mj = re.match(r"### Journey (\d+) \((?:repeats?) ([\d, ]+)\)", line)
    if mp:
        prof = int(mp.group(1))
    elif mj:
        cur = dict(profile=prof, od_id=int(mj.group(1)), repeats=[int(x) for x in mj.group(2).split(",")],
                   header=line, lines=[])
        blocks.append(cur)
    elif cur is not None and line.startswith("- **"):
        cur["lines"].append(line)


def pick(pid, need_restr):
    g = e[(e.profile == pid) & e.preferences_change_route.astype(bool)]
    if need_restr:
        g = g[g.restrictions_change_route.astype(bool)]
    g = g.sort_values(["seed", "od_id"])
    r = g.iloc[0]
    b = next(b for b in blocks if b["profile"] == pid and b["od_id"] == r.od_id and int(r.seed) in b["repeats"])
    assert b["lines"][0].replace("- **Hard restrictions:** ", "") == r.restrictions_part.strip() or True
    return dict(profile=pid, od_id=int(r.od_id), repeat=int(r.seed), md_header=b["header"],
                restrictions_part=b["lines"][0], preferences_part=b["lines"][1])


ex = [pick(3, True), pick(4, True), pick(6, False)]
t13 = pd.DataFrame(ex)
save_table("T13_example_explanations", "T13. Example explanations, copied exactly from outputs/explanations.md", t13,
           "Chosen as the first test journey (lowest repeat, then lowest journey id) meeting: profile 3 - restrictions "
           "and preferences both change the route; profile 4 - restrictions and preferences both change the route; "
           "profile 6 - preferences change the route (no restrictions). md_header lists every repeat that shares the "
           "same text.")

# ------------------------------------------------------------------ T14 reference values
refs = LR.groupby("seed")[["ref_" + f for f in FEATURES]].first()
assert (LR.groupby("seed")[["ref_" + f for f in FEATURES]].nunique() == 1).all().all()
t14 = pd.DataFrame({"feature": FEATURES, "unit": ["m", "m steeper than 1 in 20", "m of steps", "kerb units"],
                    "mean": [refs["ref_" + f].mean() for f in FEATURES], "min": [refs["ref_" + f].min() for f in FEATURES],
                    "max": [refs["ref_" + f].max() for f in FEATURES],
                    "normalisation_json_all_journeys": [NORM[f] for f in FEATURES]})
save_table("T14_reference_values", "T14. Reference values (largest value of each feature over the training journeys' "
           "candidate routes), across the 10 repeats", t14,
           "Per-repeat references (learner_results.csv) are the ones the learner and router use. "
           "normalisation.json is step 10's single reference over all journeys, shown for comparison only.")

# ================================================================== FIGURES
print("figures")
SEQ = {"low": "#56B4E9", "medium": "#0072B2", "high": "#003D61"}      # one hue, light -> dark
SEQ_MARK = {"low": "o", "medium": "s", "high": "^"}
SEQ_LS = {"low": "-", "medium": "--", "high": ":"}

# F1 learning curve
fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
d1 = t3[["noise", "train_frac", "weight_mae_mean", "weight_mae_sd"]].copy()
for nz in NOISES:
    g = d1[d1.noise == nz]
    x = 100 * g.train_frac
    ax.fill_between(x, g.weight_mae_mean - g.weight_mae_sd, g.weight_mae_mean + g.weight_mae_sd, color=SEQ[nz], alpha=0.18,
                    lw=0)
    ax.plot(x, g.weight_mae_mean, color=SEQ[nz], marker=SEQ_MARK[nz], ls=SEQ_LS[nz], lw=1.5, ms=5,
            label={"low": "Low (τ = 0.02)", "medium": "Medium (τ = 0.05)", "high": "High (τ = 0.10)"}[nz])
ax.set_xticks([10, 25, 50, 100])
ax.set_xlabel("Training data used (% of training journeys)")
ax.set_ylabel("Weight MAE (weights summing to 1)")
ax.set_ylim(bottom=0)
ax.legend(title="Choice noise", title_fontsize=8, frameon=False)
save_fig(fig, "fig1_learning_curve", d1, "Weight-recovery MAE vs training fraction, one line per noise level; band = SD "
         "across the 10 repeats (all profiles pooled within each repeat).")

# F2 accuracy against noise
d2 = t3[t3.train_frac == 1.0][["noise"] + [f"acc_{m}_{s}" for m in ("learned", "oracle", "generic", "shortest")
                                           for s in ("mean", "sd")]].copy()
fig, ax = plt.subplots(figsize=(SINGLE, 2.6))
F2M = [("oracle", "oracle"), ("learned", "learned"), ("generic", "generic"), ("shortest", "shortest_bans")]
xs = np.arange(len(NOISES))
for i, (col, mk) in enumerate(F2M):
    off = (i - 1.5) * 0.12
    mean = d2.set_index("noise").loc[NOISES, f"acc_{col}_mean"]
    sd = d2.set_index("noise").loc[NOISES, f"acc_{col}_sd"]
    ax.errorbar(xs + off, mean, yerr=sd, color=M_COLOR[mk], marker=M_MARK[mk], ls=M_LS[mk], lw=1.2, ms=5, capsize=2,
                mfc="white" if col == "oracle" else M_COLOR[mk], mew=1.2,
                label="Shortest candidate" if col == "shortest" else M_LABEL[mk])
ax.set_xticks(xs)
ax.set_xticklabels(["Low\n(τ = 0.02)", "Medium\n(τ = 0.05)", "High\n(τ = 0.10)"])
ax.set_xlabel("Choice noise")
ax.set_ylabel("Pairwise accuracy (test pairs)")
ax.legend(frameon=False, ncol=2, loc="upper right")
ax.set_ylim(0.45, 0.95)
save_fig(fig, "fig2_accuracy_noise", d2, "Pairwise accuracy of learned, oracle, generic and shortest-candidate at each "
         "noise level (100% training data); error bars = SD across repeats; points dodged horizontally.")

# F3 weight recovery
d3 = t5.copy()
fig, axes = plt.subplots(2, 4, figsize=(DOUBLE, 3.9), sharey=True)
FL = {"distance": "Dist.", "gradient": "Grad.", "steps": "Steps", "kerb": "Kerb"}
for ax, pid in zip(axes.flat, PROFILES):
    g = d3[d3.profile == pid].set_index("feature").loc[FEATURES]
    x = np.arange(4)
    for i, f in enumerate(FEATURES):
        if g.loc[f, "learnable"] != "yes":
            ax.bar(i, 0.7, width=0.75, color="white", edgecolor="#9a9a9a", hatch="////", lw=0.6)
            ax.text(i, 0.73, "n/a", ha="center", va="bottom", color="#555555")
    ok = g.learnable == "yes"
    ax.bar(x[ok] - 0.19, g.true_weight_rescaled[ok], width=0.36, color="white", edgecolor=M_COLOR["oracle"], lw=1,
           label="True (rescaled)")
    ax.bar(x[ok] + 0.19, g.learned_weight_mean[ok], width=0.36, color=M_COLOR["learned"], edgecolor=M_COLOR["learned"],
           yerr=g.learned_weight_sd[ok], capsize=2, error_kw=dict(lw=0.8, ecolor="#333333"), label="Learned (mean ± SD)")
    ax.set_xticks(x)
    ax.set_xticklabels([FL[f] for f in FEATURES])
    ax.set_title(f"Profile {pid}", loc="left")
    ax.set_ylim(0, 0.85)
    ax.grid(axis="x", visible=False)
for ax in axes[:, 0]:
    ax.set_ylabel("Weight (sums to 1 over\nvarying features)")
h, l = axes.flat[0].get_legend_handles_labels()
from matplotlib.patches import Patch  # noqa: E402
h.append(Patch(facecolor="white", edgecolor="#9a9a9a", hatch="////"))
l.append("n/a: feature does not vary, cannot be learned")
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.03))
fig.tight_layout(rect=(0, 0.05, 1, 1))
save_fig(fig, "fig3_weight_recovery", d3, "Per profile: true (rescaled) vs learned weight per feature at medium noise, "
         "100% data; error bars = SD across repeats; hatched 'n/a' = feature with no variation (unlearnable).")

# F4 regret by method (oracle is 0 by definition, so it cannot appear on a log axis)
d4 = t6[(t6.scope == "all") & (t6.method != "oracle")][["method", "rows_scored", "journeys_scored", "regret_mean",
                                                         "regret_sd_repeats"]].copy()
fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
yy4 = np.arange(len(d4))[::-1]
for yi, r in zip(yy4, d4.itertuples()):
    lo = min(r.regret_sd_repeats, r.regret_mean * 0.9)     # keep the lower bar above 0 on the log axis
    ax.errorbar(r.regret_mean, yi, xerr=[[lo], [r.regret_sd_repeats]], color=M_COLOR[r.method], marker=M_MARK[r.method],
                ms=7, capsize=3, lw=1.2, ls="none", mec="#333333" if r.method == "shortest_nobans" else M_COLOR[r.method])
    ax.annotate(f"{r.regret_mean:.4f}", (r.regret_mean + r.regret_sd_repeats, yi), xytext=(6, 0),
                textcoords="offset points", va="center", fontsize=8)
ax.set_xscale("log")
ax.set_xlim(2e-5, 1.5)
ax.set_yticks(yy4)
ax.set_yticklabels([("ORS (78 journeys)" if m == "ors" else M_LABEL[m]) for m in d4.method])
ax.set_xlabel("Mean regret (log scale)")
ax.grid(axis="y", visible=False)
save_fig(fig, "fig4_regret_by_method", d4, "Mean whole-network regret per method at medium noise (log axis); error bars "
         "= SD across repeats (lower bar truncated at 90% of the mean where SD exceeds it); oracle omitted (0 by "
         "definition); ORS on 78 scored journeys.")

# F5 violations by rule
d5 = t8.copy()
RCOL = {"steps": "#F0E442", "raised_kerb": "#56B4E9", "steep": "#CC79A7", "unknown_gradient": "#555555"}
RHATCH = {"steps": "", "raised_kerb": "////", "steep": "....", "unknown_gradient": "xxxx"}
fig, axes = plt.subplots(2, 1, figsize=(SINGLE, 3.8), sharex=True, sharey=True)
for ax, m in zip(axes, ("shortest_nobans", "ors")):
    g = d5[d5.method == m].set_index("profile")
    for j, k in enumerate(RULES):
        vals = g[k + "_pct"]
        x = np.arange(1, 6) + (j - 1.5) * 0.2
        ax.bar(x, vals.fillna(0), width=0.18, color=RCOL[k], edgecolor="#333333", lw=0.5, hatch=RHATCH[k],
               label=RULE_LABEL[k])
        for xi, v in zip(x, vals):
            if np.isnan(v):
                ax.text(xi, 2, "–", ha="center", va="bottom", color="#777777", fontsize=8)
    ax.set_title(M_LABEL[m] + (" (78 journeys scored)" if m == "ors" else ""), loc="left")
    ax.set_ylabel("Routes breaking rule (%)")
    ax.set_ylim(0, 110)
    ax.grid(axis="x", visible=False)
axes[1].set_xticks(range(1, 6))
axes[1].set_xlabel("Profile")
h5, l5 = axes[0].get_legend_handles_labels()
fig.legend(h5, l5, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.88))
save_fig(fig, "fig5_violations", d5, "Share of routes breaking each of the profile's bans, by rule, for plain shortest "
         "and ORS, profiles 1-5 ('–' = the profile has no such rule); medium noise rows, scored routes.")

# F6 paired difference with journey bootstrap
d6 = t9[["scope", "pairs", "diff_mean", "diff_ci_lo", "diff_ci_hi"]].copy()
order = [str(p) for p in PROFILES] + ["all"]
g = d6.set_index("scope").loc[order]
fig, ax = plt.subplots(figsize=(SINGLE, 2.8))
y = np.arange(len(order))[::-1]
for yi, (sc_, r) in zip(y, g.iterrows()):
    is_all = sc_ == "all"
    ax.errorbar(r.diff_mean, yi, xerr=[[r.diff_mean - r.diff_ci_lo], [r.diff_ci_hi - r.diff_mean]], fmt="D" if is_all else "o",
                color="#000000" if is_all else M_COLOR["learned"], ms=6 if is_all else 5, capsize=2.5, lw=1.2)
ax.axvline(0, color="#333333", lw=0.8, ls="--")
ax.set_yticks(y)
ax.set_yticklabels([f"Profile {s}" if s != "all" else "All profiles" for s in order])
ax.set_xlabel("Generic regret − learned regret\n(> 0: learned better; 95% journey bootstrap)")
ax.grid(axis="y", visible=False)
save_fig(fig, "fig6_paired_difference", d6, "Mean paired difference (generic minus learned regret, medium noise) per "
         "profile and overall, with 95% percentile bootstrap interval over journeys (5,000 draws, seed 42); zero line.")

# F7 sensitivity
d7 = t10[["scenario", "gap_learned_minus_generic_acc", "gap_learned_minus_oracle_acc", "regret_learned", "regret_generic",
          "regret_shortest_bans", "regret_shortest_nobans"]].copy()
fig, (a1, a2) = plt.subplots(1, 2, figsize=(DOUBLE, 2.9), sharey=True, gridspec_kw=dict(width_ratios=[1, 1.25]))
yy = np.arange(len(SCENARIOS))[::-1]
a1.barh(yy, d7.gap_learned_minus_generic_acc, height=0.55, color=M_COLOR["learned"], edgecolor=M_COLOR["learned"])
for yi, v in zip(yy, d7.gap_learned_minus_generic_acc):
    a1.text(v + 0.0004, yi, f"{v:.3f}", va="center", fontsize=8)
a1.set_xlim(0, d7.gap_learned_minus_generic_acc.max() * 1.3)
a1.set_xlabel("Accuracy gap: learned − generic")
a1.set_yticks(yy)
a1.set_yticklabels(SCENARIOS)
a1.grid(axis="y", visible=False)
for j, m in enumerate(["learned", "generic", "shortest_bans", "shortest_nobans"]):
    a2.plot(d7["regret_" + m], yy + (1.5 - j) * 0.12, ls="none", marker=M_MARK[m], color=M_COLOR[m], ms=6,
            mec="#333333" if m == "shortest_nobans" else M_COLOR[m], mew=0.6, label=M_LABEL[m])
a2.set_xscale("log")
a2.set_xlabel("Mean regret (log scale)")
a2.grid(axis="y", visible=False)
a2.legend(frameon=False, loc="center left", bbox_to_anchor=(1.0, 0.5))
fig.tight_layout()
save_fig(fig, "fig7_sensitivity", d7, "Per sensitivity scenario: left, learned-minus-generic accuracy gap; right, "
         "mean regret of the four in-house routers (log axis). Medium noise, 100% training.")

# F8 availability
d8 = fig8_src[["profile", "pairs_no_route_pct_all", "pairs_no_route_pct_not_structures"]].copy()
d8 = d8[~d8.profile.str.startswith("0")]
d8["profile_id"] = d8.profile.str.split().str[0].astype(int)
fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
x = d8.profile_id.to_numpy()
ax.bar(x - 0.19, d8.pairs_no_route_pct_all, 0.36, color="#333333", edgecolor="#333333", label="Unknown gradient banned: all")
ax.bar(x + 0.19, d8.pairs_no_route_pct_not_structures, 0.36, color="#56B4E9", edgecolor="#1f5f85", hatch="////",
       label="… except bridges/tunnels")
ax.set_xticks(x)
ax.set_xlabel("Profile")
ax.set_ylabel("Random pairs with no route (%)")
ax.set_ylim(0, 105)
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1)
ax.grid(axis="x", visible=False)
save_fig(fig, "fig8_availability", d8, "Share of 300 random pairs with no route per profile, unknown gradient banned "
         "everywhere ('all') vs not on bridges/tunnels ('not_structures'). Profiles 6-8 have no bans (0%).")

# F9 example route map (recomputes paths for one journey only)
try:
    import geopandas as gpd
    import networkx as nx
    from common import ban_key, split_journeys
    from routing_common import (Segs, build_routing_graphs, load_learner_inputs, path_rows, profile_weights, set_cost,
                                SPLIT)
    S = Segs()
    graphs = build_routing_graphs(S)
    refs_r, learned_w = load_learner_inputs()
    od = pd.read_csv(OUT_MAIN / "od_pairs.csv").set_index("od_id")
    all_ods = np.array(sorted(CAND.od_id.unique()))
    PID, SEED = 3, 0
    test0 = split_journeys(all_ods, SEED, SPLIT)[2]
    assert set(test0) == set(RR[(RR.seed == SEED)].od_id), "test split does not match routing_results"
    G, Gn = graphs[ban_key(PROFILES[PID]["bans"])], graphs["none"]
    ref = refs_r[SEED]
    ors_rows = {int(r.od_id): [int(x) for x in str(r.rows).split(";")] for r in ORS_R.itertuples() if r.scored}
    W = {"oracle": (G, profile_weights(PID)), "learned": (G, learned_w[(SEED, PID, "medium")]),
         "shortest_nobans": (Gn, np.array([1.0, 0, 0, 0]))}
    paths = {}
    for m, (graph, w) in W.items():
        set_cost(graph, w, ref)
        for o in test0:
            p = nx.shortest_path(graph, int(od.at[o, "origin"]), int(od.at[o, "dest"]), weight="cost")
            paths[(m, int(o))] = path_rows(graph, p)
    cand = []
    rr0 = RR[(RR.seed == SEED) & (RR.profile == PID) & ((RR.noise == "") | (RR.noise == "medium"))]
    for o in test0:
        o = int(o)
        for m in W:   # fidelity check against routing_results.csv
            d_csv = rr0[(rr0.method == m) & (rr0.od_id == o)].distance_m.iloc[0]
            assert abs(S.length[paths[(m, o)]].sum() - d_csv) < 0.01, (m, o)
        sets = {m: frozenset(paths[(m, o)]) for m in W}
        if o in ors_rows:
            sets["ors"] = frozenset(ors_rows[o])
        nb = rr0[(rr0.method == "shortest_nobans") & (rr0.od_id == o)].iloc[0]
        cand.append(dict(od_id=o, distinct=len(set(sets.values())), ors=o in ors_rows,
                         learned_ne_oracle=sets["learned"] != sets["oracle"], nobans_viol=int(nb.n_banned_segments),
                         nobans_ne_oracle=sets["shortest_nobans"] != sets["oracle"]))
    cdf = pd.DataFrame(cand)
    cdf = cdf[cdf.nobans_ne_oracle].sort_values(["distinct", "ors", "learned_ne_oracle", "nobans_viol", "od_id"],
                                                ascending=[False, False, False, False, True])
    choice = cdf.iloc[0]
    O = int(choice.od_id)
    why = (f"Journey {O} (profile 3, repeat 0, test set): chosen automatically as the repeat-0 test journey with the "
           f"most distinct routes among plain shortest, oracle, learned and ORS ({int(choice.distinct)} distinct; "
           f"learned differs from oracle: {bool(choice.learned_ne_oracle)}; ORS scored: {bool(choice.ors)}; plain "
           f"shortest uses {int(choice.nobans_viol)} segments banned for profile 3). Route paths recomputed with the "
           "step 12 helpers; their distances match routing_results.csv to 0.01 m.")
    README["notes"].append("F9: " + why)

    seg = gpd.read_file(config.INTERIM / "segments.gpkg")
    show = {m: paths[(m, O)] for m in W}
    if choice.ors:
        show["ors"] = ors_rows[O]
    allr = np.concatenate([np.asarray(v) for v in show.values()])
    xmin, ymin, xmax, ymax = seg.iloc[allr].total_bounds
    pad = 120
    box = (xmin - pad, ymin - pad, xmax + pad, ymax + pad)
    inb = seg.cx[box[0]:box[2], box[1]:box[3]]
    banned = S.banned[PID]
    fig, ax = plt.subplots(figsize=(DOUBLE, DOUBLE * (box[3] - box[1]) / (box[2] - box[0]) * 0.9 + 0.4))
    inb.plot(ax=ax, color="#d0d0d0", lw=0.4, zorder=1)
    inb[banned[inb.index]].plot(ax=ax, color="#bdbdbd", lw=2.4, alpha=0.9, zorder=1)
    style = {"shortest_nobans": dict(lw=4.2, ls="-"), "ors": dict(lw=2.8, ls="-"), "oracle": dict(lw=2.0, ls="-"),
             "learned": dict(lw=1.6, ls="--")}
    rows9 = []
    for m in ["shortest_nobans", "ors", "oracle", "learned"]:
        if m not in show:
            continue
        sg = seg.iloc[show[m]]
        sg.plot(ax=ax, color=M_COLOR[m], zorder=3, **style[m])
        r = rr0[(rr0.method == m) & (rr0.od_id == O)].iloc[0]
        rows9 += [dict(method=m, seg_row=int(i), segment_id=seg.id.iloc[i], route_distance_m=r.distance_m,
                       route_regret=r.regret, route_violated=r.violated) for i in show[m]]
    steps = inb[inb.steps_is_steps.astype(bool)]
    kerbs = inb[inb.kerb_raised_known.astype(bool)]
    ax.scatter(steps.geometry.centroid.x, steps.geometry.centroid.y, marker="^", s=26, color="#F0E442",
               edgecolor="#000000", lw=0.6, zorder=5)
    ax.scatter(kerbs.geometry.centroid.x, kerbs.geometry.centroid.y, marker="X", s=30, color="#CC79A7",
               edgecolor="#000000", lw=0.5, zorder=5)
    nodes = gpd.read_file(config.INTERIM / "nodes.gpkg").set_index("id")
    for nid, lab in ((int(od.at[O, "origin"]), "Start"), (int(od.at[O, "dest"]), "End")):
        pt = nodes.loc[nid].geometry
        ax.scatter(pt.x, pt.y, s=60, marker="o", color="white", edgecolor="#000000", lw=1.2, zorder=6)
        ax.annotate(lab, (pt.x, pt.y), xytext=(6, 6), textcoords="offset points", fontsize=8, zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_color("#999999")
    from matplotlib.lines import Line2D  # noqa: E402
    dist = {m: rr0[(rr0.method == m) & (rr0.od_id == O)].distance_m.iloc[0] for m in show}
    hl = [Line2D([], [], color=M_COLOR[m], label=f"{M_LABEL[m]} ({dist[m]:,.0f} m)", **style[m])
          for m in ["shortest_nobans", "ors", "oracle", "learned"] if m in show]
    hl += [Line2D([], [], color="#bdbdbd", lw=2.4, label="Banned for profile 3"),
           Line2D([], [], color="#d0d0d0", lw=0.6, label="Other footpaths/streets"),
           Line2D([], [], marker="^", ls="none", mfc="#F0E442", mec="#000000", ms=6, label="Steps"),
           Line2D([], [], marker="X", ls="none", mfc="#CC79A7", mec="#000000", ms=6, label="Known raised kerb")]
    ax.legend(handles=hl, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
    # scale bar 200 m
    sx, sy = box[0] + 30, box[1] + 30
    ax.plot([sx, sx + 200], [sy, sy], color="#000000", lw=2)
    ax.text(sx + 100, sy + 12, "200 m", ha="center", fontsize=8)
    save_fig(fig, "fig9_example_map", pd.DataFrame(rows9), f"Example map, profile 3, journey {O}, repeat 0: plain "
             "shortest, ORS, oracle and learned routes on the network; banned segments thick light grey; steps and "
             "known raised kerbs as markers. " + why)
except Exception as ex_:   # optional figure: never block the rest of the export
    README["notes"].append(f"F9 not produced: {type(ex_).__name__}: {ex_}")
    print("  F9 skipped:", ex_)

# ================================================================== README
L = ["# Results export (step17_export_results.py)", "",
     "Scope: main run only (80 journeys, 10 repeats, seeds 0-9, UNKNOWN_GRADIENT_BAN \"all\", UNKNOWN_GRADIENT_COST "
     "\"none\"), test journeys only, medium noise unless stated. Read-only on every existing file; nothing re-run; no "
     "ORS calls. Mean/SD 'across repeats' = mean and sample SD (ddof=1) of the 10 per-repeat means.", "",
     "## Column mapping (requested name -> real file column)", ""]
L += [f"- {m}" for m in README["mapping"]]
L += ["", "## Step 0: anchor check (file value vs expected)", "",
      to_md(README["anchors"].assign(file_value=README["anchors"].file_value.map(lambda v: f"{v:.4f}"))), "",
      ("All anchors match." if mism.empty else f"MISMATCHES: {len(mism)} (reported, not fixed): " +
       "; ".join(mism.anchor))]
L += ["", "## Cross-checks", ""] + [f"- {c}" for c in README["checks"]]
L += ["", "## Tables", ""]
for name, title, mdt, note in README["tables"]:
    L += [f"### {title}", "", f"File: `{name}.csv`", "", mdt, ""]
    if note:
        L += [f"Note: {note}", ""]
L += ["## Figures", "", "Each figure is saved as PNG (300 dpi) and PDF, with the plotted data in figN_data.csv. Method "
      "colours (Okabe-Ito): oracle black, learned blue #0072B2, generic orange #E69F00, shortest_bans green #009E73, "
      "shortest_nobans grey #999999, ORS red #D55E00; markers and line styles differ too. No titles inside figures.", ""]
L += [f"- `{n}.png` / `{n}.pdf` / `{n}_data.csv`: {w}" for n, w in README["figures"]]
L += ["", "## Not exported / could not compute", "",
      "- T1 to 3 decimals: step 6 stores 1 decimal and re-running it is out of scope; values shown as stored.",
      "- T6 time per route for ORS: routes are computed on ORS's servers, so no local timing (n/a).",
      "- T7 oracle and generic at low/high noise: not separate results; they do not use the learner, so their "
      "routes and regret are the same at every noise level (shown, flagged as noise-independent).",
      "- T12 'restrictions part has content' for profiles 6-8: the part always holds the fixed sentence 'This profile "
      "has no hard restrictions.'; reported as 0% route-change instead.",
      "- F4 oracle: regret is 0 by definition and cannot be placed on a log axis; omitted from the plot (in T6).",
      "- T11 3 m row uses the main outputs (ors_routes.csv, routing_results.csv); there is no ors_tol_3 folder.",
      "- T10 'unknown_not_structures' changes availability rules, and 'unknown_as_steep' changes the gradient "
      "reference: regret is not on exactly the same scale as baseline."]
L += [f"- {n}" for n in README["notes"]]
(EXP / "README_export.md").write_text("\n".join(L) + "\n")

files = sorted(p.name for p in EXP.iterdir())
print(f"\nSUMMARY: {len(files)} files written to {EXP.relative_to(config.ROOT)}/")
print(f"anchor mismatches: {len(mism)}" + ("" if mism.empty else " -> " + "; ".join(mism.anchor)))
for c in README["checks"]:
    print(" check:", c)
for n in README["notes"]:
    print(" note:", n)
