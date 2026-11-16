"""Step 16: the explanation layer (fixed wording templates) and its three checks.

Run:  python step16_explain.py
Reads:   outputs/routing_results.csv   (step 12; ORS rows from step 13 are ignored)
Writes:  outputs/explanations.csv      (one explanation per profile x test journey x repeat, with its checks)
         outputs/explanations.md       (the same explanations laid out for reading: by profile, then by journey)

What an explanation does
  For one test journey it compares THREE routes found by step 12, all for the same profile:
    reference  = shortest_nobans  the plain shortest route, ignoring the profile's restrictions
    allowed    = shortest_bans    the shortest route that obeys the profile's hard restrictions
    learned    = learned          the route chosen with the learned preference weights
  and writes two parts, each made of short sentences:
    part 1. What the profile's HARD RESTRICTIONS change  (reference -> allowed)
    part 2. What the LEARNED PREFERENCES change          (allowed  -> learned)
  This keeps the two causes apart, so a route is never said to avoid steps "because of a learned preference"
  when the steps were simply banned. A profile with no hard restrictions gets "This profile has no hard restrictions."

The explanation uses only measured route characteristics (distance, steps, kerb units, steep ground, maximum gradient,
metres of unknown gradient). It does not claim to say WHY the model scored a route higher beyond these differences.

Checks (no human participants, so user understanding is NOT measured):
  factual consistency  every number is read back out of the finished text and compared with the stored route measures
                       (size and direction of each difference, and each route length that is stated)
  coverage             share of material differences (thresholds below) that the text mentions
  readability          Flesch reading ease and words per sentence (higher ease = easier)
"""
import re

import pandas as pd

import config
from profiles import PROFILES

NOISE_SHOWN = getattr(config, "SUMMARY_NOISE", "medium")     # Note-> which noise level's learned routes are explained

# Note-> a difference is "material" (worth saying) only if it is at least this big. Edit to taste.
MATERIAL = {"distance_m": 25.0,      # metres
            "steps_m": 1.0,          # metres of steps
            "kerb_units": 1.0,       # kerb units
            "steep_m": 5.0,          # metres steeper than 1 in 20
            "max_grade_pct": 1.0,    # percentage points
            "unknown_grad_m": 10.0}  # metres of unknown gradient

KEYWORD = {"distance_m": ("longer", "shorter"), "steps_m": ("steps",), "kerb_units": ("kerb",),
           "steep_m": ("steep",), "max_grade_pct": ("maximum gradient",), "unknown_grad_m": ("unmeasured",)}

# Note-> the wording. Each entry is (text if route b has LESS of the feature, text if it has MORE).
PHRASES = [("steps_m", "avoids {x} m of steps", "adds {x} m of steps"),
           ("kerb_units", "has {x} fewer kerb crossing{s} not confirmed as lowered", "has {x} more kerb crossing{s} not confirmed as lowered"),
           ("steep_m", "has {x} m less steep ground", "has {x} m more steep ground"),
           ("unknown_grad_m", "has {x} m less unmeasured gradient", "has {x} m more unmeasured gradient")]
NO_BANS_TEXT = "This profile has no hard restrictions."
NO_CHANGE = " do not change it."


def fmt(x, nd=0):
    return f"{x:.{nd}f}" if nd else f"{int(round(x)):,}"


def join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def part(start_name, cause, a, b):
    """Short sentences describing route b relative to route a.

    start_name = what route a is called, cause = what turned a into b ("The hard restrictions" / "The learned preferences").
    """
    out = [f"{start_name} is {fmt(a['distance_m'])} m."]
    d = b["distance_m"] - a["distance_m"]
    phrases = []
    for f, less, more in PHRASES:
        diff = b[f] - a[f]
        if abs(diff) >= MATERIAL[f]:
            phrases.append((less if diff < 0 else more).format(x=fmt(abs(diff)), s="" if round(abs(diff)) == 1 else "s"))
    grade = abs(b["max_grade_pct"] - a["max_grade_pct"]) >= MATERIAL["max_grade_pct"]
    if abs(d) >= MATERIAL["distance_m"]:
        out.append(f"{cause} make the route {fmt(abs(d))} m {'longer' if d > 0 else 'shorter'}.")
    elif phrases or grade:
        out.append(f"{cause} change the route but keep its length about the same.")
    else:
        return out[0] + " " + cause + NO_CHANGE
    if phrases:
        out.append(f"The new route {join(phrases)}.")
    if grade:
        verb = "falls" if b["max_grade_pct"] < a["max_grade_pct"] else "rises"
        out.append(f"Its maximum gradient {verb} from {fmt(a['max_grade_pct'], 1)}% to {fmt(b['max_grade_pct'], 1)}%.")
    return " ".join(out)


