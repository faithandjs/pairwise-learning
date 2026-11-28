# Results export (step17_export_results.py)

Scope: main run only (80 journeys, 10 repeats, seeds 0-9, UNKNOWN_GRADIENT_BAN "all", UNKNOWN_GRADIENT_COST "none"), test journeys only, medium noise unless stated. Read-only on every existing file; nothing re-run; no ORS calls. Mean/SD 'across repeats' = mean and sample SD (ddof=1) of the 10 per-repeat means.

## Column mapping (requested name -> real file column)

- Pairwise accuracy -> learner_results.csv `acc_learned`, `acc_oracle`, `acc_generic`, `acc_shortest` (accuracy against the simulated noisy choice; `acc_learned_vs_truth` is not used).
- Training fraction -> `train_frac` (0.1, 0.25, 0.5, 1.0). Noise -> `noise` (low/medium/high; tau 0.02/0.05/0.10).
- Candidate-level regret (T3, T4) -> learner_results.csv `regret_learned`, `regret_generic`; top-1 -> `top1_learned`, `top1_generic`. Whole-network regret (T6-T9) -> routing_results.csv `regret`.
- Varying-feature set -> learner_results.csv `varying`. Learned weight -> learner_weights.csv `learned_weight` (already rescaled to sum 1 over varying features by step 11). True weight rescaled the same way -> `true_weight`; the profile's original weight comes from profiles.py.
- Reference values (T14) -> learner_results.csv `ref_distance`, `ref_gradient`, `ref_steps`, `ref_kerb` (one set per seed).
- Steep m -> `steep_m`; steps m -> `steps_m`; kerb units -> `kerb_units`; max gradient % -> `max_grade_pct`; unknown-gradient m -> `unknown_grad_m`; violation -> `violated`; per rule -> `n_viol_steps`, `n_viol_raised_kerb`, `n_viol_steep` (= 'steeper than limit'), `n_viol_unknown_gradient`; time per route -> `seconds` x 1000.
- Rows scored -> `scored` is True (for ORS: matched onto the network and passed the coverage check).
- T1 -> feasibility.csv ("all") and sensitivity/unknown_not_structures/feasibility.csv ("not_structures"); `pairs_no_route_pct`, `connected_length_pct`, `banned_length_pct`, `detour_median_pct`, `detour_p90_pct`. Both files exist, so nothing is taken from the decision log. NOTE: banned_length_pct in the files (all: 4.9 / 4.6 / 6.6% for profiles 1 / 3 / 5) does not match decision-logs/03 section 16 (4.9 / 4.0 / 7.7%); the other figures there agree. The table uses the files; the log was not changed.
- T2 -> recomputed from candidates.csv / candidate_counts.csv with step 9's definitions ("differs" = max minus min over the journey's candidate routes > 0); candidate_summary.csv (rounded to whole %) used as a cross-check.
- T11 median coverage -> ors_routes.csv `coverage` (matched length / ORS distance), median over every ORS route that was found and matched (scored or not), as in decision log 03 section 19.4.
- T12 'restrictions part / preferences part has content' -> explanations.csv `restrictions_change_route`, `preferences_change_route` (True when that part reports a route change). Numbers read back -> `numbers_checked`; wrong -> `numbers_wrong`; fully consistent -> `facts_ok`; material / mentioned -> `material`, `mentioned`; Flesch -> `flesch_ease`; words per sentence -> `words_per_sentence`.
- Generic (T3/T4 candidate level and T6 routing) = equal weights 0.25 WITH the profile's bans. 'Shortest' in the learner tables (acc_shortest) = shortest candidate route, which respects the profile's bans.

## Step 0: anchor check (file value vs expected)

| anchor | expected | file_value | status |
|---|---|---|---|
| acc_learned, medium noise, 100% training | 0.727 | 0.7272 | OK |
| acc_oracle, medium noise, 100% training | 0.726 | 0.7263 | OK |
| acc_generic, medium noise, 100% training | 0.711 | 0.7110 | OK |
| acc_learned, low noise, 100% training | 0.850 | 0.8497 | OK |
| acc_oracle, low noise, 100% training | 0.850 | 0.8504 | OK |
| acc_generic, low noise, 100% training | 0.818 | 0.8179 | OK |
| acc_learned, high noise, 100% training | 0.635 | 0.6349 | OK |
| acc_oracle, high noise, 100% training | 0.634 | 0.6343 | OK |
| acc_generic, high noise, 100% training | 0.625 | 0.6254 | OK |
| weight MAE, low noise, 100% training | 0.014 | 0.0139 | OK |
| weight MAE, medium noise, 100% training | 0.025 | 0.0246 | OK |
| weight MAE, high noise, 100% training | 0.041 | 0.0412 | OK |
| whole-network regret, learned (medium) | 0.000 | 0.0002 | OK |
| whole-network regret, generic (medium) | 0.002 | 0.0018 | OK |
| whole-network regret, shortest_bans (medium) | 0.069 | 0.0689 | OK |
| whole-network regret, shortest_nobans (medium) | 0.077 | 0.0770 | OK |
| whole-network regret, ors (medium) | 0.120 | 0.1199 | OK |
| ORS rows scored | 1248.000 | 1248.0000 | OK |
| ORS rows total | 1280.000 | 1280.0000 | OK |
| oracle mean distance (m) | 1119.490 | 1119.4904 | OK |
| learned mean distance (m), medium | 1122.687 | 1122.6867 | OK |
| distinct seeds | 10.000 | 10.0000 | OK |
| test journeys per repeat (min over repeats) | 16.000 | 16.0000 | OK |
| test journeys per repeat (max over repeats) | 16.000 | 16.0000 | OK |
| profiles | 8.000 | 8.0000 | OK |
| learner n_test_journeys (all rows) | 16.000 | 16.0000 | OK |

All anchors match.

## Cross-checks

- T2 vs candidate_summary.csv (whole-% rounding): all agree
- T8 ban-respecting methods (all noise levels, all scored rows): generic 0 of 1280 rows violate, 0 banned segments; learned 0 of 3840 rows violate, 0 banned segments; oracle 0 of 1280 rows violate, 0 banned segments; shortest_bans 0 of 1280 rows violate, 0 banned segments
- T10 recomputed vs sensitivity/summary.csv: all values agree (to 1e-6)
- sensitivity/baseline vs main outputs, learned regret difference: 0.00e+00

