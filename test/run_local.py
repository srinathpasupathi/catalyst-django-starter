"""Try the app without Catalyst, on http://127.0.0.1:9000. The team code is local-team-code-1.

Days are kept in memory and lost on exit.
"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "django_app"))

from fake_catalyst import FakeCatalyst, request_headers  # noqa: E402

os.environ.update(
    X_ZOHO_CATALYST_CONSOLE_URL=FakeCatalyst().url,
    DJANGO_LOCAL="1",
    SECRET_KEY="only-for-your-own-computer-" * 3,
    TEAM_CODE="local-team-code-1",
    APP_HOSTS="127.0.0.1:9000,localhost:9000",
)

from waitress import serve  # noqa: E402

from config.wsgi import application  # noqa: E402

CATALYST = {f"HTTP_{k.upper().replace('-', '_')}": v for k, v in request_headers().items()}


def with_catalyst_headers(environ, start_response):
    return application({**environ, **CATALYST}, start_response)


print("http://127.0.0.1:9000 (team code: local-team-code-1)")
serve(with_catalyst_headers, host="127.0.0.1", port=9000)
