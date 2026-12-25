# Test results

What happened when this starter ran on a real Catalyst project, on 25 December 2026.
I work on Catalyst at Zoho. The tests were run with Claude Code.

## Setup

| | |
|---|---|
| Catalyst environment | Development, India data centre |
| App | AppSail, `python_3_13` (it ran Python 3.13.17 on x86_64), 512 MB |
| Deployed from | A Mac, with Python 3.13 and Catalyst CLI 1.27.2 |
| Data | Made-up names |

The test ran in an AppSail app that was already in the test project, under another name. So the first deploy of a new app, and the time it takes, are not measured. The table was created, and the permissions of App User were cleared, through the Catalyst API and not in the console.

One morning and one app, so treat the timings as examples, not as a guarantee.

## Setup time

From a fresh copy of the repo to the page, with the table already there and nothing in pip's cache:

| Step | Done after |
|---|---|
| Virtual environment and `pip install` | 10 s |
| `make_config.py` and `catalyst init` | 12 s |
| First deploy, with `build.py` | 35 s |
| `APP_HOSTS` set, second deploy, page answers 200 | 64 s |

`APP_HOSTS` was set by a script. By hand it takes longer. The build folder was 38 MB, about 11 MB as a zip.

```
$ catalyst deploy --only appsail:<app>
> python build.py
✔ DEPLOYMENT SUCCESSFUL: <app>
$ curl https://<your host>/
The app runs. One step is left: set APP_HOSTS in app-config.json to the host name of this address and deploy again.
The app was called as: <your host>
$ curl https://<your host>/health
{"status": "ok"}
```

## What failed first

In the first version, that text showed `<your host>:443`, because AppSail passes the host name on with the port. With exactly this value in `APP_HOSTS`, the page opened, but every form was refused:

```
403 Forbidden
```

A browser sends `Origin: https://<your host>`, without the port, and Django compares the two. Now the app takes `:443` off in both places, and the tests send the port as AppSail does. The value with `:443` and the one without were both deployed again, and forms worked.

The first deploy was also refused because the project already had 5 AppSail services:

```
HTTP Error: 403, You have reached the max limit of your current API Limit for AppSail
```

## Start time

An app has [10 seconds](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-basics/#key-points-to-remember) to listen on its port. Three starts reached the end of `config/wsgi.py` 0.92, 0.93 and 1.06 seconds after the process began, and the server was listening about 0.01 seconds later. The first answer after each deploy took 1.8 to 2.1 seconds. After that, the page took about 0.17 seconds, with a new connection each time.

## Linux packages from a Mac

`build.py` ran on the Mac. On AppSail, the compiled part of charset-normalizer was loaded from the uploaded Linux file `md.cpython-313-x86_64-linux-gnu.so`.

## The form

In Chrome, at 1280 and 375 pixels, in light and dark:

| Step | Result |
|---|---|
| Send a wrong team code | 400, "This is not the team code.", and the name stays in the field |
| Send the right one | Saved, and still there after a reload |
| Headers and cookies | `Origin: https://<your host>`, and the `csrftoken` cookie is `Secure` |

The other requests came from a script:

| Request | Answer |
|---|---|
| A free day | 302 to the page |
| The same day again | 409 "Somebody else has this day already." |
| A name with an accent, an apostrophe, HTML, Hindi and an emoji | 302, shown as text |
| Empty name, 81 characters, a day outside the list, `1 OR 1=1` as the day | 400 with a message |
| 80 characters | 302 |
| `Origin` of another website, `null`, or `http://` instead of `https://` | 403 |
| No CSRF cookie, or no token in the form | 403 |
| A body of about 40 kB | 400 |
| Bodies of about 300 kB and 2 MB | 413, the second one without text |

All forms arrived in chunks without `Content-Length`, also when the client had sent that header. A temporary log line in the test copy showed it.

## Host names, static files, health

| Request | Answer |
|---|---|
| `/health`, before and after `APP_HOSTS` was set | 200 |
| `/health` and `/` with `wrong.example.com` in `APP_HOSTS` | 200 and 400 |
| A made-up `Host` header | 400 or 404 from Catalyst, before the app is called |
| The CSS file | 200, compressed, `max-age=315360000, public, immutable` |
| A missing static file, `/admin/` | 404 |

## 20 requests at once for one day

8 rounds, each with 20 requests that were all open at the same time:

| Answer | Count |
|---|---|
| 302, saved | 8, one in each round |
| 409 | 152 |
| 429 or 5xx | 0 |

In each round, the name on the page was the one that got the 302.

## Errors in the log

The Catalyst log had these lines as application logs. For the second one, `APP_HOSTS` was wrong on purpose, for the third one the table name.

```
WARNING rota.store Data Store call failed: DUPLICATE_VALUE (status 409)
ERROR django.security.DisallowedHost Invalid HTTP_HOST header: '<your host>:443'. You may need to add '<your host>' to ALLOWED_HOSTS.
WARNING rota.store Data Store call failed: ZCQL QUERY ERROR (status 400)
WARNING django.security.csrf Forbidden (Origin checking failed - https://evil.example does not match any trusted origins.): /
```

With the wrong table name, the page answered 503 with a message for the visitor.

## Local tests

```
$ python -m pytest -q
45 passed
```

Removing the `owner_token` check on purpose made 3 tests fail. Going back to the first handling of `:443` also made 3 tests fail.

## Not tested

PostgreSQL, neither locally nor on Catalyst. The Production environment, Windows, an own domain, and long uptime.
