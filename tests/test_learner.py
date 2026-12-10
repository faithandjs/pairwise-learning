"""Tests for the preference learner (step 11): that simulated choices with known weights are recovered,
and that its helper functions score correctly."""
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from step11_learner import Cands, accuracy, select


def simulate(w, tau, n=3000, seed=0):
    """Random pairs of routes (features already scaled 0-1) and the simulated user's noisy choices, as in step 10."""
    rng = np.random.default_rng(seed)
    dX = rng.random((n, len(w))) - rng.random((n, len(w)))          # route i minus route j
    du = -(dX @ w)                                                   # utility of i minus utility of j
    y = (rng.random(n) < 1 / (1 + np.exp(-du / tau))).astype(int)    # 1 = i chosen
    return dX, y


def fit_weights(dX, y):
    beta = LogisticRegression(C=1000, fit_intercept=False, max_iter=1000).fit(dX, y).coef_[0]
    learned = np.clip(-beta, 0, None)
    return beta, learned / learned.sum()


def test_signs_coefficients_are_negative_and_better_route_preferred():
    w = np.array([0.4, 0.3, 0.2, 0.1])
    dX, y = simulate(w, tau=0.05)
    beta, _ = fit_weights(dX, y)
    assert (beta < 0).all()                                          # every feature is a penalty
    better, worse = np.array([0.2, 0.1, 0.0, 0.1]), np.array([0.6, 0.5, 0.4, 0.5])
    assert better @ beta > worse @ beta


@pytest.mark.parametrize("w", [[0.60, 0.30, 0.0, 0.10], [0.10, 0.10, 0.45, 0.35]])
def test_weights_are_recovered_at_low_noise(w):
    w = np.array(w)
    _, w_hat = fit_weights(*simulate(w, tau=0.02))
    assert np.abs(w_hat - w).max() < 0.03


def test_recovery_gets_worse_with_more_noise():
    w = np.array([0.4, 0.3, 0.2, 0.1])
    err = [np.abs(fit_weights(*simulate(w, tau, n=600, seed=1))[1] - w).mean() for tau in (0.02, 0.5)]
    assert err[0] < err[1]


def test_accuracy_counts_ties_as_half():
    d = np.array([1.0, -1.0, 0.0, 2.0])
    y = np.array([1, 0, 1, 0])
    assert accuracy(d, y) == pytest.approx((1 + 1 + 0.5 + 0) / 4)


def test_cands_pairs_only_within_a_journey():
    g = pd.DataFrame(dict(od_id=[1, 1, 1, 2, 2, 3], route_id=[0, 1, 2, 0, 1, 0],
                          distance_m=1.0, steep_m=0.0, steps_m=0.0, kerb_units=0.0))
    c = Cands(g)
    assert len(c.I) == 3 + 1                                         # journey 1: 3 pairs, 2: 1 pair, 3: none
    assert (c.od[c.I] == c.od[c.J]).all() and (c.I < c.J).all()


def test_select_regret_zero_when_learned_weights_are_true():
    w = np.array([0.6, 0.3, 0.0, 0.1])
    g = pd.DataFrame(dict(od_id=[1, 1, 1], route_id=[0, 1, 2],
                          distance_m=[100.0, 150.0, 200.0], steep_m=[50.0, 0.0, 0.0], steps_m=0.0, kerb_units=[0.0, 0.0, 1.0]))
    S = Cands(g)
    X = S.R / np.array([200.0, 50.0, 1.0, 1.0])
    # true utilities: -(0.3+0.3)=-.6, -(0.45)=-.45, -(0.6+0.1)=-.7 -> route 1 is best; shortest picks route 0
    reg, top = select(S, X, [1], w, beta=-w / 0.05)
    assert reg["learned"] == pytest.approx(0.0) and top["learned"] == 1.0
    assert reg["shortest"] == pytest.approx(0.15) and top["shortest"] == 0.0
