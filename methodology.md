# Methodology (Draft 1)

Nov 13, 2026 · @Debs

## 3.1 Overview of the experimental design

The study is a controlled, simulation-based experiment that tests whether pairwise preference learning can recover known accessibility trade-offs from route choices on locally audited routing data. Because all preferences are simulated, the experiment shows how the method behaves under stated assumptions. It does not show benefit for real wheelchair users.

The design separates two kinds of requirement. Hard constraints are barriers a simulated user cannot accept (for example steps), and they are removed from that user's network before any route is searched \[1\], \[2\]. Preference weights express how much the user dislikes each remaining feature, and these are the quantities the model must learn. Keeping the two apart means a learned weight can never override a ban.

The experiment has eight stages, each described in the sections below.

1. Audit the OpenStreetMap (OSM) data for the study area and derive four route features per street segment (Sections 3.2 to 3.4).
2. Define eight simulated accessibility profiles, each with hard constraints and hidden preference weights (Section 3.5).
3. Select 80 origin–destination (OD) pairs and generate five to eight alternative candidate routes for each (Section 3.6).
4. Generate simulated pairwise choices between candidate routes from each profile's hidden weights, with controlled noise (Section 3.7).
5. Fit one learning method, logistic pairwise preference learning (equivalent here to a Bradley–Terry model \[12\]), on training journeys only (Sections 3.7 and 3.8).
6. Route unseen test journeys with the learned weights, and with four comparison methods, over the whole network (Section 3.9).
7. Score every route with the same measures (Section 3.9).
8. Repeat with different random seeds and test the sensitivity of the conclusions to settings I chose (Sections 3.8 and 3.10).

The code is written in Python. Terminology is fixed throughout: *route cost* is the weighted sum of a route's features, *utility* is minus that cost (higher utility is better), and *preference weights* are the penalty attached to each feature. Nothing is rewarded; every feature is a penalty.

## 3.2 Study area and data sources

The study area is a roughly 1.5 km cell covering Salford Quays, Trafford Road, Old Trafford and Pomona in Manchester (bounding box: west −2.2974, south 53.4609, east −2.2748, north 53.4744). It was chosen because it combines waterside paths, major roads, bridges and crossings, so routes differ in distance, gradient, steps and kerbs.

Three data sources are used.

- **Street network, steps, crossings and kerbs:** OpenStreetMap \[13\], from the Greater Manchester extract published by Geofabrik \[14\], read locally with pyrosm \[15\]. The extract used has a file-header timestamp of 26 October 2026 (21:24 UTC). The extract date matters because OSM is edited continuously. Every count and route reported here belongs to this one frozen snapshot, which keeps the experiment reproducible. OSM data is licensed under the ODbL (© OpenStreetMap contributors).
- **Terrain height:** the Environment Agency / DEFRA LiDAR Composite digital terrain model (DTM) at 1 m resolution \[16\], in British National Grid (EPSG:27700), under the Open Government Licence. Only one of the 24 tiles obtained overlaps the study area.
- **External baseline:** the openrouteservice (ORS) wheelchair profile \[3\], used only as a comparison. It runs on ORS's own, more recent OSM data, so differences between ORS and the other methods mix the routing method with the data version. This is stated as a limitation.

OSM incline tags cannot supply gradient here, because only 0.4% of network length carries any incline tag and none is numeric (Section 3.3). All gradient in the framework therefore comes from the DTM.

## 3.3 Network construction and Manchester data audit

The walkable network was loaded with pyrosm, projected to British National Grid and split into street segments. It contains 8,890 segments and 101.6 km of walkable network; 68% of segments are shorter than 10 m (median 5.9 m). The audit below was run on this network before any routing, so that the system is built on what the data actually contains rather than on assumptions from the literature.

