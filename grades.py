#!/usr/bin/env python3
"""
grades.py — compute final grades from gradebook.csv

USAGE
-----
    python3 grades.py                  # FINAL mode
    python3 grades.py --provisional    # mid-term mode
    python3 grades.py --near 2.0       # widen the near-cutoff window
    python3 grades.py --no-drop        # ignore all drops (for comparison)
    python3 grades.py --curve +2       # TRY a curve (not recorded; see CURVE)

TWO MODES — THIS IS THE IMPORTANT PART
--------------------------------------
FINAL (default)
    Every blank cell is treated as a ZERO. All six categories count.
    Before it computes anything, it prints a list of every blank it
    found and asks you to confirm. Use this at end of term.

--provisional
    Blank cells are IGNORED, not zeroed. A student's score reflects
    only work that has been graded so far. Categories with no grades
    at all are dropped and the remaining weights are renormalized to
    100%. Use this during the term.

Running the wrong mode in week 6 makes everyone look like they're
failing. Running the wrong mode in week 15 hides missing work.

INPUT / OUTPUT
--------------
    gradebook.csv   you edit this. Raw scores only. Tracked in git.
    report.csv      written by this script. Full breakdown. Gitignored.
    registrar.csv   written by this script. id, name, letter. Gitignored.

Never edit report.csv or registrar.csv. They are regenerated every run.

CURVE — READ THIS BEFORE YOU SUBMIT GRADES
------------------------------------------
A curve adds the same number of points to every student's computed
grade. The letter comes from the curved number. Two places set it:

  CURVE = 0        in the config block below. This is the curve of
                   record. It lives in this file, so git keeps it.

  --curve +2       on the command line. For TRYING values only. It
                   overrides CURVE for that one run and is recorded
                   nowhere — not in git, not in this file.

The workflow at end of term:
  1. Try values:    python3 grades.py --curve +1
                    python3 grades.py --curve +2
                    Watch DISTRIBUTION and NEAR CUTOFFS each time.
  2. Decide, then set CURVE = 2 in the config block below.
  3. Final run with NO --curve flag:   python3 grades.py
  4. Commit:  git commit -am "Final grades, curve +2"
  5. Upload registrar.csv.

Every run prints the curve in effect at the top and again at the bottom.
If CURVE in the config is not 0, every run warns you — so a curve left
over from last term can't slip into this term's grades. Reset it to 0
when you copy this script to a new course.

Details:
  - Decimals are fine: --curve 1.5. A minus curve works: --curve -2.
  - Curved grades are capped at 100 and floored at 0. report.csv keeps
    the raw `computed` score next to `curve` and `curved`.
  - Drops happen first, then the curve, then the letter. DISTRIBUTION,
    the stats line and NEAR CUTOFFS all use the curved score.
  - Overrides are unaffected; their letter is fixed.

For small, uneven adjustments (moving just the A- line to 88.5), edit
LETTERS instead. You can combine the two, but keep it explainable.
Never edit individual students' grades to curve them.

DROP LOWEST
-----------
A category with `"drop": 1` in SCHEME discards its lowest score before
averaging. `"drop": 2` discards the two lowest, and so on. No `drop`
key, or `"drop": 0`, means nothing is dropped.

Lowest is judged by percentage (score / max), not raw points, so it
stays correct even if assignments in a category have different maxes.

How it interacts with the two modes:
  FINAL         blanks are zeros, so a missed assignment is the lowest
                and is the one dropped. The blank-cell list marks these.
  provisional   drops the lowest of what's been graded so far, but
                never drops a student's only score. Early in term this
                flatters everyone; it's accurate once all are graded.

Every run prints which drops are active. `--no-drop` turns them all off
without editing SCHEME, so you can run both ways and compare.
report.csv has a `dropped` column naming exactly what was discarded,
which is your answer when a student asks.

OVERRIDE
--------
The `override` column in gradebook.csv forces a letter for one student
(incompletes, medical, integrity outcomes). Normally empty. Anyone with
an override is flagged in the report and listed at the end of the run.
Use `override_note` to record why. This is NOT the tool for curving.
"""

