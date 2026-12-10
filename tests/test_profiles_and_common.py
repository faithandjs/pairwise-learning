"""Tests for profiles.py (bans) and common.py (ban keys, journey split, gradient feature, connected pieces)."""
import networkx as nx
import numpy as np
import pytest

import config
from common import ban_key, component_ids, gradient_feature, split_journeys
from profiles import PROFILES, ban_reasons, banned_mask


# ---- profiles ----
def test_eight_profiles_with_weights_summing_to_one():
    assert sorted(PROFILES) == list(range(1, 9))
    for p in PROFILES.values():
        assert sum(p["weights"].values()) == pytest.approx(1.0)
        assert set(p["weights"]) <= {"distance", "gradient", "steps", "kerb"}


def test_banned_features_have_no_weight():
    """A banned feature never varies on a profile's routes, so it must not carry a weight to learn."""
    for p in PROFILES.values():
        if "steps" in p["bans"]:
            assert "steps" not in p["weights"]


def test_no_bans_means_nothing_banned(seg):
    assert not banned_mask(seg, []).any()


def test_steps_and_raised_kerb_bans(seg):
    r = ban_reasons(seg, ["steps", "raised_kerb"])
    assert list(np.where(r["steps"])[0]) == [6]
    assert list(np.where(r["raised_kerb"])[0]) == [0]
    assert "steep" not in r                        # no gradient limit -> no gradient rules at all


def test_gradient_limits(seg):
    # 10% is steeper than both 1 in 12 (8.3%) and 1 in 20 (5%)
    assert ban_reasons(seg, ["grade_12"])["steep"].tolist() == [False, False, True, False, False, False, False]
    seg.loc[2, "grade_b"] = 0.06                   # now between the two limits
    assert not ban_reasons(seg, ["grade_12"])["steep"][2]
    assert ban_reasons(seg, ["grade_20"])["steep"][2]
    assert ban_reasons(seg, ["grade_12", "grade_20"])["steep"][2]   # the stricter limit wins


def test_unknown_gradient_ban_modes(seg, monkeypatch):
    unknown_rows = [4, 5]
    assert list(np.where(ban_reasons(seg, ["grade_12"])["unknown_gradient"])[0]) == unknown_rows
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_BAN", "not_structures")
    assert not ban_reasons(seg, ["grade_12"])["unknown_gradient"].any()   # both unknown rows are on a bridge
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_BAN", "none")
    assert "unknown_gradient" not in ban_reasons(seg, ["grade_12"])


def test_banned_mask_is_union_of_reasons(seg):
    assert list(np.where(banned_mask(seg, PROFILES[1]["bans"]))[0]) == [0, 2, 4, 5, 6]


# ---- common ----
def test_ban_key_is_order_independent():
    assert ban_key(["steps", "grade_12"]) == ban_key(["grade_12", "steps"]) == "grade_12+steps"
    assert ban_key([]) == "none"


def test_split_journeys_is_disjoint_complete_and_repeatable():
    ods = np.arange(80)
    tr, va, te = split_journeys(ods, seed=3)
    assert (len(tr), len(va), len(te)) == (48, 16, 16)
    assert sorted(np.concatenate([tr, va, te])) == list(ods)
    again = split_journeys(ods, seed=3)
    assert all((a == b).all() for a, b in zip((tr, va, te), again))
    assert not (split_journeys(ods, seed=4)[2] == te).all()


def test_gradient_feature_none_returns_stored_steep_metres(seg):
    assert gradient_feature(seg, []).tolist() == seg["steep_len_m"].tolist()


def test_gradient_feature_as_steep(seg, monkeypatch):
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_COST", "as_steep")
    # no gradient limit: the unknown bridge rows count their whole length as steep; steps rows never do
    assert gradient_feature(seg, []).tolist() == [0, 0, 150, 0, 120, 120, 0]
    # with a gradient limit the unknown rows are banned, so they get nothing extra
    assert gradient_feature(seg, ["grade_12"]).tolist() == seg["steep_len_m"].tolist()


def test_gradient_feature_rejects_unknown_mode(seg, monkeypatch):
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_COST", "typo")
    with pytest.raises(ValueError):
        gradient_feature(seg, [])


def test_component_ids_numbers_longest_piece_zero():
    G = nx.Graph()
    G.add_edge(1, 2, length=10)
    G.add_edge(3, 4, length=50)
    G.add_edge(4, 5, length=50)
    comp, lengths = component_ids(G)
    assert comp[3] == comp[4] == comp[5] == 0 and comp[1] == comp[2] == 1
    assert lengths == [100, 10]