| Attribute | Coverage in the study area |
| --- | --- |
| Steps | 106 segments in 73 flights (489 m); step count tagged on 35 of the 73 flights |
| Surface tag | 79.2% of network length |
| Smoothness tag | 1.3% of network length |
| Wheelchair-access tag | 0.8% of network length |
| Incline tag | 0.4% of network length (none numeric) |
| Kerb tags | 392 nodes: 290 lowered, 87 raised, 15 flush |
| Tactile paving | 761 nodes |
| Crossings (238) | 109 confirmed accessible, 40 known raised, 89 unknown (about 37%) |
| Gradient (from LiDAR) | 96.8% of segments measured; 3.2% unknown (Section 3.4) |

As shares: 48% of step flights (35 of 73) carry a step count, and of the 238 crossings 46% are confirmed accessible, 17% are known raised and 37% are unknown. Two findings shaped the design. First, incline tags are too sparse to cross-check the LiDAR gradient, so the gradient cannot be validated against OSM in this area. Second, more than a third of crossings have no usable kerb information, so the treatment of unknown data (Section 3.4) affects a large share of the network.

**Gradient from LiDAR.** The DTM was sampled at every network node. Two gradient methods were compared on synthetic streets with a known 6% slope and 0.1 m of elevation noise. Method A (end-to-end gradient of one segment) flagged only 71% of the true 6% streets as steeper than 1 in 20 and wrongly flagged 1% of flat ones, because most segments are very short. Method B (gradient over a 20 m window of the same OSM way, centred on the segment) flagged 100% and 0% respectively. Method B is therefore the primary gradient; gradients measured over less than 10 m are labelled unreliable.

**Terrain-model artefacts.** A bare-earth DTM records the ground, not a bridge deck above it, so segments on bridges and tunnels showed implausible gradients (the first run gave a 99th percentile of 28.96%). Two corrections were applied and logged for each segment:

1. Gradient is set to unknown on ways tagged as bridge or tunnel (152 segments, 3,134 m). The tags are recorded evidence rather than a threshold I chose.
2. Gradient above a plausibility ceiling of 20% (1 in 5) is set to unknown (131 segments, 574 m). The 20% value is my judgement, not a published standard. Re-running with 15% and 25% changed the gradient feature total by −5.2% and +4.0% and the share of length steeper than 1 in 20 by −0.1 and +0.2 percentage points, so conclusions are not sensitive to it.

Steps segments also contribute zero to the gradient feature, because steps are already counted as a barrier. In total 283 of 8,890 segments (3.2%) have no usable gradient. The raw gradient and a status for each segment (measured, excluded as bridge or tunnel, excluded as implausible, or no elevation) are kept so every exclusion is traceable.

Section 3.4 sets out how segments with unknown gradient are treated.

## 3.4 Route features, normalisation and unknown data

**Why features must add up.** Routing algorithms such as Dijkstra's \[17\], as implemented in NetworkX \[18\], add a cost for each street segment, so each route feature must be the sum of per-segment values. For this reason the gradient feature is the distance travelled on steep ground rather than the steepest point on a route, because a maximum does not add up. The steepest point is still reported as a route measure (Section 3.9).

Each segment carries four features.

| Feature | Measured as | Notes |
| --- | --- | --- |
| Distance | Segment length in metres |  |
| Gradient | Metres of segment steeper than 1 in 20 (5%), using the 20 m windowed gradient | Zero on steps and where the gradient is unknown |
| Steps | Metres of steps (highway = steps) | Banned for most profiles |
| Kerb | 1 unit per crossing not confirmed as lowered or flush | Unknown counts as a cost, never as accessible |

The gradient labels follow the Department for Transport's *Inclusive Mobility* guidance \[8\]: 1 in 20 is the preferred maximum, and 1 in 12 (about 8.33%) is the absolute maximum for ramps, a limit that applies over short lengths (Sections 4.3 and 5.2). These figures are used as reference limits for simulated users, not as universal accessibility boundaries. The 6 mm tolerance for a dropped kerb in the same guidance (Section 4.11) is a lip height, and it is a different quantity from the 6 cm sloped-kerb setting in the openrouteservice wheelchair profile, so the two are not treated as equivalent.