import csv
import sys
from pathlib import Path

# ----------------------------------------------------------------------
# CONFIG — edit this block, not the code below
# ----------------------------------------------------------------------

GRADEBOOK = "gradebook.csv"
REPORT = "report.csv"
REGISTRAR = "registrar.csv"

# weight  = share of the final grade
# cols    = column name(s) in gradebook.csv; multiple columns are averaged
# max     = points the assignment is graded out of. One number applies to
#           every column in the category. A list applies per-column and
#           must be the same length as `cols`.
# drop    = optional. How many of the lowest scores to discard before
#           averaging. Omit, or 0, to keep everything.

# EDIT the SCHEME for each particular course – column names must match!
SCHEME = {
    "participation": {
        "weight": 0.20,
        "cols": ["participation"],
        "max": 20,
    },
    "markups": {
        "weight": 0.15,
        "cols": ["markup1", "markup2", "markup3", "markup4", "markup5"],
        "max": 3,
        "drop": 1,
    },
    "exegeses": {
        "weight": 0.15,
        "cols": ["exegesis1", "exegesis2", "exegesis3", "exegesis4", "exegesis5"],
        "max": 3,
        "drop": 1,
    },
    "oral1": {
        "weight": 0.15,
        "cols": ["oral1"],
        "max": 15,
    },
    "oral2": {
        "weight": 0.15,
        "cols": ["oral2"],
        "max": 15,
    },
    "final": {
        "weight": 0.20,
        "cols": ["final"],
        "max": 20,
    },
}

# ----------------------------------------------------------------------
# CURVE — the curve of record. Points added to EVERY student's computed
# grade before the letter is assigned. See "CURVE" at the top of file.
#
#   0      no curve. THIS SHOULD BE 0 AT THE START OF EVERY TERM.
#   2      everyone up two points.   1.5 and -1 also work.
#
# Try values with --curve on the command line first; that flag is not
# recorded anywhere. Set the number here only once you've decided, then
# do the final run WITHOUT --curve and commit, so git records the curve.
# ----------------------------------------------------------------------
CURVE = 0

# Descending. First cutoff the score meets or exceeds wins.
# No rounding is applied anywhere — 89.97 is below a 90 cutoff.
# For uneven, one-boundary adjustments, edit these. For a flat curve,
# use CURVE above instead.
LETTERS = [
    (93, "A"),
    (90, "A-"),
    (87, "B+"),
    (83, "B"),
    (80, "B-"),
    (77, "C+"),
    (73, "C"),
    (70, "C-"),
    (67, "D+"),
    (63, "D"),
    (60, "D-"),
    (0, "F"),
]

# Students within this many points BELOW a cutoff get listed for review.
NEAR_WINDOW = 1.5

# Set False by --no-drop. Don't edit; use the flag.
DROPS_ENABLED = True

# The curve actually used this run: CURVE, or --curve if given.
# Don't edit; set by main().
CURVE_IN_EFFECT = 0.0

ID_COL = "student_id"
NAME_COL = "full_name"
OVERRIDE_COL = "override"
NOTE_COL = "override_note"


# ----------------------------------------------------------------------
# Below here is machinery. You shouldn't need to touch it.
# ----------------------------------------------------------------------


def _fmt(v):
    """Print 3 not 3.0, but keep 2.5 as 2.5."""
    return f"{v:g}"


def maxes_for(cat):
    """Normalize `max` into a list parallel to `cols`."""
    m = cat["max"]
    cols = cat["cols"]
    if isinstance(m, (list, tuple)):
        if len(m) != len(cols):
            raise SystemExit(
                f"CONFIG ERROR: {len(m)} max values for {len(cols)} columns."
            )
        return list(m)
    return [m] * len(cols)


