# Gradebook template

A plain-text gradebook: raw scores in a CSV file, a Python script that
computes final grades from them, and git to keep the history.

This repo is a **template**. It holds no student data and never should.
Each term, create a new private repo from it (see below).

## What's here

| File | What it is |
|---|---|
| `grades.py` | Computes final grades. All settings are in the config block near the top. |
| `gradebook-sample.csv` | Fake students, for testing the script. Safe to share. |
| `.gitignore` | Keeps generated files out of git. |
| `.gitattributes` | Normalizes line endings, so a file saved from Google Sheets doesn't show every line as changed. |
| `README.md` | This file. |

In a course repo, three more files appear:

| File | What it is |
|---|---|
| `gradebook.csv` | The real gradebook. Raw scores only. Tracked in git. |
| `report.csv` | Written by the script. Full breakdown per student. Gitignored. |
| `registrar.csv` | Written by the script. ID, name, letter. The upload file. Gitignored. |

Never edit `report.csv` or `registrar.csv`. They're regenerated on every run.

---

## Setting up a new course

1. On GitHub, click **Use this template**, then create a new **private** repo.
   Name it by course and term, e.g. `marks-spring-2027`.
2. Clone it to your Mac.
3. Create `gradebook.csv`:
   - Copy the header row from `gradebook-sample.csv`.
   - Add one row per student from the registrar's roster: ID, then name.
   - Keep the registrar's name field as is, e.g. `"Berger, Atalia S"`.
     The quotes are needed because the name contains a comma.
4. Edit `SCHEME` in `grades.py` for this syllabus: categories, column
   names, weights, max points, drops. Then make sure the header row in
   `gradebook.csv` has a column for every name in `SCHEME`.
5. Check `CURVE = 0` in `grades.py`.
6. Run `python3 grades.py --provisional`. With no grades entered yet,
   everyone should show as "no grades yet."
7. Commit and push.

If the registrar's export came from Excel, it may start with an invisible
byte-order mark. The script copes with it, but other tools don't. In
VSCodium, check the encoding in the status bar: it should say `UTF-8`,
not `UTF-8 with BOM`.

---

## Entering grades

These rules matter more than anything else in this file.

- **Enter raw scores only.** A bare number, as written on the work:
  `3`, `2.5`, `88`. No `%`, no letters, no `/3`.
- **Know the max for each assignment.** It's in `SCHEME` in `grades.py`.
  The script refuses to run if a score is above its max.
- **Leave ungraded work blank.** Blank is not the same as zero. During
  the term blanks are ignored. At the end they count as zero.
- **Don't sort or reorder rows.** Add new students at the bottom. Sorting
  changes every line and makes the git history useless.
- **Leave `override` and `override_note` alone** unless told otherwise.

### Editing directly on GitHub (simplest)

Open `gradebook.csv` on GitHub, click the pencil icon, type the scores
between the commas, and commit. Each comma separates a column, so count
carefully, or use the column order in the header row.

### Editing in Google Sheets (better for large classes)

1. Download `gradebook.csv` from GitHub.
2. In Google Sheets: **File → Import → Upload**.
3. Enter the grades.
4. **File → Download → Comma-separated values (.csv)**.
5. On GitHub, open `gradebook.csv`, choose **Upload files**, and replace it.
   Or send the file to the instructor.

Use Google Sheets, not Excel. Excel can add a byte-order mark and change
how names with accents are saved.

### Working with a TA

Agree on who enters which columns. Two people editing the same student
row at the same time produces a git conflict, and fixing a conflicted
row by hand is where wrong grades come from.

---

## Checking grades during the term

```bash
python3 grades.py --provisional
```

Blanks are ignored and weights rescale to the categories graded so far.
Run it after each batch of grades is entered; it catches typos the same
day rather than in week 14.

To view the results:

```bash
qsv lens -f 2 report.csv
qsv lens --columns 'full_name|computed|curved|letter' report.csv
```

---

## End of term

### 1. Check for missing work

```bash
python3 grades.py
```

Final mode counts every blank as zero. Before computing anything it
lists every blank cell and asks you to confirm. Blanks that will be
dropped anyway are marked `(dropped — won't count)`. Chase the rest.

### 2. Decide on a curve

A curve adds the same number of points to every student's grade. Try
values with the `--curve` flag, which is **not recorded anywhere**:

```bash
python3 grades.py --curve +1
python3 grades.py --curve +2
```

Watch `DISTRIBUTION` and `NEAR CUTOFFS` on each run. The near-cutoff
list shows who sits just below a letter boundary.

To compare with and without dropped assignments:

```bash
python3 grades.py --no-drop
```

For small, uneven adjustments, such as moving only the A- line, edit
`LETTERS` in `grades.py` instead.

### 3. Record the curve and do the final run

1. Set `CURVE = 2` (or your number) in `grades.py`.
2. Run with **no flag**:
   ```bash
   python3 grades.py
   ```
   The banner at the bottom should show your curve, with no
   "NOT RECORDED" warning.
3. Commit:
   ```bash
   git commit -am "Final grades, curve +2"
   ```

### 4. Upload to the registrar

Upload `registrar.csv`. If the registrar needs Excel format:

```bash
soffice --headless --convert-to xlsx registrar.csv
```

### 5. Tag the final state

```bash
git tag -a fall-2027-final -m "Final grades submitted, curve +2"
git push --tags
```

Use the pattern `TERM-YEAR-final`. The tag freezes the script and the
gradebook together, exactly as they were when grades were submitted.

---

## Looking up past grades

List the tags:

```bash
git tag -n
```

See a file as it was at a tag:

```bash
git show fall-2027-final:gradebook.csv | qsv lens -f 2
git show fall-2027-final:grades.py
```

Save a copy without changing anything in the repo:

```bash
git show fall-2027-final:gradebook.csv > ~/Desktop/fall-2027-gradebook.csv
```

To regenerate that term's `report.csv`, check out the tag, run the
script, then return:

```bash
git checkout fall-2027-final
python3 grades.py
git switch main
```

Tags are also listed on GitHub under **Tags**, next to the branch menu.

---

## Settings reference

All in the config block near the top of `grades.py`.

| Setting | What it does |
|---|---|
| `SCHEME` | One entry per category. `weight` is its share of the final grade (they must add up to 1.0). `cols` lists its columns in `gradebook.csv`; several columns are averaged. `max` is the points each column is graded out of. `drop` (optional) is how many of the lowest scores to discard. |
| `LETTERS` | Cutoffs, highest first. No rounding: 89.97 is below a 90 cutoff. |
| `CURVE` | Points added to every grade. **0 at the start of every term.** The script warns on every run when it isn't 0. |
| `NEAR_WINDOW` | How far below a cutoff counts as "near." |

Command-line flags:

| Flag | What it does |
|---|---|
| `--provisional` | Mid-term mode: blanks ignored, weights rescaled. |
| `--curve +2` | Try a curve for one run. Not recorded. |
| `--no-drop` | Ignore all drops, for comparison. |
| `--near 2.0` | Widen the near-cutoff window for one run. |

---

## Git habits

```bash
git fetch                    # see what's changed on GitHub, without merging
git commit -am "message"     # commit before you pull
git pull --rebase            # bring in remote changes
git push
```

Commit before pulling, so your own work is safe in git before anything
is merged in.

## Privacy

Course repos contain student names, IDs and grades. Keep every course
repo **private**. This template contains no student data – **all names in `gradebook-sample.csv` are completely made up.** Before committing anything to it, run `git status` and check that
`gradebook.csv` isn't listed.