**Normalisation.** The four features are in different units, so each is divided by a reference value, the largest value of that feature found on any candidate route, and capped at 1. A weight then means the same thing for every feature. To avoid data leakage, reference values are computed from training journeys only in each repeat and applied unchanged to validation and test journeys (Section 3.8). Across repeats the reference values are close to 159 m of steep ground, 2,844 m of distance, 26 m of steps and 13.5 kerb units. Because the scale depends on the candidate set, the value used in each repeat is saved with the results. The cap is applied when the learner is trained and when routes are scored; the routing cost itself is not capped (Section 3.9).

**Missing information.** Unknown accessibility data is never treated as accessible.

- *Kerbs.* A crossing not confirmed as lowered or flush counts as one kerb unit (a cost). Known raised kerbs are banned for the profiles that ban them; unknown kerbs are not banned, so that the 37% of unknown crossings do not disconnect the network.
- *Gradient.* Segments with unknown gradient are tagged `gradient_unknown`. They are banned only for profiles that have a gradient limit (profiles 1, 3 and 5), because such a profile cannot be shown that an unmeasured segment is within its limit. Other profiles may use them, and the metres of unknown gradient on each route are reported as an exposure measure. Because unknown gradient adds zero steep metres, it can make these segments look attractive to unconstrained profiles. This is not the same as declaring them accessible, but it is a possible pull towards missing data, so exposure is reported for every route and listed as a limitation (Section 3.10).
- *Cost of this rule.* Banning every unknown segment for these three profiles also bans every bridge, tunnel and underpass, because the terrain model cannot measure a deck. A sensitivity scenario relaxes this for structures (Section 3.10).

## 3.5 Simulated accessibility profiles

Eight simulated users give the model known answers to recover. Each has hard constraints, which remove segments from that profile's network, and hidden preference weights over the four features, which sum to 1. A higher weight means a larger penalty. The constraints and weights are my design choices; they are not measurements of real wheelchair users and have no empirical basis.

| # | Profile | Hard constraints | Preference weights |
| --- | --- | --- | --- |
| 1 | Self-propelling, effort-sensitive | steps, known raised kerbs, steeper than 1 in 12 | gradient 0.50, distance 0.25, kerb 0.25 |
| 2 | Powered chair, kerb-sensitive | steps, known raised kerbs | kerb 0.55, distance 0.25, gradient 0.20 |
| 3 | Low stamina, distance-sensitive | steps, steeper than 1 in 12 | distance 0.60, gradient 0.30, kerb 0.10 |
| 4 | Everyday manual user, balanced | steps | kerb 0.40, distance 0.35, gradient 0.25 |
| 5 | Strict, avoids slopes | steps, known raised kerbs, steeper than 1 in 20 | distance 0.40, kerb 0.40, gradient 0.20 |
| 6 | Companion-assisted | none | steps 0.40, kerb 0.25, distance 0.20, gradient 0.15 |
| 7 | Barrier-tolerant | none | distance 0.40, gradient 0.25, steps 0.20, kerb 0.15 |
| 8 | Barrier-averse, no walls | none | steps 0.45, kerb 0.35, distance 0.10, gradient 0.10 |

The profiles span different trade-offs so that the learner is tested on more than one pattern. Profiles 1 to 5 use hard constraints, and profile 5 tests a stricter user-specified gradient limit (1 in 20) than profiles 1 and 3 (1 in 12). Profiles 6 to 8 have no constraints. Profile 8 dislikes steps and kerbs strongly without banning them, which shows what soft avoidance does compared with strict avoidance. The literature notes that strict avoidance can make journeys impossible \[6\], \[7\].

Two design rules follow. First, no profile uses equal weights, because equal weights are the generic baseline (Section 3.9) and a profile identical to the baseline could not be beaten by learning. Second, a banned feature does not vary across a profile's routes, so its weight cannot be learned: the steps weight is unrecoverable for profiles 1 to 5, and the gradient weight for profile 5. Profiles 6 to 8 weight steps heavily instead of banning them so that a steps weight can be learned; profiles 6 to 8 are synthetic stress-test profiles, not realistic wheelchair-user profiles. They test whether a steps penalty can be learned, and they are not evidence that steps are negotiable for wheelchair users. Weight recovery is therefore judged only on features that vary for that profile.