## Tables

### T1. Feasibility on 300 random pairs (seed 42, >= 500 m apart): "all" vs "not_structures"

File: `T1_feasibility.csv`

| profile | pairs_no_route_pct_all | pairs_no_route_pct_not_structures | connected_length_pct_all | connected_length_pct_not_structures | banned_length_pct_all | banned_length_pct_not_structures | detour_median_pct_all | detour_median_pct_not_structures | detour_p90_pct_all | detour_p90_pct_not_structures | source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 none (reference) | 0.000 | 0.000 | 100.000 | 100.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 1 Self-propelling, effort-sensitive | 91.300 | 86.700 | 39.100 | 40.100 | 4.900 | 1.900 | 6.800 | 6.000 | 52.900 | 46.300 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 2 Powered chair, kerb-sensitive | 6.300 | 6.300 | 96.900 | 96.900 | 0.800 | 0.800 | 2.700 | 2.700 | 30.900 | 30.900 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 3 Low stamina, distance-sensitive | 88.700 | 65.300 | 42.300 | 58.800 | 4.600 | 1.600 | 4.300 | 14.900 | 23.700 | 48.400 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 4 Everyday manual user, balanced | 3.000 | 3.000 | 98.400 | 98.400 | 0.500 | 0.500 | 0.000 | 0.000 | 5.200 | 5.200 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 5 Strict, avoids slopes | 92.300 | 89.300 | 37.300 | 38.200 | 6.600 | 3.600 | 18.300 | 15.100 | 80.200 | 74.800 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 6 Companion-assisted | 0.000 | 0.000 | 100.000 | 100.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 7 Barrier-tolerant | 0.000 | 0.000 | 100.000 | 100.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |
| 8 Barrier-averse, no walls | 0.000 | 0.000 | 100.000 | 100.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | feasibility.csv / sensitivity/unknown_not_structures/feasibility.csv |

Note: Source files store values to 1 decimal (step 6 rounds), so 3 decimals cannot be given without re-running step 6. Detour % is over pairs that still have a route. Profile 0 = no bans (reference).

### T2. Candidate route sets per distinct ban set (80 journeys each)

File: `T2_candidates.csv`

| ban_set | profiles | journeys | mean_routes | pct_journeys_5plus_routes | min_routes | median_longest_vs_shortest_pct | pct_steep_m_differ | pct_steps_differ | pct_kerb_differs |
|---|---|---|---|---|---|---|---|---|---|
| grade_12+raised_kerb+steps | 1 | 80 | 7.750 | 95.000 | 4 | 41.945 | 97.500 | 0.000 | 98.750 |
| grade_12+steps | 3 | 80 | 7.750 | 95.000 | 4 | 41.770 | 97.500 | 0.000 | 98.750 |
| grade_20+raised_kerb+steps | 5 | 80 | 7.075 | 87.500 | 3 | 38.775 | 0.000 | 0.000 | 96.250 |
| none | 6,7,8 | 80 | 7.963 | 100.000 | 5 | 42.477 | 100.000 | 55.000 | 98.750 |
| raised_kerb+steps | 2 | 80 | 7.950 | 98.750 | 4 | 41.613 | 100.000 | 0.000 | 98.750 |
| steps | 4 | 80 | 7.975 | 100.000 | 6 | 42.161 | 100.000 | 0.000 | 98.750 |

Note: One candidate set per distinct ban set, shared by the profiles listed. 'Differ' = the journey's candidate routes do not all have the same value of that feature.

### T3. Learner by noise and training fraction (all profiles pooled; mean and SD across the 10 repeats)

File: `T3_learner_noise_trainfrac.csv`

| noise | train_frac | acc_learned_mean | acc_learned_sd | acc_oracle_mean | acc_oracle_sd | acc_generic_mean | acc_generic_sd | acc_shortest_mean | acc_shortest_sd | weight_mae_mean | weight_mae_sd | top1_learned_mean | top1_learned_sd | top1_generic_mean | top1_generic_sd | regret_learned_mean | regret_learned_sd | regret_generic_mean | regret_generic_sd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| low | 0.100 | 0.846 | 0.010 | 0.850 | 0.010 | 0.818 | 0.008 | 0.661 | 0.017 | 0.037 | 0.008 | 0.930 | 0.029 | 0.825 | 0.031 | 0.0003 | 0.0002 | 0.0027 | 0.0011 |
| low | 0.250 | 0.849 | 0.011 | 0.850 | 0.010 | 0.818 | 0.008 | 0.661 | 0.017 | 0.025 | 0.006 | 0.954 | 0.027 | 0.825 | 0.031 | 0.0002 | 0.0001 | 0.0027 | 0.0011 |
| low | 0.500 | 0.850 | 0.009 | 0.850 | 0.010 | 0.818 | 0.008 | 0.661 | 0.017 | 0.018 | 0.004 | 0.964 | 0.018 | 0.825 | 0.031 | 0.0001 | 0.0001 | 0.0027 | 0.0011 |
| low | 1.000 | 0.850 | 0.011 | 0.850 | 0.010 | 0.818 | 0.008 | 0.661 | 0.017 | 0.014 | 0.004 | 0.973 | 0.017 | 0.825 | 0.031 | 0.0000 | 0.0000 | 0.0027 | 0.0011 |
| medium | 0.100 | 0.721 | 0.015 | 0.726 | 0.017 | 0.711 | 0.014 | 0.611 | 0.012 | 0.068 | 0.012 | 0.866 | 0.053 | 0.825 | 0.031 | 0.0015 | 0.0010 | 0.0027 | 0.0011 |
| medium | 0.250 | 0.725 | 0.016 | 0.726 | 0.017 | 0.711 | 0.014 | 0.611 | 0.012 | 0.045 | 0.009 | 0.906 | 0.044 | 0.825 | 0.031 | 0.0005 | 0.0003 | 0.0027 | 0.0011 |
| medium | 0.500 | 0.726 | 0.017 | 0.726 | 0.017 | 0.711 | 0.014 | 0.611 | 0.012 | 0.034 | 0.008 | 0.930 | 0.040 | 0.825 | 0.031 | 0.0002 | 0.0002 | 0.0027 | 0.0011 |
| medium | 1.000 | 0.727 | 0.018 | 0.726 | 0.017 | 0.711 | 0.014 | 0.611 | 0.012 | 0.025 | 0.003 | 0.947 | 0.025 | 0.825 | 0.031 | 0.0001 | 0.0001 | 0.0027 | 0.0011 |
| high | 0.100 | 0.628 | 0.011 | 0.634 | 0.010 | 0.625 | 0.011 | 0.567 | 0.012 | 0.123 | 0.014 | 0.764 | 0.021 | 0.825 | 0.031 | 0.0035 | 0.0007 | 0.0027 | 0.0011 |
| high | 0.250 | 0.633 | 0.011 | 0.634 | 0.010 | 0.625 | 0.011 | 0.567 | 0.012 | 0.081 | 0.013 | 0.852 | 0.034 | 0.825 | 0.031 | 0.0014 | 0.0008 | 0.0027 | 0.0011 |
| high | 0.500 | 0.634 | 0.012 | 0.634 | 0.010 | 0.625 | 0.011 | 0.567 | 0.012 | 0.055 | 0.009 | 0.905 | 0.020 | 0.825 | 0.031 | 0.0005 | 0.0002 | 0.0027 | 0.0011 |
| high | 1.000 | 0.635 | 0.011 | 0.634 | 0.010 | 0.625 | 0.011 | 0.567 | 0.012 | 0.041 | 0.010 | 0.924 | 0.023 | 0.825 | 0.031 | 0.0003 | 0.0002 | 0.0027 | 0.0011 |

