# An AI-Based Personalised Route Optimisation Framework for Accessible Urban Navigation

COM748 Masters Research Project, Ulster University.

This project asks: to what extent can pairwise preference learning recover simulated, user-specific
accessibility trade-offs, and produce wheelchair-accessible pedestrian routes that beat generic routing
profiles on unseen route-choice scenarios? The preferences are simulated, not taken from real wheelchair users.

Study area: a 1.5 km cell covering Salford Quays, the Trafford Road corridor, Old Trafford and Pomona, Manchester
(bounding box 53.4609-53.4744 N, 2.2974-2.2748 W).

## Status

The full experiment is built and has been run on the real data (steps 1-18 below): data layer, eight simulated
profiles, candidate routes, simulated choices, the preference learner, whole-network routing against five baselines
(including openrouteservice), sensitivity runs, validity checks, the explanation layer, and the export of tables and
figures for the Results chapter.

Headline result (medium choice noise, test journeys, 10 repeats): mean utility regret against the oracle is
0.0002 for the learned router, 0.0018 for equal weights, 0.069 for shortest-with-restrictions, 0.077 for plain
shortest and 0.12 for the openrouteservice wheelchair profile. The conclusions hold in every sensitivity scenario.
Full tables and figures: `outputs/results_export/` (see `README_export.md` there).

Bridge gradients (previously an open issue): gradients from the LiDAR terrain model are wrong on bridges and
similar structures. Ways tagged `bridge` or `tunnel`, any segment steeper than `GRADIENT_CEILING` (20%), and any way
listed in `MANUAL_GRADIENT_UNKNOWN_IDS` are now marked as unknown gradient instead of measured (283 segments,
3.7 km). Profiles with a gradient limit cannot use them (`UNKNOWN_GRADIENT_BAN` in config.py); step 14 tests the
alternatives.

## Data

| Data                                    | Source                                                                                                                  | Licence / attribution                |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------ |
| Street network, steps, crossings, kerbs | OpenStreetMap, Greater Manchester extract from Geofabrik (file header timestamp 2026-10-26T21:24:46Z)                   | ODbL. (c) OpenStreetMap contributors |
| Terrain height                          | Environment Agency / DEFRA LiDAR Composite DTM, 1 m resolution, 5 km x 5 km tiles in British National Grid (EPSG:27700) | Open Government Licence              |

The raw data is not stored in this repository (it is large and can be re-downloaded). Put it here:

    data/raw/osm/greater-manchester-261026.osm.pbf     (or any name; set OSM_PBF in config.py)
    data/raw/dtm/                                      (tiles may sit in subfolders)

## Folder structure

    config.py                 settings: file paths, study area, gradient thresholds, experiment settings
    profiles.py               the eight simulated profiles (bans and weights)
    common.py                 shared helpers: ban sets, network graphs, connected pieces, train/test split
    routing_common.py         shared helpers for routing and scoring routes (steps 12, 13, 17)
    step1 ... step18          the pipeline, run in order (see below)
    describe_split.py         how a set of bans splits the network into pieces
    map_od.py                 maps of those pieces with the start/end pairs
    profile.md                the profiles and why they were chosen
    methodology.md            the methodology chapter (local copy)
    HANDOFF.md                project notes: decisions, results so far, what is still open
    requirements.txt          library versions
    tests/                    automated tests (see "Tests" below)
    data/raw/                 original downloads, never edited
    data/interim/             files passed between steps; safe to delete and regenerate
    outputs/                  results to read (maps, tables, figures)

## Setup (once)

macOS / Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt

Windows (PowerShell):

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

Developed with Python 3.13; library versions are pinned in requirements.txt. If pip cannot install geopandas,
rasterio or pyrosm, use conda-forge instead:

    conda create -n arp python=3.12
    conda activate arp
    conda install -c conda-forge geopandas rasterio pyrosm scipy matplotlib
    pip install osmium