## 3.6 Origin–destination pairs and candidate routes

**Journeys.** The experiment uses 80 origin–destination (OD) pairs, drawn at random with a fixed seed (42). A pair is eligible if the two ends are at least 500 m apart in a straight line, both lie on a walkable street type, and no network node is reused. A pair is kept only if every profile can route between its ends under its own constraints, so all eight profiles face the same journeys. Eighty pairs allow a 60/20/20 split by journey (48 training, 16 validation and 16 test journeys, Section 3.8).

**Consequence of the shared set.** The constraints cut the network. When steeper than 1 in 12 is banned, the network splits into a northern piece (57.7% of length) and a southern piece (35.9%), joined only by four steep segments near the Trafford Road bridge approaches. I treat these gradients as real. Under the current settings, which also ban unknown-gradient segments (including bridges and tunnels) for gradient-limited profiles (Section 3.4), only 39.1%, 42.3% and 37.3% of network length stays connected for profiles 1, 3 and 5, and 91.3%, 88.7% and 92.3% of 300 random pairs (at least 500 m apart, seed 42) have no route. Before the unknown-gradient rule the figures were 86.7%, 65.3% and 88.0%. For profiles 2 and 4, 6.3% and 3.0% of random pairs have no route, and profiles 6 to 8 have none. Requiring every profile to route each journey therefore means no selected journey crosses the split, and journeys are shorter than unrestricted ones (in an earlier 40-journey run the median shortest route was 884 m against 1,257 m). This is a stated limitation: cross-bridge journeys are never tested, and availability on the shared journeys is 100% by construction. It therefore cannot show how often a profile finds a route across the wider network. The random-pair figures above are reported as a separate result, and the not\_structures scenario (Section 3.10) tests how much the unknown-gradient rule contributes to the disconnection. Choosing separate pairs for each profile was considered and rejected because the profiles would then no longer share journeys, which weakens comparison between them.

**Mode.** Routes are pedestrian and wheelchair routes on the street network. Bus, tram and Metrolink are outside the experiment; "no route" means no route on foot or by wheelchair under the profile's constraints. Multimodal routing is an optional extension.

**Candidate routes.** The learner needs to see choices between alternatives, so each OD pair gets a small set of candidate routes, generated by a penalty method:

1. Find the shortest route on the profile's network.
2. Raise the cost of the segments it used (by 100% per earlier use) and find the next shortest route.
3. Keep a new route only if it shares at most 60% of its length with every route already kept, and is no more than 1.5 times as long as the shortest route.
4. Repeat until eight routes are kept or 30 iterations are reached. Pairs with fewer than five routes are recorded and not padded.

Profiles with the same constraints share one network and one set of candidates, so there is one candidate set for each distinct set of constraints. For the 80 journeys the mean was 7.1 to 8.0 routes per journey across the six sets of constraints, 88 to 100% of journeys had at least five routes (lowest for the 1 in 20 set) and none had only one. Steep metres differ between routes in 98 to 100% of journeys (not in the 1 in 20 set, where no steep ground remains), kerb units in 96 to 99%, and steps in 55% of journeys where steps are allowed. The candidate procedure determines which trade-offs the learner can observe; it does not sample every possible route. The overlap limit (0.6), detour cap (1.5), penalty and route cap are my choices and are not taken from the literature; Section 3.10 tests the first two.

## 3.7 Simulated pairwise preferences and the learning method

**Generating choices.** Within each journey, every pair of candidate routes is one comparison. For a profile with true weights w, the utility of a route is minus the weighted sum of its normalised features x:

```latex
U(r) = -\, w \cdot x_r
```

The simulated user chooses route i over route j with a logistic (Bradley–Terry) probability, so the better route is chosen most of the time but not always:

```latex
P(i \succ j) = \frac{1}{1 + \exp\!\big(-(U(i) - U(j)) / \tau\big)}
```

The noise level τ controls how consistent the user is; a smaller τ means more consistent choices. Three levels are used: 0.02 (low), 0.05 (medium) and 0.10 (high). These values are my choice. On the candidate routes, agreement with the best route fell from about 79–90% at low noise to 60–70% at high noise, so the three levels cover a useful range. The utility stays a weighted sum of four features so that weight recovery is interpretable. A limitation follows: because the simulated users and the learner share the same model form, recovery is the expected result. It shows the pipeline works when the model is right, not that it works for real users. The results therefore concentrate on how recovery degrades with noise, with less training data and on unseen journeys.

**One learning method.** To keep one method properly implemented and evaluated, the study commits to a single manageable pairwise approach, logistic pairwise preference learning \[10\]. A logistic regression is fitted on the difference between the two routes' features, with no intercept:

```latex
P(i \succ j) = \sigma\big(\beta \cdot (x_i - x_j)\big)
```

With a linear utility this is the Bradley–Terry model \[12\], so the two names describe the same model here. The intercept is omitted because "i over j" and "j over i" must give opposite answers; an intercept would favour whichever route happens to be listed first. RankNet \[9\] and RankSVM were not tried.

The fitted coefficients should satisfy β ≈ −w/τ, so the learned penalty weights are −β, clipped at zero so that a feature the model gets backwards receives no penalty rather than a negative one. Clipping is applied wherever learned weights are reported or used for routing; pairwise accuracy uses the unclipped coefficients. The noise level and the weights scale together and cannot be separated, so only relative weights can be recovered. Learned and true weights are therefore compared after rescaling each to sum to 1, over the features that vary for that profile. The strength of L2 regularisation C is chosen from 0.01, 0.1, 1, 10, 100 and 1000 by log-loss on the validation journeys.

The model is implemented with scikit-learn \[19\]. More complex choice behaviour is left as an optional extension.

## 3.8 Training, validation and testing procedure

**Separation by journey.** The 80 journeys are split into training (60%, 48 journeys), validation (20%, 16) and test (20%, 16) sets. The split is by OD pair, not by pair of routes, so no route from a test journey is ever seen in training. This prevents the data leakage that would arise if routes from the same or nearly identical journeys appeared in both sets. The validation set is used only to choose the regularisation strength C (Section 3.7). The test set is used only for the final scores.

**No leakage through scaling.** The reference values used to normalise features (Section 3.4) are computed from the training journeys only, in each repeat, and then applied to validation and test routes. Test routes that exceed a reference value are capped at 1. The cap applies in training and when utility and regret are scored, but not in the routing cost (Section 3.9). In the test journeys no route from the oracle, learned or generic method exceeded a reference value, and mean regret was the same to three decimal places with and without the cap. Simulated choices are also generated inside each repeat, so the labels depend on the repeat's seed.

**Repeats and seeds.** The whole procedure is repeated 10 times with seeds 0 to 9. Each repeat re-splits the journeys and redraws the noisy choices. A seed is a known starting number that makes random draws reproducible: the same seed always produces the same split and the same choices. Results are reported as means over the 10 repeats, and the spread between repeats shows that a result is not the luck of one split. The random draw for the choices is seeded by the repeat, the profile and the noise level, so changing one setting does not change the others. Repeated splits reuse the same 80 journeys, so repeats are not independent test journeys, which is stated as a limitation.

**Amount of training data.** To test how performance changes when the number of training preferences is reduced, the learner is also trained on nested subsets of 10%, 25%, 50% and 100% of the training comparisons.

**Noise.** Each of these runs is repeated at the three noise levels (0.02, 0.05 and 0.10). The three levels, four training fractions, eight profiles and 10 repeats give the learning curves and the noise-sensitivity results.