Note: Candidate-level measures on the test journeys' candidate routes. Regret here is candidate level (4 decimals). top1 = share of test journeys where the method's top-ranked candidate is the truly best one.

### T4. Learner by profile (medium noise, 100% training; mean and SD across repeats)

File: `T4_learner_by_profile.csv`

| profile | acc_learned_mean | acc_learned_sd | acc_oracle_mean | acc_oracle_sd | acc_generic_mean | acc_generic_sd | acc_shortest_mean | acc_shortest_sd | weight_mae_mean | weight_mae_sd | top1_learned_mean | top1_learned_sd | top1_generic_mean | top1_generic_sd | regret_learned_mean | regret_learned_sd | regret_generic_mean | regret_generic_sd | varying_features |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.698 | 0.034 | 0.697 | 0.034 | 0.684 | 0.038 | 0.582 | 0.022 | 0.027 | 0.010 | 0.938 | 0.059 | 0.844 | 0.107 | 0.0001 | 0.0002 | 0.0009 | 0.0008 | distance,gradient,kerb |
| 2 | 0.733 | 0.028 | 0.736 | 0.027 | 0.709 | 0.023 | 0.592 | 0.024 | 0.020 | 0.009 | 0.956 | 0.051 | 0.781 | 0.119 | 0.0001 | 0.0001 | 0.0033 | 0.0026 | distance,gradient,kerb |
| 3 | 0.716 | 0.032 | 0.715 | 0.031 | 0.678 | 0.032 | 0.677 | 0.030 | 0.035 | 0.020 | 0.912 | 0.107 | 0.625 | 0.088 | 0.0002 | 0.0005 | 0.0073 | 0.0043 | distance,gradient,kerb |
| 4 | 0.758 | 0.027 | 0.758 | 0.023 | 0.747 | 0.025 | 0.627 | 0.020 | 0.026 | 0.014 | 0.950 | 0.057 | 0.894 | 0.072 | 0.0001 | 0.0002 | 0.0010 | 0.0008 | distance,gradient,kerb |
| 5 | 0.690 | 0.038 | 0.689 | 0.035 | 0.689 | 0.035 | 0.625 | 0.032 | 0.021 | 0.012 | 0.994 | 0.020 | 1.000 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | distance,kerb |
| 6 | 0.736 | 0.024 | 0.731 | 0.023 | 0.728 | 0.022 | 0.592 | 0.025 | 0.028 | 0.018 | 0.906 | 0.079 | 0.881 | 0.069 | 0.0002 | 0.0003 | 0.0006 | 0.0006 | distance,gradient,steps,kerb |
| 7 | 0.742 | 0.023 | 0.740 | 0.024 | 0.735 | 0.022 | 0.627 | 0.021 | 0.017 | 0.008 | 0.975 | 0.060 | 0.794 | 0.084 | 0.0002 | 0.0004 | 0.0023 | 0.0007 | distance,gradient,steps,kerb |
| 8 | 0.746 | 0.020 | 0.745 | 0.017 | 0.718 | 0.017 | 0.563 | 0.017 | 0.022 | 0.006 | 0.944 | 0.062 | 0.781 | 0.099 | 0.0002 | 0.0004 | 0.0066 | 0.0044 | distance,gradient,steps,kerb |

Note: Each profile has a single varying-feature set in every repeat.

### T5. True vs learned weights per profile and feature (medium noise, 100% training; mean and SD across repeats)

File: `T5_weights.csv`

