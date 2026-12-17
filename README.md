# Base Builder Atlas for Django

Base Builder Atlas is a server-rendered Django website with 19 games, 80 locations, and 80 location images. Each game has its own locations, comparison, planner, layouts, and checklist pages. Django computes recommendations and keeps plans, waypoint notes, and checklist progress in the visitor's browser session.

## Run on Windows

Extract the ZIP and open PowerShell in the folder containing `manage.py`. Use Python 3.10–3.14.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Open the planner at http://127.0.0.1:8000/ and administration at http://127.0.0.1:8000/admin/. Use the account created by `createsuperuser` to sign in to admin.

## Run on Linux or macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

The local development server listens on loopback. Create the admin account once per database.

## Manage the site from your browser

| Admin area | What you can change |
| --- | --- |
| Games | Display name, map subtitle, introduction, research note, and visibility. Hiding a game also closes its direct pages |
| Locations | Display name, region, terrain, resources, build considerations, evidence, coordinates or landmark text, and image credits |
| Users and groups | Staff access and permissions. Give a content editor staff access and the specific **Can change game** or **Can change location** permission |

The database migrations seed the existing games and locations. Changing records in admin takes effect on the next page load. The source catalog supplies the map image files, stable IDs, resource scores, and layout rules. Use the same database across restarts and releases to preserve edits. The viewer and admin use the same web origin.

## Deploy on a Python host

The project runs as a WSGI application. Use Gunicorn on a Linux host with HTTPS. One instance can use SQLite on a persistent disk. Keep the database on that disk and include it in backups, since it stores accounts, catalog changes, and sessions.

| Environment variable | Production value |
| --- | --- |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_SECRET_KEY` | A unique secret from Django's `get_random_secret_key()`. Store it in the host's secret configuration |
| `DJANGO_ALLOWED_HOSTS` | Your actual hostname, or a comma-separated list of exact hostnames, without `https://` or a port |
| `DJANGO_REQUIRE_LOGIN` | `1` for a private site. Use `0` when you're ready to let visitors open and use the planner without accounts. Staff authorization still applies to `/admin/` |
| `ATLAS_DB_PATH` | Absolute path to the SQLite file on your persistent disk. Its parent directory must exist and be writable by the app |
| `DJANGO_TRUST_HTTPS_PROXY` | Set to `1` only if the host's trusted HTTPS proxy strips any supplied `X-Forwarded-Proto` header and sets it from the actual connection |

Run the install, migration, and static build commands with the deployment settings available. Use the host's deployment shell to create the admin user.

```bash
python -m pip install -r requirements-production.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py check --deploy
python manage.py createsuperuser
```

On a managed host that assigns a `PORT`, configure this start command. The host should terminate TLS and route traffic to the app.

```bash
gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
```

For a reverse proxy you run on the same server, bind Gunicorn to `127.0.0.1:8000` and pass the original Host header. WhiteNoise serves collected CSS, JavaScript, and images. Never commit credentials or the SQLite file. In public mode, anonymous plans belong to their current browser session.

## Pages and source files

| Page | Route |
| --- | --- |
| Game library | `/` |
| Locations | `/games/<game>/locations/` |
| Location details | `/games/<game>/locations/<location>/` |
| Compare | `/games/<game>/compare/` |
| Planner | `/games/<game>/planner/` |
| Layouts | `/games/<game>/layouts/` |
| Checklist | `/games/<game>/checklist/` |
| Palworld rare resources | `/games/palworld/resource-routes/` |
| Satisfactory rate calculator | `/games/satisfactory/rate-calculator/` |
| Administration | `/admin/` |

- `config/settings.py` configures visitor access, HTTPS, database storage, and static files.
- `atlas/models.py` and `atlas/admin.py` define editable content and staff controls.
- `atlas/views.py`, `atlas/forms.py`, and `atlas/planning.py` implement the visitor workflow.
- `atlas/data/catalog.json` provides the shipped map evidence, resource scores, and layout rules.

Role fit, resource coverage, and suggested layouts are planning estimates. Image captions identify nearby landmarks and map crops where appropriate.

## Run tests

```bash
python manage.py check
python manage.py test
```

Use the virtual environment's Python executable when the environment is inactive.
