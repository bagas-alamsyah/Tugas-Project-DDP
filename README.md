# Tugas DDP1 - Kelompok 17

---

## Deskripsi

Tugas akhir DDP1 (G) Fasilkom UI Kelompok 17

## Anggota

- Haris Zidan
- Farraj Bagas Alamsyah
- Muhammad Nur Ataya

# Cari Teman Lomba

A web app that helps university students find teammates for competitions (Hackathon, Business Case, UI/UX Design, Data Science, Competitive Programming) based on skills, team roles, and weekly availability.

## Features

- **Account Authentication**: Email-based sign up and log in with password confirmation, `bcrypt` password hashing, and active-account checks.
- **Participant Profiles**: Configure name, campus, major, graduation year, primary role, experience level, AI/vibe-coding preference (`vibe_pref`), per-skill proficiency levels (`Pemula` / `Menengah` / `Mahir`), structured weekly availability slots, WhatsApp/LinkedIn contact & portfolio links, and profile photo uploads (validated, EXIF-oriented, square-cropped, and compressed to `256x256` WebP).
- **Competitions Catalog & Smart Auto-Detect**: Pre-seeded catalog of national competitions (`SEED_COMPETITIONS`, optionally merged with `data/competitions.csv` if present), search/filter by category and AI policy (`vibe_policy`), duplicate/similar title detection, and keyword-based **Smart Auto-Detect** for category, roles needed, and required skills.
- **50-30-20 Teammate Recommendations**: Ranked candidate cards with an explicit **Skill (50%)**, **Role (30%)**, and **Time (20%)** score breakdown, filtered by target competition, role, AI work preference, and keyword search. Falls back to built-in demo collaborator profiles until at least one other real user registers.
- **Team Recruitment & Management**: Create teams (2–6 members) with needed roles and contact links, 1-click invite recommended candidates directly into a team (`+ Ajak ke Tim`), join open teams, leave teams (automatically removing empty teams), view member avatars, and reach teammates via WhatsApp / LinkedIn links.

## Project Structure

```
Tugas-Project-DDP/
├── README.md
├── pyproject.toml          # Project metadata, dependencies, and pytest config
├── uv.lock                 # Locked dependency graph (managed with uv)
├── settings.toml           # Application title, layout, and default DB path
├── .gitignore
├── .streamlit/
│   └── config.toml         # Streamlit client/browser settings
├── app.py                  # Streamlit entrypoint, DB bootstrap, & page router
├── matching.py             # 50-30-20 matching score engine
├── matching_test.py        # Unit tests for matching logic
├── src/
│   ├── db/                 # libSQL / SQLite & Turso database layer
│   ├── services/           # DB-to-UI data bridge and competition seeder
│   ├── ui/                 # Constants, CSS/image helpers, & modular pages
│   └── utils/              # Time/weekday slot & getter utilities
└── tests/                  # Pytest suite (DB, availability, competitions, teams, users, concurrency, UI smoke)
```

## How Matching Works

Each candidate gets a score from `0` to `1` for a given competition (or across general profiles when `"Semua Kompetisi"` is selected):

```
score = skill_overlap * 0.5 + role_fit * 0.3 + time_overlap * 0.2
```

- **skill_overlap**: When a competition is selected, scores how well the candidate covers the required skills the user does not already have (or all required skills if the user already covers them all), weighted by skill proficiency (`Pemula` 60%, `Menengah` 80%, `Mahir` / `Expert` 100%). Without a competition, complementary skills count `1.0` and shared skills count `0.5`.
- **role_fit**: Evaluates whether the candidate's primary role is needed by the competition and complements the user's role (`1.0` needed & different, `0.7` needed & same, `0.4` other & different, `0.1` other & same; without a competition: `1.0` different, `0.5` same).
- **time_overlap**: Measures shared weekly availability slots (`shared / min(len(user_slots), len(cand_slots))`), with `"Fleksibel Setiap Hari"` treated as a full (`1.0`) overlap.

Candidates are sorted from highest to lowest score (ties broken alphabetically by name), with `Skill (50%)`, `Role (30%)`, and `Time (20%)` percentages displayed on each card. Weights and thresholds are defined at the top of `matching.py` and can be tuned.

## Setup

Requires Python `>=3.11,<3.14`.

### Using `uv` (recommended)

```bash
git clone https://github.com/bagas-alamsyah/Tugas-Project-DDP.git
cd Tugas-Project-DDP
uv sync
uv run streamlit run app.py
```

### Using `venv` and `pip`

```bash
git clone https://github.com/bagas-alamsyah/Tugas-Project-DDP.git
cd Tugas-Project-DDP
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
streamlit run app.py
```

Then open http://localhost:8501

### Database Configuration

By default, `settings.toml` points to a local database file (`app.db`). For remote **Turso / libSQL** or an embedded replica, configure `.streamlit/secrets.toml` (gitignored) with either a `[db]`/`[database]` section (`url` / `path` / `auth_token`) or `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`.

## Running Tests

`pyproject.toml` configures pytest across `tests/` and `matching_test.py`:

```bash
uv run pytest
```

Or inside an activated virtual environment:

```bash
python -m pytest
```

To run database tests against a live Turso instance configured in `.streamlit/secrets.toml` (`[turso]`):

```bash
uv run pytest --turso
```

> **Note:** `pytest --turso` currently does not pass the concurrency tests (`tests/concurrency_test.py`).

## Contributing

- Never push directly to `main` (except small docs fixes); work on your own branch, e.g. `feat/matching`, `feat/storage`, `feat/ui`
- Merge into `main` through a Pull Request with at least one review
- Commit messages start with a type: `feat:`, `fix:`, `docs:`, `chore:`
- Follow PEP 8: `snake_case` for functions and variables, a one-line docstring for every function
- One person per module to avoid merge conflicts

## Scope and Limitations

This is an end-term project, so:

- Competition data uses a built-in seed catalog (`SEED_COMPETITIONS` in `src/ui/constants.py`, optionally merged with `data/competitions.csv` if provided) and manual user additions with keyword-based Smart Auto-Detect (not scraped live from external websites)
- Demo collaborator profiles are shown on the recommendations page only until at least one other real user registers
- No in-app chat; users contact each other externally via WhatsApp / LinkedIn links
- Passwords are hashed with `bcrypt`, but the app is not production-hardened (no email verification or rate limiting)

## Future Work

- In-app chat
- Automatic competition data updates
- Email verification with campus domains
- Support for high school students
- Previous competition experience as a matching factor

## Tech Stack

Python (`>=3.11,<3.14`), Streamlit, libSQL / SQLite (with optional Turso sync), pandas, bcrypt, Pillow, pytest, uv