| profile | feature | true_weight_original | true_weight_rescaled | learned_weight_mean | learned_weight_sd | learnable |
|---|---|---|---|---|---|---|
| 1 | distance | 0.250 | 0.250 | 0.243 | 0.033 | yes |
| 1 | gradient | 0.500 | 0.500 | 0.499 | 0.035 | yes |
| 1 | steps | 0.000 | n/a | n/a | n/a | n/a (no variation) |
| 1 | kerb | 0.250 | 0.250 | 0.258 | 0.028 | yes |
| 2 | distance | 0.250 | 0.250 | 0.248 | 0.033 | yes |
| 2 | gradient | 0.200 | 0.200 | 0.204 | 0.016 | yes |
| 2 | steps | 0.000 | n/a | n/a | n/a | n/a (no variation) |
| 2 | kerb | 0.550 | 0.550 | 0.547 | 0.026 | yes |
| 3 | distance | 0.600 | 0.600 | 0.598 | 0.051 | yes |
| 3 | gradient | 0.300 | 0.300 | 0.296 | 0.059 | yes |
| 3 | steps | 0.000 | n/a | n/a | n/a | n/a (no variation) |
| 3 | kerb | 0.100 | 0.100 | 0.106 | 0.021 | yes |
| 4 | distance | 0.350 | 0.350 | 0.331 | 0.039 | yes |
| 4 | gradient | 0.250 | 0.250 | 0.265 | 0.020 | yes |
| 4 | steps | 0.000 | n/a | n/a | n/a | n/a (no variation) |
| 4 | kerb | 0.400 | 0.400 | 0.404 | 0.026 | yes |
| 5 | distance | 0.400 | 0.500 | 0.494 | 0.025 | yes |
| 5 | gradient | 0.200 | n/a | n/a | n/a | n/a (no variation) |
| 5 | steps | 0.000 | n/a | n/a | n/a | n/a (no variation) |
| 5 | kerb | 0.400 | 0.500 | 0.506 | 0.025 | yes |
| 6 | distance | 0.200 | 0.200 | 0.173 | 0.052 | yes |
| 6 | gradient | 0.150 | 0.150 | 0.155 | 0.022 | yes |
| 6 | steps | 0.400 | 0.400 | 0.401 | 0.031 | yes |
| 6 | kerb | 0.250 | 0.250 | 0.270 | 0.035 | yes |
| 7 | distance | 0.400 | 0.400 | 0.386 | 0.029 | yes |
| 7 | gradient | 0.250 | 0.250 | 0.253 | 0.019 | yes |
| 7 | steps | 0.200 | 0.200 | 0.210 | 0.012 | yes |
| 7 | kerb | 0.150 | 0.150 | 0.150 | 0.022 | yes |
| 8 | distance | 0.100 | 0.100 | 0.079 | 0.029 | yes |
| 8 | gradient | 0.100 | 0.100 | 0.110 | 0.018 | yes |
| 8 | steps | 0.450 | 0.450 | 0.448 | 0.023 | yes |
| 8 | kerb | 0.350 | 0.350 | 0.362 | 0.020 | yes |

Note: Learned weights are rescaled to sum 1 over the features that vary; the true weight is rescaled the same way for comparison (original weight from profiles.py shown too). 'n/a' = the feature never varies among the candidate routes (banned, or for profile 5 gradient removed by the 1 in 20 ban), so its weight cannot be learned.

### T6. Whole-network routing, medium noise, test journeys, all repeats

File: `T6_routing_medium.csv`