| Setting | Value |
| --- | --- |
| Simulated profiles | 8 |
| Journeys (OD pairs) | 80 |
| Split by journey | 60 / 20 / 20 (48 / 16 / 16) |
| Candidate routes per journey | 5 to 8 |
| Noise levels | 0.02, 0.05, 0.10 |
| Training fractions | 10%, 25%, 50%, 100% |
| Repeats and seeds | 10 (seeds 0 to 9) |
| Regularisation grid for C | 0.01, 0.1, 1, 10, 100, 1000 |

## 3.9 Baselines and evaluation measures

**Routing with learned weights.** For each repeat and each test journey, every method finds the cheapest route over the whole profile network with Dijkstra's algorithm. The cost of a segment is the sum over the four features of weight × (feature ÷ reference value), plus a tiny distance term (10⁻⁶ per metre) so that ties go to the shorter route. Where two allowed parallel segments join the same nodes only the shorter would be kept, but no parallel segments occur in the study network.

**Methods compared.**

| Method | Weights | Hard constraints | Role |
| --- | --- | --- | --- |
| Oracle | the profile's true weights | applied | Ceiling: generated the simulated choices, so it is not expected to be beaten |
| Learned | weights learned in Section 3.7 | applied | The method under test |
| Generic | equal weights (0.25 each) | applied | Generic hand-weighted accessibility profile |
| Shortest, with constraints | none (distance only) | applied | Separates the effect of the constraints from the effect of the weights |
| Shortest, no constraints | none (distance only) | ignored | Standard shortest-distance routing |
| openrouteservice | its own | its own | Standard wheelchair profile at default settings |

The generic baseline receives the profile's constraints. This isolates the benefit of learning the weights; if generic ignored the constraints it would be penalised for something other than its weights.

**openrouteservice baseline.** The standard wheelchair profile is run at default settings (sloped kerb 0.06 m, maximum incline 6%). These are fixed discrete values, so ORS cannot reproduce a profile's own 1 in 12 or 1 in 20 limit. ORS runs on its own current OSM data and is not given the LiDAR gradient. Its route is matched onto the study network so that it is scored exactly like the other methods: a segment counts as part of the ORS route if at least 80% of its length lies within 3 m of the ORS line and both of its ends are within 3 m of the line. A route is scored only if the matched length is between 0.85 and 1.15 times the distance ORS reports; failures are counted and reported. Scoring uses this study's four features, constraints and weights, which the oracle, learned and generic routers optimise directly and ORS does not, so the comparison shows how a general wheelchair profile fares against these simulated users and not that ORS is a poor router.

**What "outperform" means.** The learned model is not expected to beat the oracle, because the oracle generates the simulated choices. The question is whether the learned model approaches the oracle and does better than the generic and shortest-distance baselines on unseen test journeys. The measures, all computed on test journeys only, are:

| Measure | Definition |
| --- | --- |
| Pairwise prediction accuracy | Share of test comparisons where the model's preferred route matches the simulated choice (ties count as half); also scored against the noiseless truth |
| Weight-recovery error | Mean absolute error between learned and true weights, each rescaled to sum to 1, over the features that vary |
| Utility regret | True utility of the oracle's route minus the utility of the method's route |
| Top-1 rate | Share of journeys where the method picks the best candidate route |
| Hard-constraint violations | Share of routes using any segment the profile bans, also split by rule (steps, raised kerb, gradient limit, unknown gradient) |
| Route distance | Length of the route in metres |
| Maximum and cumulative gradient | Steepest gradient on the route, and total climb (sum of gradient × length) |
| Barriers encountered | Steps (metres), kerb units and metres of steep ground |
| Unknown-gradient exposure | Metres of the route with unknown gradient |
| Availability | Share of journeys for which the method finds a route |
| Computation time | Milliseconds per route |

A violation is counted if a route uses at least one banned segment, however short. The four methods that apply the constraints remove banned segments before searching, so they cannot violate them by construction, and a check confirms zero violations. Violations are informative only for the two methods that ignore constraints (plain shortest path and ORS).

## 3.10 Sensitivity checks, explanation layer, reproducibility and limitations

