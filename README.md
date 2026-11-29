# DUFS Quant Fund annual trading competition

A static website for GitHub Pages: CSV leaderboards, public team performance,
round briefs, datasets, FAQs, and simulator documentation. Python and Jinja build
the static files; GitHub Pages serves them without a backend or database.
The pages and downloads work without JavaScript. Round countdowns use a small
browser script; the exact opening and end times remain visible on individual
round pages without it.

## Preview locally

From this folder on Windows:

```powershell
.\start.ps1
```

This installs the build dependency, builds `dist/`, and serves it at
**http://127.0.0.1:8000**. No organiser setup is needed. Stop with Ctrl+C.
Use `-Port 8001` for another port, or `-BuildOnly` to generate files without
starting the preview. Rebuild after editing content; the preview does not watch
for changes.

Alternatively, with Python 3.11 or later:

```sh
python -m pip install -r requirements.txt
python scripts/build_site.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Serve **only `dist/`**, which contains the public website.

## Edit content

| File | Purpose |
| --- | --- |
| `content/site.json` | Site title, introduction, organiser notes, and general FAQs |
| `content/teams.csv` | Public team IDs and names; no participant accounts |
| `content/rounds/round-1.json` | Round title, status, brief, deadline, datasets, and FAQs |
| `content/results/overall.csv` | Overall standings |
| `content/results/round-1.csv` | Standings for that round |
| `content/downloads/` | Dataset files referenced by released rounds |
| `templates/` and `static/` | Page layouts, styles, branding, and simulator guide |

The competition has four rounds. Empty CSVs show an awaiting-results message.

### Publish leaderboard results

Add each team to `content/teams.csv` using a unique, stable ID and name:

```csv
team_id,team_name
example-team,Example Team
another-team,Another Team
```

IDs can contain letters, numbers, underscores, and hyphens.
Do not change an ID after using it in results.
Quote names containing commas according to normal CSV rules.

Edit `content/results/overall.csv`, or a round's CSV:

```csv
team_id,round_id,score
example-team,overall,82.4
another-team,overall,75
```

For round results, use the round slug (such as `round-1`) instead of `overall`.
`team_id` and `score` are required. `round_id` is optional, but must match the
filename when present. Save as UTF-8; an Excel UTF-8 BOM is supported.

- Each CSV is the complete leaderboard for that scope; omit teams without a score.
- Higher scores rank first. Equal scores share rank (1, 1, 3).
- Overall results are supplied independently; they are not calculated from rounds.
- Team pages show the same scores as PnL. Missing results display a dash.
- Duplicate/unknown team IDs, mismatched rounds, blank/non-finite scores,
  more than ten decimal places, and absolute scores above 10^15 fail the build.
- Maximum CSV size: 1 MB; maximum rows: 1,000.
- A header-only or missing result CSV means no results yet. Unreleased round
  results are never included in the generated website.

Rebuild to preview. Commit and push the content files to publish an update.
Restore a previous CSV through Git to restore earlier results. No upload form
or manual publication dashboard is needed.

### Publish a round and its data

Edit the corresponding file in `content/rounds/`. Example:

```json
{
  "title": "Round 1",
  "slug": "round-1",
  "order": 1,
  "state": "open",
  "description": "Your round brief and evaluation rules.\n\nAdd further instructions here.",
  "opens_at": "2026-12-02T18:00:00+00:00",
  "deadline": "2026-12-10T17:00:00+00:00",
  "datasets": [
    {"title": "Market prices", "file": "round-1/prices.csv"},
    {"title": "Matching bots data", "file": "round-1/prices_bots.csv"}
  ],
  "faqs": [
    {"question": "Which files do I need?", "answer": "Download both matching CSVs."}
  ]
}
```

The example files belong in `content/downloads/round-1/`. Paths and filenames
are case-sensitive on GitHub Pages. Missing files fail the build. Only files
referenced by released rounds are copied, and all published downloads are public.
Opening times (`opens_at`) and deadlines are optional; use ISO timestamps with
timezone offsets. Round cards show a live countdown; individual round pages also
show the full timetable. At the scheduled opening time, the card turns dark blue
and its timer switches to "Closes in". At the deadline it returns to the normal
style and shows "Round ended". All dates use December 2026, UK time (GMT).
Set `subtitle` to name a round's challenge, and `hide_subtitle` to `true` to show
a blurred placeholder on its card until the title is ready to reveal.
Plain-text descriptions and answers support paragraphs separated by blank lines.

States are `unreleased` (Upcoming), `open`, and `closed`. Update the state yourself;
deadlines do not automatically change it. The first open round in display order
is linked as Current round. `order` is optional and otherwise follows filename
order. Closed rounds keep their briefs, FAQs, downloads, and results.
Unreleased rounds show only a status page; their brief, FAQs, data, and results
are excluded from `dist/`. Content in a public source repository is still public,
so keep confidential future material outside the repository until release.

Strategies are submitted by email to tsls95@durham.ac.uk as a ZIP containing one
Python file, with the team name included in the email.

## GitHub Pages

The workflow at `.github/workflows/pages.yml` builds and deploys on pushes to
`main`, and validates pull requests. It uploads **only `dist/`**.

On GitHub Free, use a public repository. All committed source files and their
history are public, including content for rounds marked `unreleased`. Keep future
briefs and market data outside this project until you are ready to release them.

1. Put this project into your public GitHub repository on `main`. The existing `.gitignore`
   excludes local databases, environments, backups, secrets, and generated files.
2. In the repository, open **Settings > Pages > Build and deployment**, and set
   **Source** to **GitHub Actions**.
3. Push to `main`, or run the **GitHub Pages** workflow from the Actions tab.
4. Open the URL reported by the deployment job.

The workflow obtains the base path from GitHub Pages, so links and downloads work
for both `https://owner.github.io/repository/` and a site at a domain root. To
inspect project-path output locally:

```sh
python scripts/build_site.py --base-path /trading-comp-website
```

Serve that output under `/trading-comp-website/` when previewing it, or rebuild
without the flag for the normal local preview. If your default branch is not
`main`, update the workflow's triggers and deployment condition.

See GitHub's [custom Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

## Participant downloads

Participants use
[DUFS-trading-simulator-2026](https://github.com/FoxHenderson/DUFS-trading-simulator-2026)
and download its latest `main` branch to receive round releases in `Data/`.

Backtests run directly through `main.py --round ... --algo ...`, with `--fx`
when required. Install the simulator's own `requirements.txt`. The optional
starter ZIP extracts into `strategy/`, preserving the simulator's files and
dependencies. It includes a blank strategy and a ZIP helper; no runner or data.
The helper packages only `examplealgo.py`. Participants email the ZIP to
tsls95@durham.ac.uk and include their team name in the email.

- `resources/participant-starter/`: editable starter files and quick start.
- `templates/competition/includes/simulator_guide.html`: full web guide.
- `scripts/simulator.py`: simulator links and starter filename.
- `resources/downloads/`: generated starter ZIP, included in every static build.

After changing the starter, regenerate the download locally, then commit the updated ZIP:

```powershell
.\.venv-win\Scripts\python.exe scripts/build_participant_downloads.py
.\.venv-win\Scripts\python.exe scripts/build_site.py
```

## Validation

```powershell
.\.venv-win\Scripts\python.exe -m unittest discover -s tests -v
.\.venv-win\Scripts\python.exe scripts/browser_check.py
```

Browser checks require `requirements-dev.txt` and Microsoft Edge. They cover
public pages, CSV standings and ties, round FAQs/downloads, project-path URLs,
mobile layouts, and operation without JavaScript, using temporary fixture data.
They do not modify competition content. Screenshots go to `test-results/`.

#   t r a d i n g - c o m p e t i t i o n - w e b s i t e  
 