def check_weights():
    total = sum(c["weight"] for c in SCHEME.values())
    if abs(total - 1.0) > 1e-9:
        print(f"WARNING: weights sum to {total:.4f}, not 1.0\n")


def check_columns(fieldnames):
    if fieldnames is None:
        raise SystemExit(f"ERROR: {GRADEBOOK} appears to be empty.")
    if "" in fieldnames or None in fieldnames:
        raise SystemExit(
            "ERROR: unnamed column in the header row.\n"
            "  This is almost always a trailing comma. Every field on the\n"
            "  header line needs a name, and the last one has no comma after it."
        )
    missing = [ID_COL, NAME_COL]
    missing = [c for c in missing if c not in fieldnames]
    for cat in SCHEME.values():
        missing += [c for c in cat["cols"] if c not in fieldnames]
    if missing:
        raise SystemExit(
            "ERROR: gradebook.csv is missing these columns:\n  "
            + "\n  ".join(missing)
        )


def parse_score(raw, col, student):
    """Return float, or None for blank. Dies loudly on garbage."""
    if raw is None:
        return None
    s = raw.strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        raise SystemExit(
            f"ERROR: could not read '{raw}' in column '{col}' "
            f"for {student}.\n  Scores must be bare numbers — no %, no letters."
        )


def drop_count(cat):
    """How many to drop for this category, honoring --no-drop."""
    if not DROPS_ENABLED:
        return 0
    n = cat.get("drop", 0) or 0
    if not isinstance(n, int) or n < 0:
        raise SystemExit(f"CONFIG ERROR: drop must be a whole number >= 0, got {n!r}.")
    if n >= len(cat["cols"]):
        raise SystemExit(
            f"CONFIG ERROR: drop of {n} would discard every column in {cat['cols']}."
        )
    return n


def score_student(row, provisional, out_of_range=None):
    """Return (final_score, {category: pct}, [blank columns], [dropped columns])."""
    student = row.get(NAME_COL, "?")
    blanks = []
    dropped = []
    earned = 0.0
    live_weight = 0.0
    breakdown = {}

    for name, cat in SCHEME.items():
        cols = cat["cols"]
        mx = maxes_for(cat)
        # (fraction, is_blank, position, column) — kept together so a drop
        # can report which column it discarded.
        entries = []

        for i, (col, m) in enumerate(zip(cols, mx)):
            val = parse_score(row.get(col), col, student)
            if val is None:
                blanks.append(col)
                if not provisional:
                    entries.append((0.0, True, i, col))
            else:
                if m in (0, None):
                    raise SystemExit(f"CONFIG ERROR: max of 0 for column '{col}'.")
                if out_of_range is not None and (val > m or val < 0):
                    out_of_range.append((student, col, val, m))
                entries.append((val / m, False, i, col))

        if not entries:
            # provisional mode, nothing graded in this category yet
            breakdown[name] = None
            continue

        # Drop the lowest, but never a student's last remaining score.
        # Ties go to a blank first, then the earlier column, so the
        # reported column is predictable. The arithmetic is identical.
        n = min(drop_count(cat), len(entries) - 1)
        if n > 0:
            ranked = sorted(entries, key=lambda e: (e[0], not e[1], e[2]))
            for e in ranked[:n]:
                dropped.append(e[3])
            gone = {e[2] for e in ranked[:n]}
            entries = [e for e in entries if e[2] not in gone]

        fractions = [e[0] for e in entries]
        mean = sum(fractions) / len(fractions)
        breakdown[name] = mean * 100
        earned += mean * cat["weight"]
        live_weight += cat["weight"]

    if live_weight == 0:
        return None, breakdown, blanks, dropped

    # In provisional mode, renormalize to the categories that have data.
    # In final mode live_weight is 1.0, so this is a no-op.
    return (earned / live_weight) * 100, breakdown, blanks, dropped


