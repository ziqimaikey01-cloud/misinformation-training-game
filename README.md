# Web-Based Misinformation Training Game

An MSc Computing Science project by Ziqi Mai,
University of Glasgow.

This Django application helps university students practise
recognising misinformation techniques and cues in simulated
social-media content.

## Implemented features

- Pre-test and post-test using assessment forms A and B
- Stage 1: feedback-based or reflection-prompted recognition training
- Five difficulty levels with adaptive progression
- Stage 2: classification of ten simulated feed posts
- Stage 3: fictional post creation, explanation and confidence rating
- Pseudonymous participant IDs and session-based progress tracking
- Database storage and CSV export
- A separate Python script for study-data analysis

## Technology

- Python and Django
- SQLite
- HTML, CSS and JavaScript
- NumPy, pandas, SciPy and Matplotlib for analysis

Dependencies are listed in requirements.txt.

## Local setup

Open a terminal in the project directory containing manage.py.

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Initialise a fresh database

For a fresh installation without an existing db.sqlite3,
create the database tables and load the supplied study items:

```bash
python manage.py migrate
python manage.py loaddata game/training_items.json
python manage.py loaddata game/assessment_items.json
python manage.py loaddata game/stage2_feed.json
```

The fixtures contain:

- 15 Stage 1 training items
- 12 assessment items across forms A and B
- One Stage 2 scenario containing ten posts

These fixtures initialise the task content; they do not recreate
participant responses from the original study.

Back up any existing study database before changing or replacing it.

## Run the application

```bash
python manage.py check
python manage.py runserver
```

Open http://127.0.0.1:8000/ in a web browser.

Start from the home page and use a new test participant ID.
The evaluation follows this sequence:

Pre-test → Stage 1 → Stage 2 → Stage 3 → Post-test.

Continue in the same browser session so that progress is preserved.

The supplied settings are intended for local development and evaluation.

## Optional administration

Create a local administrator account:

```bash
python manage.py createsuperuser
```

Then visit http://127.0.0.1:8000/admin/ while the server is running.

## Export recorded responses

```bash
python manage.py export_study_data --output study_export
```

This creates:

- assessment_attempts.csv
- training_attempts.csv
- feed_attempts.csv
- content_creation_attempts.csv

The export reads responses from the currently configured database.

## Analyse study data

Run the analysis script with a directory containing the four CSV files:

```bash
python analyse_study.py formal_study_export_final
```

Results are written to the analysis_results subdirectory,
including summary tables and figures.

The script is configured for the original study sample:
P01–P04 and P06–P21. P05 is excluded as a test session.

To analyse a different sample, update FORMAL_IDS in analyse_study.py.
A newly initialised database contains no original study responses,
so loading the fixtures alone will not reproduce the dissertation results.

## Main project files

- config/: Django project configuration
- game/models.py: database models
- game/views.py: evaluation and training logic
- game/templates/game/: interface templates
- game/migrations/: database migrations
- game/fixtures/game/: initial training and assessment content
- game/management/commands/export_study_data.py: CSV export
- analyse_study.py: quantitative analysis and figure generation
- requirements.txt: dependencies