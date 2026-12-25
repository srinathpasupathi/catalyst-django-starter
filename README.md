# Django starter for Catalyst by Zoho

A small Django app that you can deploy to Catalyst by Zoho AppSail as it is, or use as a pattern to move your own Django app there.

I work on Catalyst at Zoho. This is my own example, not an official Zoho product.

**About Catalyst by Zoho:** it is an [agent-ready, full-stack cloud](https://catalyst.zoho.com/). One project brings front-end hosting, functions, app hosting, databases, file storage, sign-in, jobs, events and AI services. Coding agents can work with it through [agent skills](https://catalyst.zoho.com/catalyst-agent-skills.html), an [MCP server](https://docs.catalyst.zoho.com/en/ai-toolkit/catalyst-mcp-server/overview/) and a [CLI mode without prompts](https://docs.catalyst.zoho.com/en/ai-toolkit/ni-cli/motivation/).

What is in it:

- Django 6.1 behind Waitress, a real WSGI server, on the managed Python 3.13 runtime.
- One page: who opens the office on which day. People take a free day with a form. The days are stored in Data Store.
- Settings that work behind the AppSail proxy: hosts, forms with CSRF protection, static files, errors in the log.
- A build script that puts the Linux packages into the upload, also when you deploy from a Mac or a Windows PC.
- A [checklist](#move-your-own-django-app) for moving an app you already have.

**Read this first: Django's ORM does not work with Data Store.** Data Store has no Django database backend, so models, migrations and the admin cannot use it. Take Data Store through the Catalyst SDK, as here, if you need a few small tables, and an external PostgreSQL if you already have models or want the admin.

## Status

Measured on 25 December 2026 in the Development environment (India data centre). The commands and outputs are in [RESULTS.md](RESULTS.md).

- **Run live:** the setup below with both deploys, the page and its form in a real browser at desktop and phone width, wrong input, forms from other origins, bodies without `Content-Length`, static files, the Linux packages, errors in the log, and 8 rounds of 20 overlapping requests for one day.
- **Tested locally only:** a lost answer to an insert, and separate credentials for each request. The 45 automated tests use the real Python SDK (1.6.0) against a small fake Data Store.
- **Not tested:** PostgreSQL, the Production environment, Windows, your own domain, long uptime, and the first deploy of a new AppSail app: the test used an app that was already there, with another name.

## How it fits together

```text
browser -- https --> AppSail proxy -- http --> main.py                Waitress, the port
                                               config/settings.py    everything for AppSail
                                               rota/views.py, forms.py
                                               rota/store.py         Python SDK calls
                                                 |
                                               Data Store: DutyDay
```

## Deploy it

The quickest way is to open the folder in a coding agent and paste the prompt from [PROMPT.md](PROMPT.md). To do it yourself, you need a Catalyst project, the CLI (`npm install -g zcatalyst-cli`, then `catalyst login`) and Python 3.13 with pip.

1. **Create the table.** In the console, open **CloudScale > Data Store** and create `DutyDay`:

   | Column | Type | Mandatory | Unique |
   |---|---|---|---|
   | `duty_day` | BigInt | yes | **yes** |
   | `person_name` | Var Char, 100 | yes | no |
   | `owner_token` | Var Char, 50 | yes | no |
   | `created_ms` | BigInt | yes | no |

   Then open its [Scopes & Permissions](https://docs.catalyst.zoho.com/en/cloud-scale/help/data-store/scopes-and-permissions/) and clear every permission of **App User**. Only the app should reach the table.

2. **Get the code and write the config.** The last command makes a random `SECRET_KEY` and a team code, and puts them into `django_app/app-config.json`. Git ignores that file.

   ```sh
   git clone https://github.com/srinathpasupathi/catalyst-django-starter.git
   cd catalyst-django-starter
   python3.13 -m venv .venv && . .venv/bin/activate
   pip install -r requirements-dev.txt
   python make_config.py
   ```

   On Windows, use `py -3.13 -m venv .venv` and then `.venv\Scripts\activate`.

3. **Deploy.** By default, a project can have [5 AppSail services](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-basics/#key-points-to-remember). With 5 already there, the deploy stops with `HTTP Error: 403, You have reached the max limit`. Keep the virtual environment active, because the build uses it. Check afterwards that the content of `catalyst.json` is unchanged. The project ID is in the [General settings](https://docs.catalyst.zoho.com/en/getting-started/set-up-a-catalyst-project/general-settings/) of your project, and the org ID is part of the [console URL](https://docs.catalyst.zoho.com/en/getting-started/catalyst-organizations/).

   ```sh
   catalyst init --org YOUR_ORG_ID -p YOUR_PROJECT_ID -ni
   catalyst deploy --only appsail:django-starter
   ```

   The CLI prints the address of the app. If the first deploy stops with `socket hang up`, run it again.

4. **Tell Django its host name.** Open the address. The app answers with a short text that shows the host name it was called with. Put that name, without `https://`, into `APP_HOSTS` in `app-config.json` and deploy again.

   ```json
   "APP_HOSTS": "YOUR_APP.development.catalystappsail.com"
   ```

5. Open the page, look up `TEAM_CODE` in `app-config.json`, and take a day.

```sh
curl https://YOUR_APP.development.catalystappsail.com/health
# {"status": "ok"}
```

| Setting | |
|---|---|
| `SECRET_KEY` | At least 50 characters. The app does not start without it |
| `TEAM_CODE` | At least 16 characters. With a shorter one, nobody can take a day |
| `APP_HOSTS` | Host names with commas in between, for example with your own domain |
| `APP_TIME_ZONE` | Optional, like `Asia/Kolkata`. Decides when a new day starts. The default is UTC |

A deploy replaces the variables of the app with the ones in `app-config.json`. Change them there, not in the console.

## Try it on your machine

No Catalyst account is needed. The days are kept in memory.

```sh
python -m pytest
python test/run_local.py    # http://127.0.0.1:9000, the team code is in the output
```

## Move your own Django app

Copy `main.py`, `build.py`, `app-config.example.json` and `make_config.py`, then go through these points.

- [ ] **Port.** AppSail gives the port in `X_ZOHO_CATALYST_LISTEN_PORT`. Listen on it, on `0.0.0.0`, [within 10 seconds](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-basics/) by default. Do not run migrations at the start.
- [ ] **A real server.** `manage.py runserver` is [not meant for production](https://docs.djangoproject.com/en/6.1/ref/django-admin/#runserver). `main.py` starts Waitress with `config.wsgi`. Change that name to yours.
- [ ] **Bodies without `Content-Length`.** AppSail forwards a request body in chunks, without that header (measured). Django then takes the body as empty: a form fails with "CSRF token missing", and `request.body` is `b""`. The same happens with Gunicorn. Waitress collects the chunks and adds the length, so it works. Set `max_request_body_size` to the largest upload you accept.
- [ ] **`ALLOWED_HOSTS`.** Use the full host name of your app. Do not use `*` or `.catalystappsail.com`, because other people's apps have names there too.
- [ ] **CSRF.** HTTPS ends at the proxy, so Django sees `http`, and it sees the host as `YOUR_HOST:443` (measured). Without `CSRF_TRUSTED_ORIGINS = ["https://YOUR_HOST"]`, every form answers "Origin checking failed". Write it without `:443`, because browsers leave that out.
- [ ] **HTTPS settings.** Leave `SECURE_SSL_REDIRECT` off, or the app redirects forever. For the same reason, `request.build_absolute_uri()` gives `http://`. The requests had no `X-Forwarded-Proto` header (measured), so `SECURE_PROXY_SSL_HEADER` does not help. Set `CSRF_COOKIE_SECURE` and `SESSION_COOKIE_SECURE` to `True`.
- [ ] **`SECRET_KEY`.** Take it from a variable and keep it the same for every instance and deploy. If it is made at the start, people lose their sessions. If your old key was ever in Git, make a new one.
- [ ] **Static files.** AppSail does not serve them for you. Add WhiteNoise right after `SecurityMiddleware`. `build.py` runs `collectstatic`.
- [ ] **No lasting disk.** Files that the app writes are lost when an instance stops, and other instances never see them. So no SQLite and no `MEDIA_ROOT` on the disk. Put uploads into [Stratus](https://docs.catalyst.zoho.com/en/cloud-scale/help/stratus/introduction/). `LocMemCache` is separate for each instance.
- [ ] **Database.** Data Store through the SDK, or [PostgreSQL](#postgresql-instead-of-data-store). `request.user` and the admin need PostgreSQL. Without a database, sessions can use `signed_cookies`.
- [ ] **Linux packages.** The CLI does not run pip. The packages have to be in the upload, as Linux files. `build.py` downloads them on any system. Put the **full** list with exact versions into `requirements.txt`, because it installs with `--no-deps`. Each package needs a wheel for Linux and Python 3.13. Then add your folders to `SOURCES`.
- [ ] **Errors in the log.** With `DEBUG = False`, Django prints no errors by default. Copy `LOGGING`.
- [ ] **Long work.** A request has [30 seconds](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-basics/) by default, and an idle instance is stopped. Use [Job Scheduling](https://docs.catalyst.zoho.com/en/job-scheduling/) instead of Celery or a thread.

## Data Store with the SDK

```python
app = zcatalyst_sdk.initialize(req=request, scope="admin")
app.datastore().table("DutyDay").insert_row({...})
app.zcql().execute_query("SELECT ... LIMIT 1, 100")
```

- **Always pass the request to `initialize()`,** and always as `req=`. The first argument is a name, not the request.
- **Always give a scope.** This app has no Catalyst users, so it uses `admin` and checks the team code itself.
- **The unique column decides who gets a day.** The app inserts and does not look first, because two people could both see a free day. If the insert fails, it reads the row and compares `owner_token`. So it also knows when the row was saved and only the answer got lost. A conditional UPDATE is not a lock; use an insert into a unique column.
- **`duty_day` is a number** like `20261225`. It needs no quotes in a query, and it sorts by date.
- **Check lengths yourself.** The form stops at 80 characters, the column has 100.

To free a day, delete its row in the console.

## PostgreSQL instead of Data Store

Use this if you have models. The database is somewhere else, for example at a hosting service, and has to accept connections from the internet with TLS. **This part is not tested**, neither locally nor on Catalyst.

1. Add `dj-database-url==3.2.0`, `psycopg==3.3.11` and `psycopg-binary==3.3.11` to `requirements.txt`, and install them.
2. In `settings.py`, replace `DATABASES` with this, and add your apps to `INSTALLED_APPS`:

   ```python
   import dj_database_url

   DATABASES = {
       "default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=60, ssl_require=True)
   }
   ```

3. Add `DATABASE_URL` to `app-config.json`. `build.py` needs a value too, for `collectstatic`: add `"DATABASE_URL": "postgres://build@localhost/build"` to its `env`. It is not used to connect.
4. Run `python manage.py migrate` on your computer before you deploy, with the settings of the app in your shell.

Each instance opens up to 16 connections, one for each thread, and there can be several instances. Use the connection pooler of your provider, or fewer threads.

## Things that can catch you out

- **"Bad Request (400)" on every page:** the host name is not in `APP_HOSTS`. The log shows the name, with `:443` at the end. You can leave that out.
- **"Forbidden (403)" when you send a form:** the log says why. "Origin checking failed" is about `APP_HOSTS`. "CSRF token missing" is often a body that arrived empty.
- **`API_KEY`, `CATALYST_...` and `X_ZOHO_...` are refused** as names of variables on AppSail. `SECRET_KEY` and `DATABASE_URL` are fine (measured).
- **The list does not load:** the table is missing or has another name. The log then says `ZCQL QUERY ERROR (status 400)`.
- **`ImportError` for a package with compiled code:** the folder was built without `build.py`.
- **Catalyst adds a technical cookie of its own.** The app itself sets only `csrftoken`.

## Who can do what

Everybody with the address can read the names. Everybody with the team code can take a day, also with somebody else's name. There is no limit on wrong codes in the app, so keep the code long. If you need to know who somebody is, use [Catalyst Authentication](https://docs.catalyst.zoho.com/en/cloud-scale/help/authentication/introduction/).

## When not to use this

- **You want the whole of Django,** with models and the admin, and no database outside Catalyst.
- **You need only a small JSON API.** A [function](https://docs.catalyst.zoho.com/en/serverless/help/functions/introduction/) is less work.
- **You need WebSockets or async views at scale.** Waitress is a WSGI server.

## Limits

Limits of Catalyst itself that this repo mentions are defaults or what one test project showed, not fixed ceilings. Catalyst support can raise soft limits on request: write to support@zohocatalyst.com with your project, the limit and the number you need. See [Catalyst limits and how to raise them](https://github.com/srinathpasupathi/catalyst-examples/blob/main/limits.md).

## Related examples

- [catalyst-flask-starter](https://github.com/srinathpasupathi/catalyst-flask-starter): deploy a Flask app, or move your own
- [catalyst-express-starter](https://github.com/srinathpasupathi/catalyst-express-starter): deploy an Express app, or move your own
- [catalyst-spring-boot-starter](https://github.com/srinathpasupathi/catalyst-spring-boot-starter): deploy a Spring Boot app, or move your own
- [catalyst-crud-quickstart](https://github.com/srinathpasupathi/catalyst-crud-quickstart): start here: the smallest REST API with a database

All examples, sorted by what you want to build: [catalyst-examples](https://github.com/srinathpasupathi/catalyst-examples).

## License

[MIT](LICENSE)