**Sensitivity checks.** Several settings are my choices rather than facts from the literature: how much longer than the shortest route a candidate may be (detour cap), how much two candidates may overlap, and the rule for unknown gradient. Each is changed one at a time and the experiment is repeated, to test whether the conclusions depend on it. The conclusions tested are that the learned model reaches the oracle, that it beats the generic and shortest-distance baselines, that plain shortest paths break the constraints, and that weights are recovered about equally well.

| Scenario | Change from baseline |
| --- | --- |
| Baseline | detour cap 1.5, overlap limit 0.6, unknown gradient banned for gradient-limit profiles ("all") |
| Detour 1.3 | tighter cap |
| Detour 2.0 | looser cap |
| Overlap 0.5 | more distinct alternatives required |
| Overlap 0.7 | more similar alternatives allowed |
| Unknown, not structures | bridges and tunnels stay usable; other unknown segments banned |

A difference between scenarios matters only if it is large compared with the spread between the 10 repeats. The ORS baseline is not re-run, because it does not depend on these settings. Connectivity under the not\_structures setting was compared with the current figures using the feasibility step on the same 300 random pairs. With bridges and tunnels left usable, the share of pairs with no route fell from 91.3% to 86.7% for profile 1, from 88.7% to 65.3% for profile 3 and from 92.3% to 89.3% for profile 5, and the connected length rose from 42.3% to 58.8% for profile 3 (profile 1: 39.1% to 40.1%; profile 5: 37.3% to 38.2%). The structures rule therefore explains most of the extra disconnection for profile 3 and little for profiles 1 and 5, where the split in the network is the main cause. The noise and training-fraction experiments in Section 3.8 are the other two sensitivity tests.

**Explanation layer.** For each profile and test journey I generate one explanation from three routes found for the same journey: the plain shortest route, which ignores the profile's hard constraints; the shortest route that obeys them; and the route chosen with the learned weights. The first part states what the hard constraints change (plain shortest to shortest allowed). The second part states what the learned preferences change (shortest allowed to learned). Each part is written as short sentences. A profile with no hard constraints gets the fixed sentence "This profile has no hard restrictions." in place of the first part. This keeps the two causes apart, so a route is never described as avoiding steps because of a learned preference when steps were banned. A difference is stated only if it is material: at least 25 m of distance, 1 m of steps, 1 kerb unit, 5 m of steep ground, 1 percentage point of maximum gradient or 10 m of unknown gradient. These thresholds are my own choices. The wording is fixed. An example from the real output (profile 1) is: "The plain shortest route is 1,025 m. The hard restrictions make the route 50 m longer. The new route has 7 m less steep ground. The shortest allowed route is 1,075 m. The learned preferences make the route 268 m longer. The new route has 3 fewer kerb crossings not confirmed as lowered and has 32 m less steep ground." The explanation describes differences in measured route characteristics; it does not report which learned weight caused them.

**Checks on the explanations.** I generated 1,280 explanations (8 profiles, 16 test journeys, 10 repeats; learned routes at medium noise) and checked three things. Factual consistency: a separate routine reads every number back out of the finished text and compares its size and direction with the stored route measures; all 8,861 numbers matched. Coverage: all 5,493 material differences were mentioned. This is expected by construction, because the same thresholds decide what is material and what is written, so it shows that nothing is dropped, not that the most useful things are said. Readability: I used the Flesch Reading Ease score as given by DuBay \[20, p. 21\], which is 206.835 minus 1.015 times the mean sentence length in words minus 84.6 times the mean syllables per word; higher scores mean easier text. A first version of the templates used two long sentences and scored a mean of 45 with 31 words per sentence, which falls in the band labelled "difficult" (30 to 50) on Flesch's scale. I therefore rewrote the templates as short sentences. The final wording scores 78 (range 66 to 91) with a mean of 8 words per sentence, in the "fairly easy" band (70 to 80) and above "standard" (60 to 70) \[20, Table 3\]. The formula was designed for 100-word samples \[20, p. 20\] and the explanations are shorter than that, so individual scores are rough. The scores are also approximate because I count syllables with a simple rule. The first part reports a change for 93.1%, 65.0%, 86.9%, 11.2% and 94.4% of explanations for profiles 1 to 5, and for none for profiles 6 to 8, which have no hard constraints. The second part reports a change for between 59.4% (profile 5) and 96.2% of explanations. None of these checks measures whether users understand the explanations.

