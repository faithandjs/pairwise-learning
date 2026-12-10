r"""Shared test setup: a tiny hand-made street network whose correct answers can be worked out on paper.

    Network (node numbers):              Segment rows:
                                           0  1-2  100 m  known raised kerb (1 kerb unit)
           2 --------- (top) --------      1  2-4  100 m  flat
          /                          \     2  1-3  150 m  grade 10% (steeper than 1 in 12), 150 steep metres
        1 ----- steps (50 m) -------- 4    3  3-4  150 m  flat
          \                          /     4  1-5  120 m  gradient UNKNOWN, on a bridge
           3 ------ (bottom) -------       5  5-4  120 m  gradient UNKNOWN, on a bridge
            \                     /        6  1-4   50 m  steps
             5 --- (bridge) -----
Routes from 1 to 4: top 200 m (raised kerb), bottom 300 m (steep), bridge 240 m (unknown gradient), steps 50 m.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402


def make_segments():
    return pd.DataFrame(dict(
        u=[1, 2, 1, 3, 1, 5, 1],
        v=[2, 4, 3, 4, 5, 4, 4],
        length_m=[100.0, 100.0, 150.0, 150.0, 120.0, 120.0, 50.0],
        steep_len_m=[0.0, 0.0, 150.0, 0.0, 0.0, 0.0, 0.0],
        steps_length_m=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 50.0],
        steps_is_steps=[False, False, False, False, False, False, True],
        kerb_units=[1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        kerb_raised_known=[True, False, False, False, False, False, False],
        grade_b=[0.0, 0.0, 0.10, 0.0, np.nan, np.nan, np.nan],
        gradient_unknown=[False, False, False, False, True, True, False],
        on_structure=[False, False, False, False, True, True, False],
    ))


@pytest.fixture
def seg():
    return make_segments()


@pytest.fixture(autouse=True)
def default_settings(monkeypatch):
    """Every test starts from the main-run settings, whatever config.py currently says."""
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_BAN", "all", raising=False)
    monkeypatch.setattr(config, "UNKNOWN_GRADIENT_COST", "none", raising=False)