| scope | method | rows | rows_scored | journeys_scored | regret_mean | regret_sd_repeats | distance_m | steep_m | steps_m | kerb_units | max_grade_pct | unknown_grad_m | violation_pct | ms_per_route |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | oracle | 1280 | 1280 | 70 | 0.0000 | 0.0000 | 1119.490 | 1.347 | 0.000 | 0.287 | 5.143 | 0.989 | 0.000 | 2.230 |
| all | learned | 1280 | 1280 | 70 | 0.0002 | 0.0001 | 1122.687 | 1.430 | 0.000 | 0.277 | 5.160 | 0.960 | 0.000 | 2.238 |
| all | generic | 1280 | 1280 | 70 | 0.0018 | 0.0001 | 1118.749 | 0.780 | 0.000 | 0.250 | 4.826 | 0.689 | 0.000 | 2.196 |
| all | shortest_bans | 1280 | 1280 | 70 | 0.0689 | 0.0131 | 1012.633 | 15.368 | 0.787 | 2.438 | 8.292 | 4.288 | 0.000 | 2.413 |
| all | shortest_nobans | 1280 | 1280 | 70 | 0.0770 | 0.0165 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 45.547 | 2.673 |
| all | ors | 1280 | 1248 | 68 | 0.1199 | 0.0128 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 41.106 | n/a |
| 1 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1147.335 | 0.545 | 0.000 | 0.202 | 4.411 | 0.000 | 0.000 | 2.026 |
| 1 | learned | 160 | 160 | 70 | 0.0000 | 0.0001 | 1147.734 | 0.548 | 0.000 | 0.202 | 4.428 | 0.000 | 0.000 | 2.023 |
| 1 | generic | 160 | 160 | 70 | 0.0000 | 0.0001 | 1147.006 | 0.561 | 0.000 | 0.202 | 4.438 | 0.000 | 0.000 | 2.073 |
| 1 | shortest_bans | 160 | 160 | 70 | 0.0609 | 0.0132 | 1078.019 | 10.502 | 0.000 | 2.093 | 5.982 | 0.000 | 0.000 | 2.120 |
| 1 | shortest_nobans | 160 | 160 | 70 | 0.0898 | 0.0201 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 94.375 | 2.756 |
| 1 | ors | 160 | 156 | 68 | 0.1334 | 0.0173 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 82.692 | n/a |
| 2 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1142.514 | 3.361 | 0.000 | 0.014 | 6.083 | 2.531 | 0.000 | 2.300 |
| 2 | learned | 160 | 160 | 70 | 0.0002 | 0.0004 | 1148.689 | 2.943 | 0.000 | 0.014 | 5.911 | 2.271 | 0.000 | 2.269 |
| 2 | generic | 160 | 160 | 70 | 0.0014 | 0.0004 | 1135.837 | 0.934 | 0.000 | 0.133 | 4.908 | 1.489 | 0.000 | 2.204 |
| 2 | shortest_bans | 160 | 160 | 70 | 0.0725 | 0.0178 | 1027.277 | 18.603 | 0.000 | 1.552 | 9.278 | 6.234 | 0.000 | 2.447 |
| 2 | shortest_nobans | 160 | 160 | 70 | 0.1114 | 0.0189 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 77.500 | 2.573 |
| 2 | ors | 160 | 156 | 68 | 0.1977 | 0.0206 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 67.308 | n/a |
| 3 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1048.415 | 0.713 | 0.000 | 0.798 | 4.607 | 0.000 | 0.000 | 2.123 |
| 3 | learned | 160 | 160 | 70 | 0.0002 | 0.0005 | 1045.690 | 1.239 | 0.000 | 0.792 | 4.660 | 0.000 | 0.000 | 2.161 |
| 3 | generic | 160 | 160 | 70 | 0.0064 | 0.0014 | 1096.923 | 0.511 | 0.000 | 0.333 | 4.379 | 0.000 | 0.000 | 2.077 |
| 3 | shortest_bans | 160 | 160 | 70 | 0.0324 | 0.0065 | 1011.465 | 12.496 | 0.000 | 3.178 | 6.018 | 0.000 | 0.000 | 2.201 |
| 3 | shortest_nobans | 160 | 160 | 70 | 0.0283 | 0.0103 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 86.875 | 2.648 |
| 3 | ors | 160 | 156 | 68 | 0.0590 | 0.0088 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 80.769 | n/a |
| 4 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1081.573 | 1.599 | 0.000 | 0.223 | 5.433 | 1.286 | 0.000 | 2.335 |
| 4 | learned | 160 | 160 | 70 | 0.0001 | 0.0001 | 1084.168 | 1.565 | 0.000 | 0.219 | 5.402 | 1.203 | 0.000 | 2.355 |
| 4 | generic | 160 | 160 | 70 | 0.0003 | 0.0003 | 1078.999 | 1.058 | 0.000 | 0.274 | 5.183 | 1.006 | 0.000 | 2.244 |
| 4 | shortest_bans | 160 | 160 | 70 | 0.0877 | 0.0165 | 943.725 | 21.361 | 0.000 | 2.679 | 10.014 | 6.283 | 0.000 | 2.519 |
| 4 | shortest_nobans | 160 | 160 | 70 | 0.0843 | 0.0157 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 11.250 | 2.569 |
| 4 | ors | 160 | 156 | 68 | 0.1516 | 0.0156 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 0.000 | n/a |
| 5 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1254.227 | 0.000 | 0.000 | 0.233 | 4.154 | 0.000 | 0.000 | 1.961 |
| 5 | learned | 160 | 160 | 70 | 0.0000 | 0.0000 | 1254.227 | 0.000 | 0.000 | 0.233 | 4.154 | 0.000 | 0.000 | 1.896 |
| 5 | generic | 160 | 160 | 70 | 0.0000 | 0.0000 | 1254.227 | 0.000 | 0.000 | 0.233 | 4.154 | 0.000 | 0.000 | 1.975 |
| 5 | shortest_bans | 160 | 160 | 70 | 0.0487 | 0.0094 | 1216.773 | 0.000 | 0.000 | 2.055 | 4.112 | 0.000 | 0.000 | 1.919 |
| 5 | shortest_nobans | 160 | 160 | 70 | 0.0531 | 0.0153 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 94.375 | 2.670 |
| 5 | ors | 160 | 156 | 68 | 0.1248 | 0.0184 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 98.077 | n/a |
| 6 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1090.241 | 1.586 | 0.000 | 0.189 | 5.466 | 1.343 | 0.000 | 2.380 |
| 6 | learned | 160 | 160 | 70 | 0.0004 | 0.0006 | 1102.403 | 1.991 | 0.000 | 0.145 | 5.673 | 1.724 | 0.000 | 2.463 |
| 6 | generic | 160 | 160 | 70 | 0.0003 | 0.0002 | 1078.999 | 1.058 | 0.000 | 0.274 | 5.183 | 1.006 | 0.000 | 2.314 |
| 6 | shortest_bans | 160 | 160 | 70 | 0.0848 | 0.0246 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.698 |
| 6 | shortest_nobans | 160 | 160 | 70 | 0.0848 | 0.0246 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.705 |
| 6 | ors | 160 | 156 | 68 | 0.0945 | 0.0097 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 0.000 | n/a |
| 7 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1024.570 | 2.071 | 0.000 | 0.611 | 6.063 | 0.946 | 0.000 | 2.339 |
| 7 | learned | 160 | 160 | 70 | 0.0001 | 0.0002 | 1027.701 | 2.021 | 0.000 | 0.591 | 6.031 | 0.946 | 0.000 | 2.464 |
| 7 | generic | 160 | 160 | 70 | 0.0024 | 0.0006 | 1078.999 | 1.058 | 0.000 | 0.274 | 5.183 | 1.006 | 0.000 | 2.363 |
| 7 | shortest_bans | 160 | 160 | 70 | 0.0558 | 0.0152 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.699 |
| 7 | shortest_nobans | 160 | 160 | 70 | 0.0558 | 0.0152 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.698 |
| 7 | ors | 160 | 156 | 68 | 0.0724 | 0.0078 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 0.000 | n/a |
| 8 | oracle | 160 | 160 | 70 | 0.0000 | 0.0000 | 1167.048 | 0.901 | 0.000 | 0.027 | 4.927 | 1.806 | 0.000 | 2.377 |
| 8 | learned | 160 | 160 | 70 | 0.0001 | 0.0001 | 1170.882 | 1.134 | 0.000 | 0.020 | 5.020 | 1.539 | 0.000 | 2.273 |
| 8 | generic | 160 | 160 | 70 | 0.0034 | 0.0007 | 1078.999 | 1.058 | 0.000 | 0.274 | 5.183 | 1.006 | 0.000 | 2.314 |
| 8 | shortest_bans | 160 | 160 | 70 | 0.1082 | 0.0282 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.697 |
| 8 | shortest_nobans | 160 | 160 | 70 | 0.1082 | 0.0282 | 941.267 | 19.993 | 2.098 | 2.651 | 10.311 | 7.263 | 0.000 | 2.767 |
| 8 | ors | 160 | 156 | 68 | 0.1257 | 0.0131 | 1015.231 | 20.140 | 0.000 | 4.612 | 10.191 | 7.503 | 0.000 | n/a |