If a script says a library is not found, you are probably not in the environment. Run `which python`; the path
should end in `.venv/bin/python`.

## Run (in order, from this folder, with the environment active)

Each script prints what it did and lists the files it reads and writes at the top of the file.

| Step | Script                     | What it does                                                                                          | Main outputs                                                           |
| ---- | -------------------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| 1    | step1_check_inputs.py      | Checks installed libraries, the OSM file, DTM coordinate system and study-area coverage               | printed report                                                         |
| 2    | step2_load_network.py      | Loads the walkable network for the study area, projected to EPSG:27700                                | data/interim/edges.gpkg, nodes.gpkg; outputs/network_map.png           |
| 3    | step3_audit_osm.py         | Audits steps, incline, surface, wheelchair, smoothness tags; crossings; kerb and tactile-paving tags  | outputs/audit_summary.csv; data/interim/node_tags.csv                  |
| 4    | step4_gradient.py          | Samples the DTM at each node and computes a gradient per segment                                      | data/interim/edges_gradient.gpkg; outputs/gradient_report.csv          |
| 5    | step5_segment_table.py     | Builds the final table of the four route features per segment                                         | outputs/segment_table.csv; data/interim/segments.gpkg                  |
| 6    | step6_feasibility.py       | How much of the network each profile's bans remove, and how often no route exists                     | outputs/feasibility.csv                                                |
| 7    | step7_ban_diagnostic.py    | Why the gradient bans cut the network into pieces                                                     | outputs/ban_diagnostic_*.csv / .geojson                                |
| 8    | step8_od_pairs.py          | Picks 80 start/end pairs that every profile can reach                                                 | outputs/od_pairs.csv                                                   |
| 8b   | step8b_od_components.py    | Adds which connected piece each start and end sits in                                                 | outputs/od_pairs.csv (extra columns), od_component_summary.csv         |
| 9    | step9_candidates.py        | 5-8 meaningfully different candidate routes per journey                                               | outputs/candidates.csv, candidate_counts.csv, candidate_summary.csv    |
| 10   | step10_choices.py          | Simulated users choose between pairs of candidates (a standalone look; step 11 regenerates choices)   | outputs/choices.csv, normalisation.json                                |
| 11   | step11_learner.py          | Learns each profile's weights from the choices (logistic / Bradley-Terry), 10 repeats                 | outputs/learner_results.csv, learner_weights.csv                       |
| 12   | step12_routing.py          | Routes over the whole network with learned weights and the in-house baselines                         | outputs/routing_results.csv                                            |
| 13   | step13_ors.py              | openrouteservice wheelchair baseline (needs `ORS_API_KEY` in the environment or a `.env` file)        | outputs/ors_routes.csv; rows added to routing_results.csv              |
| 14   | step14_sensitivity.py      | Re-runs steps 8-12 with one setting changed at a time                                                 | outputs/sensitivity/<scenario>/, summary.csv                           |
| 15   | step15_checks.py           | Checks sign conventions and the effect of capping features at the reference value                     | printed report                                                         |
| 16   | step16_explain.py          | Plain-language explanation of each learned route, with factual, coverage and readability checks      | outputs/explanations.csv, explanations.md                              |
| 17   | step17_export_results.py   | Exports the tables and figures for the Results chapter (reads only, re-runs nothing)                  | outputs/results_export/                                                |
| 18   | step18_distance_bias.py    | Diagnostic: why the learned distance weight is biased                                                 | outputs/diagnostics/distance_bias.csv                                  |

Re-run step 2 after changing the OSM file or study area, steps 4 and 5 after changing gradient settings, and
everything after a step whose settings you changed. Step 14 can take a while; it skips scenarios already finished
(`--redo` runs them again).

## The four route features (per street segment)

Each feature adds up along a route, so it can later become a street-by-street routing cost.