def explain(ref, allowed, learned, has_bans=True):
    """Return (part 1: effect of the hard restrictions, part 2: effect of the learned preferences)."""
    p1 = part("The plain shortest route", "The hard restrictions", ref, allowed) if has_bans else NO_BANS_TEXT
    p2 = part("The shortest allowed route", "The learned preferences", allowed, learned)
    return p1, p2


# How each stated number is found again in the finished text: (feature, pattern, word that means "b is lower than a").
PATTERNS = [("distance_m", r"route ([\d,]+) m (longer|shorter)", "shorter"),
            ("steps_m", r"(avoids|adds) ([\d,]+) m of steps", "avoids"),
            ("kerb_units", r"has ([\d,]+) (fewer|more) kerb", "fewer"),
            ("steep_m", r"has ([\d,]+) m (less|more) steep ground", "less"),
            ("unknown_grad_m", r"has ([\d,]+) m (less|more) unmeasured gradient", "less")]


def num(s):
    return float(s.replace(",", ""))


def check_facts(parts, pairs):
    """Read the numbers back out of the finished TEXT and compare each with the stored route measures.

    parts = (part 1 text, part 2 text); pairs = [(a, b) for part 1, (a, b) for part 2]. Checks the size AND the
    direction of every stated difference, each stated route length, and both ends of a "maximum gradient ... from
    x% to y%" statement. Returns (numbers checked, numbers wrong).
    """
    checked = wrong = 0
    for text, (a, b) in zip(parts, pairs):
        if text == NO_BANS_TEXT:
            continue
        m = re.search(r"route is ([\d,]+) m\.", text)                 # the stated length is route a's length
        checked += 1
        wrong += not (m and abs(num(m.group(1)) - a["distance_m"]) <= 0.5 + 1e-9)
        for feat, pat, less_word in PATTERNS:
            m = re.search(pat, text)
            if not m:
                continue
            g = m.groups()
            value, word = (g[0], g[1]) if g[0][0].isdigit() else (g[1], g[0])
            diff = b[feat] - a[feat]
            checked += 1
            wrong += not (abs(num(value) - abs(diff)) <= 0.5 + 1e-9 and (word == less_word) == (diff < 0))
        m = re.search(r"maximum gradient (falls|rises) from ([\d.]+)% to ([\d.]+)%", text)
        if m:
            checked += 2
            wrong += not abs(float(m.group(2)) - a["max_grade_pct"]) <= 0.05 + 1e-9
            wrong += not abs(float(m.group(3)) - b["max_grade_pct"]) <= 0.05 + 1e-9
            wrong += (m.group(1) == "falls") != (b["max_grade_pct"] < a["max_grade_pct"])
    return checked, int(wrong)


def check_coverage(text, a, b):
    """(mentioned, material): how many material differences between a and b have their keyword in this part's text."""
    mat = [f for f in MATERIAL if abs(b[f] - a[f]) >= MATERIAL[f]]
    return sum(any(k in text for k in KEYWORD[f]) for f in mat), len(mat)


def syllables(w):
    w = w.lower()
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1:
        n -= 1
    return max(n, 1)


def flesch(text):
    sents = [s for s in re.split(r"[.!?]+\s", text) if s.strip()]
    words = re.findall(r"[A-Za-z']+", text)
    syl = sum(syllables(w) for w in words)
    return 206.835 - 1.015 * len(words) / max(len(sents), 1) - 84.6 * syl / max(len(words), 1), len(words) / max(len(sents), 1)


BAN_WORDS = {"steps": "steps", "raised_kerb": "known raised kerbs", "grade_12": "steeper than 1 in 12",
             "grade_20": "steeper than 1 in 20"}


