"""Tests for routing_common.py: graphs per ban set, the cost function, route scoring and regret.

Reference values used throughout: distance 300 m, steep 150 m, steps 50 m, kerb 1 unit.
"""
import networkx as nx
import numpy as np
import pandas as pd
import pytest

import config
import routing_common as rc
from common import ban_key
from conftest import make_segments
from profiles import PROFILES

REF = np.array([300.0, 150.0, 50.0, 1.0])
ROUTES = {(1, 2, 4): "top", (1, 3, 4): "bottom", (1, 5, 4): "bridge", (1, 4): "steps"}


@pytest.fixture
def S(monkeypatch):
    monkeypatch.setattr(rc, "load_segments", make_segments)
    return rc.Segs()


def best_route(S, pid, weights=None):
    """The route the router picks from node 1 to node 4 for one profile (None if no route exists)."""
    G = rc.build_routing_graphs(S)[ban_key(PROFILES[pid]["bans"])]
    rc.set_cost(G, rc.profile_weights(pid) if weights is None else weights, REF)
    try:
        return ROUTES[tuple(nx.shortest_path(G, 1, 4, weight="cost"))]
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None


def test_profile_weights_vector_order():
    assert rc.profile_weights(3).tolist() == [0.60, 0.30, 0.0, 0.10]   # distance, gradient, steps, kerb


def test_banned_segments_are_not_in_the_graph(S):
    G = rc.build_routing_graphs(S)[ban_key(PROFILES[2]["bans"])]       # steps + raised kerb
    assert not G.has_edge(1, 4) and not G.has_edge(1, 2)
    assert G.has_edge(1, 3) and G.has_edge(1, 5)


def test_router_picks_cheapest_allowed_route(S):
    # profile 4 (bans steps; kerb .40, distance .35, gradient .25):
    # top .35*200/300 + .40 = .633, bottom .35 + .25 = .60, bridge .35*240/300 = .28  -> bridge
    assert best_route(S, 4) == "bridge"
    # profile 7 (no bans; distance .40, steps .20): steps .4*50/300 + .2 = .267 beats bridge .4*.8 = .32
    assert best_route(S, 7) == "steps"
    # profile 8 (no bans; steps .45): steps cost .467 -> bridge .08 instead
    assert best_route(S, 8) == "bridge"


def test_unknown_gradient_ban_can_leave_no_route(S, monkeypatch):
    assert best_route(S, 1) is None                    # every route breaks one of profile 1's bans
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_BAN", "not_structures")
    S2 = rc.Segs()                                     # bans are worked out when the table is loaded
    assert best_route(S2, 1) == "bridge"


def test_unknown_as_steep_changes_the_choice(S, monkeypatch):
    assert best_route(S, 4) == "bridge"
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_COST", "as_steep")
    # bridge now also costs .25 * 240/150 = .40 -> .68, so the bottom route (.60) wins
    assert best_route(rc.Segs(), 4) == "bottom"


def test_score_route_measures_and_caps(S):
    w = rc.profile_weights(4)
    s = rc.score_route(S, [2, 3], 4, w, REF)           # bottom route
    assert (s["distance_m"], s["steep_m"], s["kerb_units"]) == (300, 150, 0)
    assert s["max_grade_pct"] == pytest.approx(10.0)
    assert s["utility"] == pytest.approx(-(0.35 + 0.25))
    assert not s["violated"]
    # features above the reference value are capped at 1 for scoring
    small = rc.score_route(S, [2, 3], 4, w, REF / 2)
    assert small["utility"] == pytest.approx(-(0.35 + 0.25))


def test_score_route_counts_violations_by_rule(S):
    s = rc.score_route(S, [0, 1], 1, rc.profile_weights(1), REF)   # top route has a raised kerb
    assert s["violated"] and s["n_banned_segments"] == 1
    assert s["n_viol_raised_kerb"] == 1 and s["n_viol_steps"] == 0
    s7 = rc.score_route(S, [6], 7, rc.profile_weights(7), REF)    # profile 7 has no rules at all
    assert not s7["violated"] and np.isnan(s7["n_viol_steps"])


def test_add_regret_is_zero_for_oracle_and_positive_when_worse():
    df = pd.DataFrame(dict(seed=0, profile=1, od_id=[7, 7, 7], method=["oracle", "learned", "generic"],
                           utility=[-0.2, -0.2, -0.5], violated=False))
    out = rc.add_regret(df)
    assert out["regret"].tolist() == pytest.approx([0.0, 0.0, 0.3])