def parse_curve(raw):
    """Read a --curve value. Accepts +2, -2, 2, 1.5, and the en/em dash
    or Unicode minus that macOS substitutes for a hyphen."""
    s = raw.strip()
    for ch in ("\u2013", "\u2014", "\u2212"):   # en dash, em dash, minus sign
        s = s.replace(ch, "-")
    try:
        return float(s)
    except ValueError:
        raise SystemExit(
            f"ERROR: --curve needs a number, e.g. --curve +2 or --curve -1.5 "
            f"(got {raw!r})."
        )


def fmt_curve(c):
    """+2, -1.5, 0 — always signed unless zero."""
    return "0" if c == 0 else f"{c:+g}"


def apply_curve(score):
    """Add the curve, then cap at 100 and floor at 0."""
    if score is None:
        return None
    return max(0.0, min(100.0, score + CURVE_IN_EFFECT))


def curve_banner(from_flag):
    """Lines describing the curve in effect. Printed at top and bottom."""
    lines = []
    cfg = float(CURVE)
    if from_flag:
        if CURVE_IN_EFFECT == cfg:
            lines.append(f"Curve: {fmt_curve(CURVE_IN_EFFECT)} "
                         f"(--curve matches CURVE in the config)")
        else:
            lines += [
                "!" * 68,
                f"!!  TRYING CURVE {fmt_curve(CURVE_IN_EFFECT)} FROM THE COMMAND LINE",
                f"!!  CURVE in the config is {fmt_curve(cfg)}. This run's curve is",
                "!!  NOT RECORDED anywhere. Do not upload registrar.csv from it.",
                "!!  When you've decided: set CURVE = "
                f"{CURVE_IN_EFFECT:g} in the config, re-run",
                "!!  WITHOUT --curve, and commit.",
                "!" * 68,
            ]
    elif cfg != 0:
        lines += [
            "!" * 68,
            f"!!  CURVE IN CONFIG IS {fmt_curve(cfg)} — every grade is being "
            f"{'raised' if cfg > 0 else 'lowered'} by {abs(cfg):g}.",
            "!!  Right if this is your final run this term. If this is a NEW",
            "!!  term or course, set CURVE = 0 in the config before going on.",
            "!" * 68,
        ]
    else:
        lines.append("Curve: none (CURVE = 0)")
    return lines


def letter_for(score):
    for cutoff, letter in LETTERS:
        if score >= cutoff:
            return letter
    return LETTERS[-1][1]


def near_cutoff_report(results):
    hits = []
    for r in results:
        if r["curved"] is None or r["override"]:
            continue
        for cutoff, letter in LETTERS:
            gap = cutoff - r["curved"]
            if 0 < gap <= NEAR_WINDOW:
                hits.append((gap, r["curved"], r["name"], letter, cutoff))
                break
    return sorted(hits)