| Feature  | Column           | Definition                                                                                                                                                                                                 |
| -------- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Distance | `length_m`       | Segment length in metres                                                                                                                                                                                   |
| Gradient | `steep_len_m`    | Metres of segment steeper than 1 in 20 (5%), using the 20 m windowed gradient. Absolute gradient (up and down count the same). Zero on steps, and zero where the gradient is ignored (bridges and tunnels) |
| Steps    | `steps_length_m` | Metres of segment tagged `highway=steps`; `step_count_tag` keeps the OSM step count where present                                                                                                          |
| Kerb     | `kerb_units`     | 1 per crossing not confirmed as lowered or flush (judged from the kerb tags on the crossing's two end nodes), shared equally across the crossing's segments                                                |

Other useful columns: `grade_a` (end-to-end gradient of the segment), `grade_b` (gradient over a 20 m stretch of
the same OSM way, centred on the segment; the main method), `grade_reliable` (False if measured over under 10 m),
`gradient_status` (`measured`, `excluded_bridge_or_tunnel` or `no_elevation`), `on_structure`, `kerb_status`
(`not_crossing`, `ok`, `raised`, `unknown`, `other`) and `kerb_raised_known` (a known barrier for hard constraints).

Reference gradient labels (labels, not universal limits): preferred is 1 in 20 or gentler; steep is steeper than
1 in 20; very steep is steeper than 1 in 12 (about 8.33%). The 1 in 12 figure comes from ramp-design guidance
(DfT Inclusive Mobility) and is not a boundary for every pedestrian route.

Missing information is kept as unknown, never assumed accessible. Settings for the gradient window and the
reliability flag are in `config.py`; the kerb rule is in `step5_segment_table.py`.

## What the audit found so far

- 8,890 segments, 101.6 km of walkable network; 68% of segments are shorter than 10 m.
- Steps: 106 segments in 73 flights (489 m); 35 of the 73 flights have a step count.
- Tag coverage as share of network length: incline 0.4%, surface 79.2%, wheelchair 0.8%, smoothness 1.3%.
- Kerb tags on 392 nodes: 290 lowered, 87 raised, 15 flush. 761 nodes have a tactile-paving tag.
- Of 238 crossings: 109 confirmed fine, 40 with a raised kerb, 89 unknown (about 37%).

Gradient results are in `outputs/gradient_report.csv` (regenerated each run).

## Checking the steepest segments

Open `outputs/gradient_hist.png` and `outputs/gradient_report.csv`. The report counts the segments set to unknown
because they are on a bridge or tunnel, above the gradient ceiling, or on the manual list. To exclude a way that is
still implausibly steep, look it up on openstreetmap.org (Query features) and add its ID to
`MANUAL_GRADIENT_UNKNOWN_IDS` in config.py, then re-run steps 4 and 5 and everything after.

## Tests

    python -m pytest tests

The tests run in about a second and need no real data. They build a tiny hand-made network (drawn at the top of
`tests/conftest.py`) whose correct answers can be worked out on paper, and check:

- the profiles and their bans, including the three `UNKNOWN_GRADIENT_BAN` settings;
- the journey split (no overlap, repeatable) and the unknown-gradient cost option;
- that the router picks the cheapest allowed route, scores it correctly and counts ban violations;
- that the learner recovers known weights from simulated choices, with the right signs.

Run them after changing any shared code (`profiles.py`, `common.py`, `routing_common.py`, step 11).

## Optional: test the pipeline on fake data

`tests/make_test_data.py` creates a small fake OSM file and fake DTM tiles with known answers (listed at the top of
the script), for trying steps 1-5 before the real data is in place. It refuses to run if real data is already in
place, so it cannot overwrite your files, but only use it in an empty copy of the project. Delete the fake files,
data/interim and outputs before adding real data.

## Not built (optional extensions)

A user interface and multimodal (Metrolink) routing are out of scope until the core experiment is written up.

This is a research prototype and planning aid, not a safety-certified navigation system.