def write_markdown(out, summary_lines, path):
    """The explanations as a page for reading. Repeats that give the same explanation for a journey are shown once."""
    L = ["# Route explanations", "",
         f"Learned routes at noise = {NOISE_SHOWN}, test journeys, all repeats. Made by step16_explain.py; do not edit by hand.", "",
         "How to read an entry: **Hard restrictions** compares the plain shortest route with the shortest route the profile "
         "is allowed to use. **Learned preferences** compares that shortest allowed route with the route chosen using the "
         "learned weights. A feature is mentioned only if the difference is material (thresholds at the top of the script). "
         "A journey is in the test set of some repeats only, so each entry lists the repeats it comes from.", "",
         "## Checks", ""] + ["- " + x for x in summary_lines] + [""]
    for pid, g in out.groupby("profile"):
        p = PROFILES[pid]
        bans = ", ".join(BAN_WORDS.get(b, b) for b in p["bans"]) or "none"
        weights = ", ".join(f"{k} {v:.2f}" for k, v in sorted(p["weights"].items(), key=lambda kv: -kv[1]))
        L += [f"## Profile {pid}: {p['name']}", "", f"Hard restrictions (bans): {bans}. True weights: {weights}.", ""]
        for od, j in g.groupby("od_id"):
            for (p1, p2), k in j.groupby(["restrictions_part", "preferences_part"], sort=False):
                seeds = ", ".join(str(x) for x in sorted(k.seed))
                flag = "" if k.facts_ok.all() else " (FACT CHECK FAILED)"
                L += [f"### Journey {od} (repeat{'s' if len(k) > 1 else ''} {seeds}){flag}", "",
                      f"- **Hard restrictions:** {p1}", f"- **Learned preferences:** {p2}", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    df = pd.read_csv(config.OUTPUTS / "routing_results.csv")
    df["noise"] = df["noise"].fillna("")
    df = df[df.found.astype(bool)]
    measures = ["distance_m", "steps_m", "kerb_units", "steep_m", "max_grade_pct", "unknown_grad_m"]
    for c in ("unknown_grad_m", "max_grade_pct"):
        df[c] = df[c].fillna(0.0)
    key_cols = ["seed", "profile", "od_id"]
    ref = df[df.method == "shortest_nobans"].set_index(key_cols)[measures]
    alw = df[df.method == "shortest_bans"].set_index(key_cols)[measures]
    lrn = df[(df.method == "learned") & (df.noise == NOISE_SHOWN)].set_index(key_cols)[measures]
    rows = []
    for key in lrn.index:
        if key not in ref.index or key not in alw.index:
            continue
        r, a, l = ref.loc[key], alw.loc[key], lrn.loc[key]
        p1, p2 = explain(r, a, l, has_bans=bool(PROFILES[key[1]]["bans"]))
        text = p1 + " " + p2
        n_num, n_wrong = check_facts((p1, p2), [(r, a), (a, l)])
        h1, m1 = check_coverage(p1, r, a)
        h2, m2 = check_coverage(p2, a, l)
        ease, wps = flesch(text)
        rows.append(dict(seed=key[0], profile=key[1], od_id=key[2], text=text, restrictions_part=p1, preferences_part=p2,
                         restrictions_change_route=m1 > 0, preferences_change_route=m2 > 0,
                         numbers_checked=n_num, numbers_wrong=n_wrong, facts_ok=n_wrong == 0, material=m1 + m2, mentioned=h1 + h2,
                         flesch_ease=ease, words_per_sentence=wps))
    out = pd.DataFrame(rows)
    out.to_csv(config.OUTPUTS / "explanations.csv", index=False)
    n = len(out)
    tot = out.material.sum()
    summary = [
        f"{n} explanations (learned routes at noise = {NOISE_SHOWN}, test journeys, all repeats)",
        f"factual consistency: {out.numbers_checked.sum()} numbers read back from the text, {out.numbers_wrong.sum()} wrong; "
        f"{100 * out.facts_ok.mean():.1f}% of explanations have every stated number matching the route data",
        f"coverage: {out.mentioned.sum()} of {tot} material differences mentioned ({100 * out.mentioned.sum() / max(tot, 1):.1f}%)",
        f"readability: Flesch reading ease {out.flesch_ease.mean():.0f} (range {out.flesch_ease.min():.0f} to {out.flesch_ease.max():.0f}; "
        f"60 to 70 = standard, 70 to 80 = fairly easy, 30 to 50 = difficult), {out.words_per_sentence.mean():.0f} words per sentence"]
    print("\n".join(summary))
    write_markdown(out, summary, config.OUTPUTS / "explanations.md")
    both = out.groupby("profile").apply(lambda g: pd.Series({
        "explanations": len(g), "any_difference_%": 100 * (g.material > 0).mean(),
        "restrictions_change_route_%": 100 * g.restrictions_change_route.mean(),
        "preferences_change_route_%": 100 * g.preferences_change_route.mean(),
        "flesch_ease": g.flesch_ease.mean(), "words_per_sentence": g.words_per_sentence.mean()}), include_groups=False)
    print("\nBy profile:")
    print(both.round(1).to_string())
    print("\nExamples (first explanation for each of profiles 1, 3, 8):")
    for pid in (1, 3, 8):
        g = out[out.profile == pid]
        if len(g):
            print(f"\nprofile {pid}: {g.iloc[0].text}")
    print("\nsaved outputs/explanations.csv and outputs/explanations.md (open the .md file to read the explanations)")


if __name__ == "__main__":
    main()