def main():
    args = sys.argv[1:]
    provisional = "--provisional" in args
    if "--no-drop" in args:
        global DROPS_ENABLED
        DROPS_ENABLED = False
    global CURVE_IN_EFFECT
    curve_from_flag = "--curve" in args
    if curve_from_flag:
        try:
            raw = args[args.index("--curve") + 1]
        except IndexError:
            raise SystemExit("ERROR: --curve needs a number, e.g. --curve +2")
        CURVE_IN_EFFECT = parse_curve(raw)
    else:
        try:
            CURVE_IN_EFFECT = float(CURVE)
        except (TypeError, ValueError):
            raise SystemExit(f"CONFIG ERROR: CURVE must be a number, got {CURVE!r}.")
    if "--near" in args:
        global NEAR_WINDOW
        try:
            NEAR_WINDOW = float(args[args.index("--near") + 1])
        except (IndexError, ValueError):
            raise SystemExit("ERROR: --near needs a number, e.g. --near 2.0")

    path = Path(GRADEBOOK)
    if not path.exists():
        raise SystemExit(f"ERROR: {GRADEBOOK} not found in this directory.")

    check_weights()

    # utf-8-sig strips a byte-order mark if present, and is harmless if not.
    # Without this, a BOM makes the first column read as "\ufeffstudent_id".
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        check_columns(reader.fieldnames)
        rows = list(reader)

    if not rows:
        raise SystemExit(f"ERROR: {GRADEBOOK} has a header but no students.")

    has_override = OVERRIDE_COL in (reader.fieldnames or [])
    has_note = NOTE_COL in (reader.fieldnames or [])

    mode = "PROVISIONAL" if provisional else "FINAL"
    print(f"=== {mode} — {len(rows)} students ===")
    configured = [(k, c.get("drop", 0)) for k, c in SCHEME.items() if c.get("drop", 0)]
    if not configured:
        print("Drops: none configured")
    elif DROPS_ENABLED:
        print("Drops: " + ", ".join(f"{k} lowest {n}" for k, n in configured))
    else:
        print("Drops: DISABLED by --no-drop (everything counts)")
    banner = curve_banner(curve_from_flag)
    print("\n".join(banner) + "\n")

    # Range check runs in BOTH modes and is a hard stop. A score above its
    # max silently inflates a category past 100% — e.g. a 5 on an assignment
    # graded out of 3 gives that category 167%. Always a data-entry error.
    bad = []
    for row in rows:
        score_student(row, provisional=True, out_of_range=bad)
    if bad:
        print(f"{len(bad)} SCORE(S) OUT OF RANGE — nothing written:")
        for student, col, val, m in bad:
            g = _fmt(val)
            print(f"    {student:<32} {col:<14} {g} (max {m})")
        raise SystemExit(
            "\nFix these in the gradebook and re-run.\n"
            "  If the max is wrong rather than the score, change it in SCHEME."
        )

    # In final mode, show every blank before computing anything.
    # Students with an override are skipped — their computed score is
    # discarded anyway, so their blanks aren't worth reporting.
    if not provisional:
        all_blanks = []
        skipped = []
        for row in rows:
            ov = (row.get(OVERRIDE_COL) or "").strip() if has_override else ""
            if ov:
                _, _, blanks, _ = score_student(row, provisional=True)
                if blanks:
                    skipped.append((row.get(NAME_COL, "?"), ov, len(blanks)))
                continue
            _, _, blanks, _ = score_student(row, provisional=True)
            _, _, _, will_drop = score_student(row, provisional=False)
            for col in blanks:
                all_blanks.append((row.get(NAME_COL, "?"), col, col in will_drop))
        if skipped:
            print("BLANKS NOT CHECKED (override set):")
            for name, ov, n in skipped:
                print(f"    {name:<32} {ov:<3} {n} blank{'' if n == 1 else 's'} ignored")
            print()
        if all_blanks:
            print(f"{len(all_blanks)} BLANK CELLS — each will be counted as ZERO:")
            for name, col, is_dropped in all_blanks:
                tag = "  (dropped — won't count)" if is_dropped else ""
                print(f"    {name:<32} {col}{tag}")
            reply = input("\nProceed? [y/N] ").strip().lower()
            if reply != "y":
                raise SystemExit("Stopped. Nothing written.")
            print()
        else:
            print("No blank cells among non-override students.\n")

    results = []
    for row in rows:
        score, breakdown, _, dropped = score_student(row, provisional)
        ov = (row.get(OVERRIDE_COL) or "").strip() if has_override else ""
        results.append(
            {
                "id": row.get(ID_COL, ""),
                "name": row.get(NAME_COL, ""),
                "score": score,
                "curved": apply_curve(score),
                "breakdown": breakdown,
                "dropped": dropped,
                "override": ov,
                "note": (row.get(NOTE_COL) or "").strip() if has_note else "",
            }
        )
        r = results[-1]
        r["letter"] = ov if ov else (letter_for(r["curved"]) if r["curved"] is not None else "")

    # ---------------- report.csv ----------------
    cats = list(SCHEME.keys())
    with open(REPORT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([ID_COL, NAME_COL] + cats
                   + ["dropped", "computed", "curve", "curved", "letter", "flag", "note"])
        for r in results:
            cells = []
            for c in cats:
                v = r["breakdown"].get(c)
                cells.append("" if v is None else f"{v:.2f}")
            w.writerow(
                [r["id"], r["name"]]
                + cells
                + [
                    "" if r["override"] else " ".join(r["dropped"]),
                    "" if r["score"] is None else f"{r['score']:.2f}",
                    "" if r["override"] or r["score"] is None else fmt_curve(CURVE_IN_EFFECT),
                    "" if r["override"] or r["curved"] is None else f"{r['curved']:.2f}",
                    r["letter"],
                    "OVERRIDE" if r["override"] else ("PROVISIONAL" if provisional else ""),
                    r["note"],
                ]
            )

    # ---------------- registrar.csv ----------------
    with open(REGISTRAR, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([ID_COL, NAME_COL, "grade"])
        for r in results:
            w.writerow([r["id"], r["name"], r["letter"]])

    # ---------------- distribution ----------------
    print("DISTRIBUTION")
    counts = {}
    for r in results:
        counts[r["letter"] or "—"] = counts.get(r["letter"] or "—", 0) + 1
    order = [l for _, l in LETTERS]
    for letter in order:
        n = counts.get(letter, 0)
        if n:
            print(f"    {letter:<3} {n:>3}  {'█' * n}")
    for letter, n in counts.items():
        if letter not in order:
            tag = "no grades yet" if letter == "—" else "override"
            print(f"    {letter:<3} {n:>3}  ({tag})")

    # Overrides are excluded — an auditor's computed 0.00 would drag the mean.
    # Curved scores — the ones the letters come from.
    scored = [r["curved"] for r in results if r["curved"] is not None and not r["override"]]
    if scored:
        srt = sorted(scored)
        mid = len(srt) // 2
        median = srt[mid] if len(srt) % 2 else (srt[mid - 1] + srt[mid]) / 2
        label = "" if CURVE_IN_EFFECT == 0 else f"   (curved {fmt_curve(CURVE_IN_EFFECT)})"
        print(
            f"\n    mean {sum(scored)/len(scored):.2f}   median {median:.2f}   "
            f"low {min(scored):.2f}   high {max(scored):.2f}{label}"
        )
        capped = sum(1 for r in results
                     if r["score"] is not None and not r["override"]
                     and r["score"] + CURVE_IN_EFFECT > 100)
        if capped:
            print(f"    {capped} student{'' if capped == 1 else 's'} capped at 100 by the curve")

    # ---------------- near cutoffs ----------------
    near = near_cutoff_report(results)
    print(f"\nNEAR CUTOFFS (within {NEAR_WINDOW} below)")
    if near:
        for gap, score, name, letter, cutoff in near:
            print(f"    {score:6.2f}  {name:<32} −{gap:.2f} from {letter} at {cutoff}")
    else:
        print("    none")

    # ---------------- overrides ----------------
    ovs = [r for r in results if r["override"]]
    if ovs:
        print("\nOVERRIDES APPLIED")
        for r in ovs:
            computed = "—" if r["score"] is None else f"{r['score']:.2f}"
            print(f"    {r['name']:<32} {r['override']:<3} (computed {computed}) {r['note']}")

    print(f"\nWrote {REPORT} and {REGISTRAR}.")
    if provisional:
        print("Provisional run — blanks ignored, weights renormalized.")
    # Repeat the curve status last, since the top has scrolled away.
    print()
    print("\n".join(banner))


if __name__ == "__main__":
    main()
