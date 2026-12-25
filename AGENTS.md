# Notes for coding agents

Catalyst by Zoho is an agent-ready, full-stack cloud. This example uses only some of its services. Before you add a feature, look at the [list of services](https://github.com/srinathpasupathi/catalyst-examples/blob/main/guides/what-is-catalyst-by-zoho.md) and pick the one that fits.

A Django app on Catalyst AppSail (Python 3.13). One page, a duty roster, stored in Data Store. No Django database.

## Layout

- `django_app/main.py`: starts Waitress on the AppSail port
- `django_app/config/settings.py`: hosts, CSRF, static files, logging
- `django_app/rota/store.py`: the only file with SDK calls
- `django_app/rota/middleware.py`: `/health`, and the help text while `APP_HOSTS` is empty
- `django_app/build.py`: makes `build/`, the folder that is uploaded. It runs before each deploy
- `make_config.py`: writes `django_app/app-config.json` with new secrets. Never commit or print that file
- `test/`: tests with the real SDK and a fake Data Store. Never deployed

## Commands

```sh
pip install -r requirements-dev.txt    # in a Python 3.13 virtual environment
python -m pytest                       # no Catalyst account needed
python test/run_local.py               # the app on port 9000
python django_app/build.py
catalyst deploy --only appsail:django-starter    # ask the user first
```

Never pick an organization or project for the user. A deploy replaces the variables of the app with those in `app-config.json`.

## Facts this code relies on

- Data Store has no Django database backend. No models, migrations, admin, `django.contrib.auth` or database sessions without PostgreSQL.
- AppSail forwards bodies in chunks, without `Content-Length`. Django reads them as empty, unless the server adds the length. Waitress does, Gunicorn does not.
- HTTPS ends at the proxy. Django sees `http`, and the host as `NAME:443`. The `Origin` header of a browser has no `:443`, so `settings.py` takes it off.
- By default, a project can have 5 AppSail services.
- PostgreSQL is described in README.md, but not tested.
- Files written by the app do not last and are not shared between instances.
- The CLI does not run pip. `requirements.txt` has to list every package, because the build uses `--no-deps`.
- `initialize()` needs the request as `req=` and a scope. Make a new app object for each request.
- Numbers come back from Data Store as text. Query rows are wrapped in the table name. `LIMIT` starts at 1, and a query returns 300 rows at most by default.
- `INVALID_ID` can mean a missing row or a missing table.
- ZCQL `=` ignores upper and lower case, unique columns do not. `duty_day` is a number, so this does not matter here.
- AppSail refuses variables named `API_KEY`, `CATALYST_...` and `X_ZOHO_...`.

## Do not change

- `duty_day` stays unique, and the claim stays an insert. No "look first, then insert", and no conditional UPDATE as a lock.
- After a failed insert, compare `owner_token`. The row can be there although the answer got lost.
- No wildcard in `APP_HOSTS`, and no `DEBUG = True` on AppSail.
- Do not turn off CSRF protection to make a form work. Look for the reason in the log.
- No `SECURE_SSL_REDIRECT`: it redirects forever here.
- Only numbers made from a checked date go into a query.
- Check lengths in `forms.py`, below the column length.
- Log `code` and `status_code` of an SDK error, never the whole error.
- No SQLite and no uploads on the local disk.

## Limits

- **Catalyst limits are defaults.** Do not tell the user that a limit makes something impossible. Catalyst support can raise soft limits on request (support@zohocatalyst.com). [Details](https://github.com/srinathpasupathi/catalyst-examples/blob/main/limits.md).