**Reproducibility.** The OSM extract is frozen at its 26 October 2026 timestamp. Every random step is controlled by a documented seed, library versions are pinned, and settings sit in a single configuration file. A rerun of the routing step gave identical numbers (for example oracle mean route length 1,119.490 m), apart from computation time, which depends on the machine. Each choice that was made along the way is recorded in a decision log.

**Limitations.**

- All preferences are simulated and weights are invented, so findings concern model behaviour under stated assumptions, not benefit to real users.
- The simulated users and the learner share the same linear model form, so close recovery is the expected result.
- The shared journey set contains no journeys that cross the bridge split in the network (Section 3.6).
- Terrain-model artefacts are handled by a tag rule and a 20% ceiling; genuine steep sections above the ceiling are also set to unknown. Gradients between 1 in 12 and 20% have not been inspected individually. Unknown gradient adds zero steep metres for unconstrained profiles, which may favour missing data; exposure is reported but not penalised.
- Kerb status is judged only from kerb tags on a crossing's end nodes; 37% of crossings are unknown.
- OSM reflects what has been mapped, not necessarily what exists, and the LiDAR gradient has its own errors; incline tags are too sparse to validate it.
- ORS uses newer OSM data, different thresholds and no LiDAR, and its routes are matched onto this network with a tolerance, so ORS scores are slightly less certain than the others.
- The study covers one 1.5 km area, within a single LiDAR tile; results do not transfer to other cities without a new audit.
- Repeated splits reuse the same 80 journeys.

## References added in this chapter

Numbers continue from the literature review (\[1\] to \[11\]) in order of first citation in this chapter. Entries marked \[verify\] are from memory and must be checked before submission; add accessed dates where shown.

12. R. A. Bradley and M. E. Terry, "Rank analysis of incomplete block designs: I. The method of paired comparisons," Biometrika, vol. 39, no. 3/4, pp. 324–345, 1952. \[verify\]
13. OpenStreetMap contributors, "OpenStreetMap." \[Online\]. Available: https://www.openstreetmap.org. \[Accessed: add date\]
14. Geofabrik GmbH, "OpenStreetMap data extracts: Greater Manchester (greater-manchester.osm.pbf), file timestamp 26 Oct. 2026." \[Online\]. Available: https://download.geofabrik.de. \[Accessed: add date\] \[check the exact page URL\]
15. pyrosm documentation. \[Online\]. Available: https://pyrosm.readthedocs.io. \[Accessed: add date\]
16. Environment Agency, "LiDAR Composite DTM, 1 m resolution," Open Government Licence. \[Online\]. Available: \[add URL\]. \[Accessed: add date\]
17. E. W. Dijkstra, "A note on two problems in connexion with graphs," Numerische Mathematik, vol. 1, pp. 269–271, 1959. \[verify\]
18. A. A. Hagberg, D. A. Schult, and P. J. Swart, "Exploring network structure, dynamics, and function using NetworkX," in Proc. 7th Python in Science Conference (SciPy), 2008, pp. 11–15. \[verify\]
19. F. Pedregosa et al., "Scikit-learn: Machine learning in Python," Journal of Machine Learning Research, vol. 12, pp. 2825–2830, 2011. \[verify\]
20. W. H. DuBay, "The principles of readability," Impact Information, Costa Mesa, CA, USA, Aug. 25, 2004. \[Online\]. Available: https://files.eric.ed.gov/fulltext/ED490073.pdf (ERIC document ED490073). \[Accessed: Nov. 15, 2026\]

Also to do in the literature review list: \[3\] should cite the exact ORS pages used (directions API and wheelchair profile options), with accessed dates.