Note: ORS: 78 of 80 journeys scored (ors_routes.csv); 1,248 of 1,280 ORS rows. ORS means are over scored rows only. journeys_scored = distinct journeys among the scored rows (test journeys across the 10 repeats). Regret SD = SD of the 10 per-repeat means. Violation % over scored rows. ms_per_route is n/a for ORS (computed on ORS's servers). Oracle and generic do not depend on the noise level.

### T7. Whole-network regret for oracle, learned and generic by noise level

File: `T7_regret_by_noise.csv`

| noise | method | rows_scored | regret_mean | regret_sd_repeats | depends_on_noise |
|---|---|---|---|---|---|
| low | oracle | 1280 | 0.0000 | 0.0000 | no (same routes at every noise level) |
| low | learned | 1280 | 0.0000 | 0.0000 | yes |
| low | generic | 1280 | 0.0018 | 0.0001 | no (same routes at every noise level) |
| medium | oracle | 1280 | 0.0000 | 0.0000 | no (same routes at every noise level) |
| medium | learned | 1280 | 0.0002 | 0.0001 | yes |
| medium | generic | 1280 | 0.0018 | 0.0001 | no (same routes at every noise level) |
| high | oracle | 1280 | 0.0000 | 0.0000 | no (same routes at every noise level) |
| high | learned | 1280 | 0.0009 | 0.0007 | yes |
| high | generic | 1280 | 0.0018 | 0.0001 | no (same routes at every noise level) |

Note: Medium included for comparison. Oracle (true weights) and generic (equal weights) do not use the learner, so their routes and regret are identical at every noise level.

### T8. Share of routes breaking each of the profile's bans (%), profiles 1-5

File: `T8_violations_by_rule.csv`

| method | profile | rows_scored | any_rule_pct | steps_pct | raised_kerb_pct | steep_pct | unknown_gradient_pct |
|---|---|---|---|---|---|---|---|
| shortest_nobans | 1 | 160 | 94.375 | 11.250 | 72.500 | 86.875 | 20.000 |
| shortest_nobans | 2 | 160 | 77.500 | 11.250 | 72.500 | n/a | n/a |
| shortest_nobans | 3 | 160 | 86.875 | 11.250 | n/a | 86.875 | 20.000 |
| shortest_nobans | 4 | 160 | 11.250 | 11.250 | n/a | n/a | n/a |
| shortest_nobans | 5 | 160 | 94.375 | 11.250 | 72.500 | 94.375 | 20.000 |
| ors | 1 | 156 | 82.692 | 0.000 | 67.308 | 80.769 | 14.103 |
| ors | 2 | 156 | 67.308 | 0.000 | 67.308 | n/a | n/a |
| ors | 3 | 156 | 80.769 | 0.000 | n/a | 80.769 | 14.103 |
| ors | 4 | 156 | 0.000 | 0.000 | n/a | n/a | n/a |
| ors | 5 | 156 | 98.077 | 0.000 | 67.308 | 98.077 | 14.103 |

Note: n/a = the profile has no such rule. A route can break several rules, so the rule columns do not add up to 'any'. Profiles 6-8 have no bans. Ban-respecting methods: generic: 0 of 1280 routes breach; learned: 0 of 3840 routes breach; oracle: 0 of 1280 routes breach; shortest_bans: 0 of 1280 routes breach (learned counted at all three noise levels).

### T9. Paired learned vs generic (medium noise): generic regret minus learned regret, same repeat, profile and journey

File: `T9_paired_learned_vs_generic.csv`

| scope | pairs | journeys | diff_mean | diff_ci_lo | diff_ci_hi | pct_same | pct_learned_better | pct_generic_better | repeats_learned_better | repeats_total |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1280 | 70 | 0.0016 | 0.0012 | 0.0022 | 74.062 | 22.422 | 3.516 | 10 | 10 |
| 1 | 160 | 70 | -0.0000 | -0.0001 | 0.0000 | 97.500 | 1.250 | 1.250 | 1 | 10 |
| 2 | 160 | 70 | 0.0012 | 0.0007 | 0.0018 | 73.125 | 26.250 | 0.625 | 9 | 10 |
| 3 | 160 | 70 | 0.0061 | 0.0037 | 0.0090 | 53.125 | 43.750 | 3.125 | 10 | 10 |
| 4 | 160 | 70 | 0.0002 | 0.0001 | 0.0005 | 85.000 | 10.625 | 4.375 | 8 | 10 |
| 5 | 160 | 70 | 0.0000 | 0.0000 | 0.0000 | 100.000 | 0.000 | 0.000 | 0 | 10 |
| 6 | 160 | 70 | -0.0001 | -0.0004 | 0.0001 | 68.750 | 18.750 | 12.500 | 5 | 10 |
| 7 | 160 | 70 | 0.0022 | 0.0013 | 0.0032 | 57.500 | 36.875 | 5.625 | 10 | 10 |
| 8 | 160 | 70 | 0.0033 | 0.0023 | 0.0044 | 57.500 | 41.875 | 0.625 | 10 | 10 |

Note: Positive = learned better. 95% interval: percentile bootstrap over journeys, 5,000 draws, numpy seed 42. Only 70 of the 80 journeys fall in a test set in any of the 10 repeats (10 are never tested, so have no paired rows); the 70 tested journeys are resampled with replacement and every row of a drawn journey (all its repeats and, for 'all', all profiles) is kept together. 'Same' = |difference| <= 1e-09. repeats_learned_better = repeats whose mean difference is > 0 (not a significance test: repeats reuse the same journeys).

### T10. Sensitivity scenarios (medium noise, 100% training, test journeys)

File: `T10_sensitivity.csv`

| scenario | pairs | mean_routes | acc_learned | acc_oracle | acc_generic | weight_mae | regret_learned | regret_generic | regret_shortest_bans | regret_shortest_nobans | distance_learned_m | shortest_nobans_violation_pct | gap_learned_minus_oracle_acc | gap_learned_minus_generic_acc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 80 | 7.744 | 0.727 | 0.726 | 0.711 | 0.025 | 0.0002 | 0.0018 | 0.0689 | 0.0770 | 1122.687 | 45.547 | 0.001 | 0.016 |
| detour_1.3 | 80 | 7.242 | 0.727 | 0.728 | 0.709 | 0.028 | 0.0002 | 0.0020 | 0.0813 | 0.0924 | 1127.299 | 45.547 | -0.001 | 0.018 |
| detour_2.0 | 80 | 7.794 | 0.749 | 0.749 | 0.733 | 0.022 | 0.0001 | 0.0017 | 0.0749 | 0.0866 | 1136.304 | 45.547 | -0.000 | 0.015 |
| overlap_0.5 | 80 | 7.167 | 0.723 | 0.725 | 0.708 | 0.022 | 0.0002 | 0.0017 | 0.0672 | 0.0753 | 1122.921 | 45.547 | -0.001 | 0.015 |
| overlap_0.7 | 80 | 7.933 | 0.735 | 0.736 | 0.718 | 0.024 | 0.0002 | 0.0021 | 0.0819 | 0.0931 | 1131.499 | 45.547 | -0.001 | 0.017 |
| unknown_not_structures | 80 | 7.662 | 0.749 | 0.749 | 0.731 | 0.023 | 0.0002 | 0.0020 | 0.0688 | 0.0721 | 1140.163 | 41.094 | -0.000 | 0.018 |
| unknown_as_steep | 80 | 7.744 | 0.721 | 0.721 | 0.706 | 0.024 | 0.0001 | 0.0020 | 0.0659 | 0.0714 | 1118.491 | 45.547 | 0.001 | 0.015 |

Note: Recomputed from each scenario's learner_results.csv, routing_results.csv and candidate_counts.csv (regret to 4 decimals). Gaps are accuracy differences. Violation % pools all 8 profiles (profiles 6-8 have no bans, so contribute 0). In unknown_as_steep the gradient reference changes, so regret is not on exactly the same scale as the other scenarios.

### T11. ORS matching tolerance 2 / 3 / 5 m (cached ORS routes, no new calls)

File: `T11_ors_tolerance.csv`

| tol_m | source | journeys_scored | journeys_total | median_coverage | median_coverage_scored | rows_scored | ors_regret | violation_pct_p1 | violation_pct_p2 | violation_pct_p3 | violation_pct_p4 | violation_pct_p5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | outputs/sensitivity/ors_tol_2 | 79 | 80 | 1.025 | 1.025 | 1256 | 0.1129 | 82.803 | 67.516 | 80.892 | 0.000 | 98.089 |
| 3 | outputs | 78 | 80 | 1.051 | 1.051 | 1248 | 0.1199 | 82.692 | 67.308 | 80.769 | 0.000 | 98.077 |
| 5 | outputs/sensitivity/ors_tol_5 | 26 | 80 | 1.223 | 1.112 | 440 | 0.1093 | 76.364 | 56.364 | 70.909 | 7.273 | 100.000 |

Note: median_coverage = over every found and matched ORS route; median_coverage_scored = over routes passing the 0.85-1.15 check. 3 m is the main run. The 5 m figures rest on few journeys and are not comparable.

### T12. Explanation layer checks (1,280 explanations, learned routes at medium noise)

File: `T12_explanations.csv`

| scope | measure | value |
|---|---|---|
| all | explanations | 1280.000 |
| all | numbers read back | 8861.000 |
| all | wrong numbers | 0.000 |
| all | % fully consistent | 100.000 |
| all | material differences | 5493.000 |
| all | material differences mentioned | 5493.000 |
| all | % material mentioned | 100.000 |
| all | Flesch reading ease mean | 77.875 |
| all | Flesch min | 66.287 |
| all | Flesch max | 91.187 |
| all | words per sentence mean | 8.384 |
| all | words per sentence min | 6.333 |
| all | words per sentence max | 11.400 |
| profile 1 | n | 160.000 |
| profile 1 | % restrictions part reports a change | 93.125 |
| profile 1 | % preferences part reports a change | 83.750 |
| profile 2 | n | 160.000 |
| profile 2 | % restrictions part reports a change | 65.000 |
| profile 2 | % preferences part reports a change | 88.750 |
| profile 3 | n | 160.000 |
| profile 3 | % restrictions part reports a change | 86.875 |
| profile 3 | % preferences part reports a change | 88.125 |
| profile 4 | n | 160.000 |
| profile 4 | % restrictions part reports a change | 11.250 |
| profile 4 | % preferences part reports a change | 96.250 |
| profile 5 | n | 160.000 |
| profile 5 | % restrictions part reports a change | 94.375 |
| profile 5 | % preferences part reports a change | 59.375 |
| profile 6 | n | 160.000 |
| profile 6 | % restrictions part reports a change | 0.000 |
| profile 6 | % preferences part reports a change | 96.250 |
| profile 7 | n | 160.000 |
| profile 7 | % restrictions part reports a change | 0.000 |
| profile 7 | % preferences part reports a change | 96.250 |
| profile 8 | n | 160.000 |
| profile 8 | % restrictions part reports a change | 0.000 |
| profile 8 | % preferences part reports a change | 96.250 |

Note: Values are numbers of explanations / numbers, percentages or scores. Profiles 6-8 have no restrictions; their restrictions part always reads 'This profile has no hard restrictions.' (text present, no route change). Flesch is approximate (simple syllable rule, numbers not counted as words).

### T13. Example explanations, copied exactly from outputs/explanations.md

File: `T13_example_explanations.csv`

| profile | od_id | repeat | md_header | restrictions_part | preferences_part |
|---|---|---|---|---|---|
| 3 | 7 | 0 | ### Journey 7 (repeats 0, 6) | - **Hard restrictions:** The plain shortest route is 883 m. The hard restrictions make the route 86 m longer. The new route has 1 fewer kerb crossing not confirmed as lowered and has 5 m more steep ground. Its maximum gradient falls from 9.9% to 8.3%. | - **Learned preferences:** The shortest allowed route is 969 m. The learned preferences make the route 50 m longer. The new route has 3 fewer kerb crossings not confirmed as lowered and has 9 m less steep ground. |
| 4 | 29 | 0 | ### Journey 29 (repeats 0, 2, 3) | - **Hard restrictions:** The plain shortest route is 896 m. The hard restrictions change the route but keep its length about the same. The new route avoids 26 m of steps, has 7 m less steep ground and has 10 m less unmeasured gradient. Its maximum gradient falls from 16.1% to 9.7%. | - **Learned preferences:** The shortest allowed route is 917 m. The learned preferences make the route 93 m longer. The new route has 4 fewer kerb crossings not confirmed as lowered. Its maximum gradient falls from 9.7% to 3.8%. |
| 6 | 7 | 0 | ### Journey 7 (repeats 0, 3) | - **Hard restrictions:** This profile has no hard restrictions. | - **Learned preferences:** The shortest allowed route is 883 m. The learned preferences make the route 263 m longer. The new route has 4 fewer kerb crossings not confirmed as lowered and has 24 m less steep ground. Its maximum gradient falls from 9.9% to 5.1%. |

Note: Chosen as the first test journey (lowest repeat, then lowest journey id) meeting: profile 3 - restrictions and preferences both change the route; profile 4 - restrictions and preferences both change the route; profile 6 - preferences change the route (no restrictions). md_header lists every repeat that shares the same text.

### T14. Reference values (largest value of each feature over the training journeys' candidate routes), across the 10 repeats

File: `T14_reference_values.csv`

| feature | unit | mean | min | max | normalisation_json_all_journeys |
|---|---|---|---|---|---|
| distance | m | 2844.500 | 2724.200 | 2964.800 | 2964.800 |
| gradient | m steeper than 1 in 20 | 159.300 | 125.600 | 172.900 | 172.900 |
| steps | m of steps | 26.300 | 26.300 | 26.300 | 26.300 |
| kerb | kerb units | 13.500 | 13.500 | 13.500 | 13.500 |

Note: Per-repeat references (learner_results.csv) are the ones the learner and router use. normalisation.json is step 10's single reference over all journeys, shown for comparison only.

## Figures

Each figure is saved as PNG (300 dpi) and PDF, with the plotted data in figN_data.csv. Method colours (Okabe-Ito): oracle black, learned blue #0072B2, generic orange #E69F00, shortest_bans green #009E73, shortest_nobans grey #999999, ORS red #D55E00; markers and line styles differ too. No titles inside figures.

- `fig1_learning_curve.png` / `fig1_learning_curve.pdf` / `fig1_learning_curve_data.csv`: Weight-recovery MAE vs training fraction, one line per noise level; band = SD across the 10 repeats (all profiles pooled within each repeat).
- `fig2_accuracy_noise.png` / `fig2_accuracy_noise.pdf` / `fig2_accuracy_noise_data.csv`: Pairwise accuracy of learned, oracle, generic and shortest-candidate at each noise level (100% training data); error bars = SD across repeats; points dodged horizontally.
- `fig3_weight_recovery.png` / `fig3_weight_recovery.pdf` / `fig3_weight_recovery_data.csv`: Per profile: true (rescaled) vs learned weight per feature at medium noise, 100% data; error bars = SD across repeats; hatched 'n/a' = feature with no variation (unlearnable).
- `fig4_regret_by_method.png` / `fig4_regret_by_method.pdf` / `fig4_regret_by_method_data.csv`: Mean whole-network regret per method at medium noise (log axis); error bars = SD across repeats (lower bar truncated at 90% of the mean where SD exceeds it); oracle omitted (0 by definition); ORS on 78 scored journeys.
- `fig5_violations.png` / `fig5_violations.pdf` / `fig5_violations_data.csv`: Share of routes breaking each of the profile's bans, by rule, for plain shortest and ORS, profiles 1-5 ('–' = the profile has no such rule); medium noise rows, scored routes.
- `fig6_paired_difference.png` / `fig6_paired_difference.pdf` / `fig6_paired_difference_data.csv`: Mean paired difference (generic minus learned regret, medium noise) per profile and overall, with 95% percentile bootstrap interval over journeys (5,000 draws, seed 42); zero line.
- `fig7_sensitivity.png` / `fig7_sensitivity.pdf` / `fig7_sensitivity_data.csv`: Per sensitivity scenario: left, learned-minus-generic accuracy gap; right, mean regret of the four in-house routers (log axis). Medium noise, 100% training.
- `fig8_availability.png` / `fig8_availability.pdf` / `fig8_availability_data.csv`: Share of 300 random pairs with no route per profile, unknown gradient banned everywhere ('all') vs not on bridges/tunnels ('not_structures'). Profiles 6-8 have no bans (0%).
- `fig9_example_map.png` / `fig9_example_map.pdf` / `fig9_example_map_data.csv`: Example map, profile 3, journey 79, repeat 0: plain shortest, ORS, oracle and learned routes on the network; banned segments thick light grey; steps and known raised kerbs as markers. Journey 79 (profile 3, repeat 0, test set): chosen automatically as the repeat-0 test journey with the most distinct routes among plain shortest, oracle, learned and ORS (4 distinct; learned differs from oracle: True; ORS scored: True; plain shortest uses 4 segments banned for profile 3). Route paths recomputed with the step 12 helpers; their distances match routing_results.csv to 0.01 m.

## Not exported / could not compute

- T1 to 3 decimals: step 6 stores 1 decimal and re-running it is out of scope; values shown as stored.
- T6 time per route for ORS: routes are computed on ORS's servers, so no local timing (n/a).
- T7 oracle and generic at low/high noise: not separate results; they do not use the learner, so their routes and regret are the same at every noise level (shown, flagged as noise-independent).
- T12 'restrictions part has content' for profiles 6-8: the part always holds the fixed sentence 'This profile has no hard restrictions.'; reported as 0% route-change instead.
- F4 oracle: regret is 0 by definition and cannot be placed on a log axis; omitted from the plot (in T6).
- T11 3 m row uses the main outputs (ors_routes.csv, routing_results.csv); there is no ors_tol_3 folder.
- T10 'unknown_not_structures' changes availability rules, and 'unknown_as_steep' changes the gradient reference: regret is not on exactly the same scale as baseline.
- F9: Journey 79 (profile 3, repeat 0, test set): chosen automatically as the repeat-0 test journey with the most distinct routes among plain shortest, oracle, learned and ORS (4 distinct; learned differs from oracle: True; ORS scored: True; plain shortest uses 4 segments banned for profile 3). Route paths recomputed with the step 12 helpers; their distances match routing_results.csv to 0.01 m.
