# Handoff: AI-based personalised route optimisation for accessible urban navigation

## 1. What we are building and the goal

MSc dissertation project (COM748, Ulster University Birmingham) by Debs. Supervisor: Dr Amira Ahmed.
Title: "An AI-Based Personalised Route Optimisation Framework for Accessible Urban Navigation".

Research question: to what extent can pairwise preference learning recover simulated user-specific
accessibility trade-offs and generate accessible pedestrian routes that outperform generic routing profiles on
unseen route-choice scenarios?

The study is a controlled, simulation-based experiment. All preferences are simulated, so it shows how the method
behaves under stated assumptions and does NOT show benefit for real wheelchair users.

Current goal: finish the methodology chapter (draft exists; explanation layer run on real data 15 Nov 2026), then
move to results and discussion. Do not build a UI or multimodal (Metrolink) routing until the core experiment is done
(supervisor's instruction; they are optional extensions).

Study area: 1.5 km cell around Salford Quays, Trafford Road, Old Trafford and Pomona, Manchester.
Bounding box: WEST -2.2974, SOUTH 53.4609, EAST -2.2748, NORTH 53.4744.

## 2. Stack, constraints and decisions agreed

Stack: Python, pyrosm (local Geofabrik Greater Manchester PBF), geopandas, shapely, pyproj, rasterio (1 m LiDAR
DTM, EPSG:27700), networkx 3.7 (Dijkstra), scikit-learn 1.9.1, pandas, numpy. openrouteservice (ORS) is used ONLY as
a baseline. Versions are pinned in requirements.txt. ORS key is read from ORS_API_KEY or a gitignored .env.

Debs' copy lives at ~/Downloads/accessible_routing with a .venv. Commands run from that folder.

Data:

- OSM extract file timestamp 26 Oct 2026 (the proposal says 1 Aug 2026; Debs says the proposal is already submitted,
  so state the real date in the dissertation). The config.py comment was fixed on 15 Nov 2026 to "file dated 26 Oct 2026".
- All gradient comes from the LiDAR DTM. OSM incline tags cover 0.4% of length and none are numeric.

Network audit facts: 8,890 segments, 101.6 km, 68% of segments under 10 m (median 5.9 m); no parallel segments and no
self-loops; 106 step segments in 73 flights; 238 crossings (109 confirmed accessible, 40 known raised, 89 unknown).

Features per segment (all additive, so Dijkstra can use them):

- length_m
- steep_len_m: metres steeper than 1 in 20, using gradient method B (20 m windowed, absolute fraction)
- steps_length_m
- kerb_units: 1 per crossing not confirmed lowered or flush (unknown = a cost, never accessible)
  Gradient fields: grade_b, gradient_status (measured, excluded_bridge_or_tunnel, excluded_manual, excluded_implausible
  (>20% ceiling), no_elevation), gradient_unknown (bool). 283 segments (3.2%, 3.7 km) have no usable gradient.

Hard constraints (remove segments from the profile's network BEFORE searching) are kept separate from preference
weights. Rules: steps; known raised kerb; grade_12 (steeper than 1 in 12); grade_20 (steeper than 1 in 20); unknown
gradient is banned only for profiles with a gradient limit, controlled by UNKNOWN_GRADIENT_BAN in config.py
("all" = Debs' current setting, "not_structures", "none").

Profiles (profiles.py): weights are penalties, invented, sum to 1.
1 Self-propelling: bans steps, raised kerb, grade_12; gradient .50, distance .25, kerb .25
2 Powered chair: bans steps, raised kerb; kerb .55, distance .25, gradient .20
3 Low stamina: bans steps, grade_12; distance .60, gradient .30, kerb .10
4 Everyday manual: bans steps; kerb .40, distance .35, gradient .25
5 Strict: bans steps, raised kerb, grade_20; distance .40, kerb .40, gradient .20
6 Companion-assisted: no bans; steps .40, kerb .25, distance .20, gradient .15
7 Barrier-tolerant: no bans; distance .40, gradient .25, steps .20, kerb .15
8 Barrier-averse: no bans; steps .45, kerb .35, distance .10, gradient .10
Profiles 6-8 are synthetic stress-test profiles (so a steps weight can be learned), not realistic wheelchair users.
A banned feature does not vary, so its weight cannot be learned; weight recovery is scored only over features that vary.

Experiment design:

- 80 OD pairs (seed 42; >= 500 m apart; kept only if EVERY profile can route them: "decision A"). So availability on
  the shared test journeys is 100% by construction. No selected journey crosses the north/south network split.
- Candidates: penalty method, overlap <= 0.6, detour cap 1.5, 5-8 routes, 30 iterations max, one candidate set per
  distinct ban set. Results: mean 7.1-8.0 routes per journey, 88-100% with >= 5.
- Simulated choice: utility = -(w . x) with x = features / reference value, capped at 1; Bradley-Terry/logistic
  probability with noise tau = 0.02 / 0.05 / 0.10.
- Learner: logistic regression on feature differences, no intercept (equivalent to Bradley-Terry here). Coefficient
  beta ~ -w/tau, so learned penalties = -beta clipped at 0, compared after rescaling to sum 1 over varying features.
  C chosen from 0.01..1000 on validation log-loss.
- Split by journey 60/20/20 (48/16/16), 10 repeats (seeds 0-9), training fractions 0.1/0.25/0.5/1.0.
  Reference values come from training journeys only, per repeat.
- Router: cost = sum of weight x feature/ref + 1e-6 x length; routing cost is NOT capped (the cap applies only in
  learner training and scoring).
- Methods: oracle, learned, generic (equal 0.25 weights WITH the profile's bans: my choice), shortest_bans,
  shortest_nobans, ors (default wheelchair profile: sloped kerb 0.06 m, incline 6%; matched onto segments with
  ORS_MATCH_TOL_M 3.0, share >= 0.8, both ends within tol, coverage 0.85-1.15).
- Metrics: pairwise accuracy (vs noisy choice and vs noiseless truth), weight-recovery MAE, utility regret (oracle
  utility minus method utility, same repeat/profile/journey), top-1 rate, hard-constraint violations (also per rule),
  distance, max gradient, climb, steep m, steps m, kerb units, unknown-gradient m, availability, ms per route.

DfT Inclusive Mobility (Dec 2021) figures verified against the attached text: s4.3 (p.29) and s5.2 (p.47-48):
1 in 20 preferred, 1 in 12 absolute maximum, short lengths only; s4.11 dropped kerb tolerance 6 mm (a lip height,
NOT equivalent to the ORS 6 cm sloped-kerb setting).

## 3. Status

DONE and run on real data:

- Data layer (steps 1-5), feasibility (step 6), ban diagnostic (7), OD pairs (8, 8b), candidates (9), learner (11),
  router and baselines (12), ORS (13), sensitivity (14: baseline, detour 1.3/2.0, overlap 0.5/0.7, unknown_not_structures),
  checks (15).
  Key results (medium noise, all repeats, test journeys): learned is about equal to the oracle (regret 0.0002); generic
  0.0018; shortest with bans 0.0689; plain shortest 0.0770; ORS 0.12. Constraint-respecting methods: 0 violations by
  construction. Plain shortest breaks the bans on 94.4/77.5/86.9/11.2/94.4% of routes (profiles 1-5); ORS on
  82.7/67.3/80.8/0/98.1%. Conclusions unchanged across the sensitivity scenarios.
  Random-pair feasibility (step 6, 300 pairs, "all"): no route for profiles 1/3/5 = 91.3/88.7/92.3% (connected length
  39.1/42.3/37.3%); under not_structures 86.7/65.3/89.3% (connected 40.1/58.8/38.2%). This must be reported as its own
  prominent result.
  Check results: sign conventions consistent; no oracle/learned/generic test route exceeds a reference value and regret
  is the same with and without the cap.
- Methodology draft (Claude Doc "Methodology (Draft 1)", sections 3.1-3.10) written and updated with these results:
  https://claude.ai/artifact/C8sGaRsSEB1foBgz322zL5

Step 16 (explanation layer) RUN on real data 15 Nov 2026; details in decision-logs/03 section 19:

- 1,280 explanations; factual check reads numbers back out of the text (8,861 checked, 0 wrong); coverage
  5,493/5,493 (by construction). Templates rewritten as short sentences at Debs' request (log 03 section 20):
  Flesch ease 78, 8 words per sentence (was 45 and 31); profiles 6-8 get "This profile has no hard restrictions."
- Methodology 3.10 now has two explanation paragraphs ("Explanation layer." and "Checks on the explanations.");
  the old two-route paragraph was deleted at Debs' request (15 Nov 2026).
- Optional checks done: varying-feature sets stable (profile 5: distance, kerb only); learned vs generic paired
  (gap 0.0016, from profiles 3, 8, 7, 2; none for 1, 5, 6); ORS matching 2 m agrees with 3 m, 5 m over-matches
  (26 of 80 journeys scored). Outputs in outputs/sensitivity/ors_tol_2 and ors_tol_5.
- config.py OSM date comment fixed. step9_candidate_routes.py does not exist (nothing to remove).

TO DO:

1. (done 15 Nov) Flesch verified via DuBay 2004 (log 03 section 21): bands "standard" 60-70, "fairly easy" 70-80
   (not "plain English"). Debs decided to cite DuBay 2004 only, as [20]; Flesch 1948 and 1949 removed from the list.
   Open point: DuBay's Table 3 prints "30 to 40" for "difficult" (text says 30 to 50); Debs may drop the range.
2. (done in methodology.md, 15 Nov) first person throughout; [10] for the logistic/Bradley-Terry choice model and [9]
   only for RankNet; markers [12]-[19] in place. Still to do: cite exact ORS pages for [3]; bring the online
   Methodology doc in line with methodology.md (the online doc still has the older Flesch wording).
3. Reference fixes: [5] add issue 8; [8] add publisher, URL, accessed date; [10] add OpenReview URL
   (openreview.net/forum?id=hpKJkVoThY); [11] verify ITSC edition/year (2022 Macau vs 2023 Bilbao) and DOI;
   [3] keep accessed date Sep. 30, 2026. Literature review keeps [1]-[11]. New entries marked "from memory" must be verified.
4. Decide whether to build an unknown-gradient COST variant for unconstrained profiles (not built; exposure is
   reported but not penalised; listed as a limitation).
5. (done, see above)
6. Debs' own tasks: literature-review wording fixes (6 mm vs 6 cm; drop "clarity" for explanation assessment).
7. Confirm unconfirmed choices with Debs: generic baseline with bans, noise levels, detour 1.5, overlap 0.6,
   60/20/20 split (small test set: 16 journeys per repeat), 10 repeats, ORS matching 3 m.
8. Later chapters: results and discussion (evaluation, learning curves, noise, sensitivity, ORS comparison).

## 4. Files, schemas and code patterns

Project folder accessible_routing/:

- config.py: paths, bbox, STEEP 1/20, VERY_STEEP 1/12, settings. Debs' values: UNKNOWN_GRADIENT_BAN="all",
  N_OD_PAIRS=80, MANUAL_GRADIENT_UNKNOWN_IDS=[], GRADIENT_CEILING=0.20. Optional getattr settings: N_REPEATS 10,
  SPLIT_FRACTIONS (0.6,0.2,0.2), TRAIN_FRACTIONS, C_GRID, CHOICE_NOISE_LEVELS, MAX_ROUTE_DETOUR 1.5,
  MAX_ROUTE_OVERLAP 0.6, ORS_MATCH_TOL_M 3.0, ORS_MATCH_MIN_SHARE 0.8, ORS_COVERAGE_OK (0.85,1.15), SUMMARY_NOISE "medium".
  The CONFIG_OVERRIDES block MUST stay at the VERY BOTTOM of config.py (below Debs' settings):
  import json as \_json
  import os as \_os
  \_over = \_json.loads(\_os.environ.get("CONFIG_OVERRIDES", "{}"))
  globals().update(\_over)
  if "OUTPUTS" in \_over:
  OUTPUTS = ROOT / \_over["OUTPUTS"]
  Use it to run a step under another setting without editing config.py, e.g.
  CONFIG_OVERRIDES='{"UNKNOWN_GRADIENT_BAN":"not_structures","OUTPUTS":"outputs/sensitivity/unknown_not_structures"}' python step6_feasibility.py
- step1..step5 (data pipeline), step6_feasibility.py, step7_ban_diagnostic.py, describe_split.py, map_od.py,
  step8_od_pairs.py, step8b_od_components.py, step9_candidates.py (current; step9_candidate_routes.py does not exist,
  checked 15 Nov), step10_choices.py (kept only as a check), step10_synthetic_choices.py.
- common.py: ban_key, load_segments, build_graphs, component_ids, split_journeys(all_ods, seed, split).
- profiles.py: PROFILES dict, ban_reasons(seg, bans), banned_mask.
- routing_common.py: Segs, build_routing_graphs, set_cost, path_rows, score_route, load_learner_inputs, add_regret,
  print_summary, RULES.
- step11_learner.py -> outputs/learner_results.csv, learner_weights.csv
- step12*routing.py -> outputs/routing_results.csv (+ .pkl). Columns include seed, profile, od_id, method, noise,
  found, scored, distance_m, steep_m, steps_m, kerb_units, max_grade_pct, climb_m, unknown_grad_m, utility, regret,
  violated, per-rule n_viol*\*, seconds.
- step16_explain.py -> outputs/explanations.csv (analysis) and outputs/explanations.md (for reading).
- methodology.md: local Markdown copy of the methodology chapter; this is the most up-to-date version (15 Nov).
- step13_ors.py (cache validation, 401/403/429 stop the run, only 400/404 cached), step14_sensitivity.py
  (outputs/sensitivity/<scenario>/ and summary.csv; --redo), step15_checks.py, step16_explain.py.
- Logs: decision_log.md (data layer; still has [VERIFY] tags that the DfT check can now resolve),
  decision-logs/02_profile_and_route_layer.md (CLOSED, no more updates),
  decision-logs/03_evaluation_checks.md (current; add every new decision and Q&A answer here; sections 1-21).
  Decision logs are ROUGH NOTES with back-and-forth, trade-offs and reasons, because Debs writes her report from
  them. The decision-logs folder is gitignored. Cite a source for every fact.

Patterns:

- Code comments that direct Debs to edit something start with `# Note->` (not `//removethis`).
- The explanation layer compares THREE routes: shortest_nobans, shortest_bans, learned. Part 1 (short sentences) states what the
  hard restrictions change; part 2 states what the learned preferences change. Fixed wording templates.
  Profiles with no bans (6-8) get "This profile has no hard restrictions." as part 1.
  Checks: factual consistency (numbers read back out of the finished text), coverage, readability (Flesch, cited via
  DuBay 2004). No user-understanding claim.
- CSV reads: an empty `noise` comes back as NaN, so use `.fillna("")`.

## 5. Working preferences (Debs)

- She is a beginner: plain-English explanations, step-by-step commands, copyable plain text.
- Scope output precisely to what was asked; plain text over heavy formatting; short messages between detailed outputs.
- She makes all editorial and framing decisions herself. Verify claims before stating them and give sources.
- Items 14 (evaluation) and 15 (explanations) were first treated as results material, but she corrected this: the
  explanation layer IS part of the methodology; evaluation of results is not.
- Known limitations to keep stating: simulated preferences and shared model form (recovery is expected), shared test
  set excludes cross-split journeys and has 100% availability by construction, candidate procedure limits which
  trade-offs the learner sees, small test set (16 journeys per repeat) with repeats reusing the same 80 journeys,
  ORS uses newer OSM data and different thresholds and no LiDAR, unknown gradient costs nothing for unconstrained
  profiles, 37% of crossings have unknown kerbs.

# Handoff addendum: choices Claude made, their caveats, and updates since the handoff

Source of truth for the reasoning: decision-logs/03_evaluation_checks.md, section 18. Status: none of the choices
below has been explicitly confirmed by Debs unless marked. Debs wants them stated as caveats in the report.

## A. Choices to confirm with Debs (what each does, and what changes if it changes)

1. Generic baseline = equal weights (0.25) WITH the profile's hard restrictions.
   Why: without the restrictions it would be penalised for something other than its weights, and the
   learned-vs-generic gap would be inflated by bans. Cost: a smaller gap (about 0.015 to 0.018 accuracy).
2. Noise levels tau = 0.02 / 0.05 / 0.10.
   Effect: sets how hard recovery is. Lower noise gives higher scores and easier weight recovery; at high noise even
   the oracle falls to about 63% accuracy. Other values move absolute numbers, not the ranking of methods.
3. Detour cap 1.5 and overlap limit 0.6.
   Effect: decide how different the candidate alternatives are. Step 14 tests 1.3 / 2.0 and 0.5 / 0.7:
   conclusions held. Not from the literature.
4. Split 60/20/20 by journey (48 / 16 / 16 of 80 journeys). KEEP, but acknowledge the small test set.
   16 test journeys per repeat make one repeat noisy. Averaging 10 repeats steadies the mean but does not add
   independent journeys, because every repeat reuses the same 80. More training data helps the learner but shrinks the
   test set further. The real fix is more journeys (a larger N_OD_PAIRS).
5. 10 repeats (seeds 0 to 9): shows results are not the luck of one split; repeats are not independent test journeys.
6. ORS matching (ORS_MATCH_TOL_M 3.0, share >= 0.8, both segment ends within tol, coverage 0.85 to 1.15).
   - ORS returns a line, which is mapped back onto our segments so it can be scored with our four features. A segment
     counts as part of the route only if >= 80% of its length is within 3 m of the line AND both its ends are within 3 m.
   - Why the two-ends rule: 68% of segments are under 10 m (median 5.9 m), so at 5 m a side street branching off the
     route is almost entirely inside the band and was counted. That added segments ORS never used and inflated the
     violation rate from 15.5% to 27.7%. This was on SYNTHETIC test data, not Debs' real run.
   - Why 3 m: ORS and the network both come from OSM geometry, so the true route sits nearly on the line; 3 m covers
     small version differences but excludes side streets.
   - Trade-off: too tight (say 1 m) loses real parts of the route; too loose (5 m) picks up extras. Safeguard: matched
     length / ORS-reported distance must be 0.85 to 1.15 or the route is not scored. Real run: 1,248 of 1,280 ORS
     routes scored (about 97.5%).
   - Done on real data 15 Nov (log 03 section 19.4): 2 m agrees with 3 m (79 vs 78 journeys scored, regret 0.113 vs
     0.120, violation rates within 0.2 points); 5 m over-matches, only 26 of 80 journeys pass the coverage check.
     Supports keeping 3 m. Outputs in outputs/sensitivity/ors_tol_2 and ors_tol_5.
7. Unknown-gradient COST variant for unconstrained profiles: not built, Debs to decide. Without it, unknown gradient
   costs nothing for profiles 2, 4, 6, 7 and 8 (a possible pull towards missing data; exposure is reported but not
   penalised). If built: fewer routes through bridges and tunnels for those profiles, a small change in the weights to
   learn, and one more step 14 scenario.

## B. Decisions Debs HAS made

- Voice in the methodology: first person ("I"). Pass done in methodology.md (15 Nov).
- Explanation templates: rewritten as short sentences for readability; profiles 6-8 get "This profile has no hard
  restrictions."; the old two-route explanation paragraph in 3.10 deleted (all 15 Nov).
- Readability citation: cite DuBay 2004 [20], not Flesch 1948 (15 Nov).
- step16 also writes a readable outputs/explanations.md alongside the CSV (15 Nov).
- Explanation layer is part of the methodology, not the results chapter. Fixed wording templates (confirmed in a doc comment).
- Literature review keeps [1] to [11]; the proposal OSM date is not editable (already submitted), so state the real
  extract date (26 Oct 2026) in the dissertation.

## C. How regret is defined (for the results chapter)

regret = (oracle route's utility) minus (this method's route's utility), same repeat, profile and journey, both scored
with the profile's TRUE weights. Utility = minus the weighted sum of the four features, each scaled 0 to 1 by the
reference values (0 = no penalties, -1 = every feature at the reference maximum). 0 = as good as the oracle; larger =
worse. Example: a route 500 m longer than the oracle's, for distance weight 0.6 and distance reference about 2,844 m,
costs about 0.6 x 500 / 2844 = 0.1.
Medium-noise mean regret: learned 0.0002, generic 0.0018, shortest with restrictions 0.0689, plain shortest 0.0770,
ORS 0.12.
Regret is not pairwise accuracy: accuracy asks whether the model predicts the simulated choice between two routes;
regret asks how good the route it finally selects is.
Caveat: baselines that ignore the restrictions can score NEGATIVE regret on a journey because they may use a segment
the oracle cannot use. That route is not allowed for the profile, so a negative value is not a good result. This is
why violations are reported separately.

## D. Corrections and updates to the main handoff

- step16_explain.py HAS been run on real data (1,280 explanations, all 8,861 stated numbers matched, Flesch reading
  ease 78 after rewriting the templates as short sentences). The script in the project folder is the current
  short-sentence version and matches methodology.md.
- References in methodology.md: [12] to [20] in order of first citation (Bradley-Terry 1952, OSM, Geofabrik, pyrosm,
  EA LiDAR, Dijkstra, NetworkX, scikit-learn, DuBay 2004); [10] (not [9]) cites the logistic / Bradley-Terry choice
  model, and [9] only names RankNet. Entries marked [verify] are from memory. Accessed dates and some URLs are still
  blank. [3] still needs the exact ORS pages.
- config.py comment fixed (15 Nov): "file dated 26 Oct 2026".
- Done 15 Nov (log 03 section 19): ORS 2 m / 5 m sensitivity; paired learned-vs-generic check (gap 0.0016, learned
  better in 10 of 10 repeats; advantage from profiles 3, 8, 7, 2, none for 1, 5, 6); varying-feature stability (one
  set per profile in every repeat; profile 5 varies in distance and kerb only).
- Still open: the unknown-gradient cost variant decision (A7).
