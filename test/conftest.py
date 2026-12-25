import os
import pathlib
import subprocess
import sys
import tempfile

import pytest

from fake_catalyst import FakeCatalyst, request_headers

APP = pathlib.Path(__file__).parent.parent / "django_app"
HOST = "duty.example.com"
HOST_HEADER = f"{HOST}:443"  # AppSail adds the port, the Origin header of a browser has none
CODE = "a-team-code-for-tests"

# The SDK and Django read these once, when they are imported. So all of this comes first.
fake_server = FakeCatalyst()
static_files = tempfile.TemporaryDirectory()
os.environ.pop("DJANGO_LOCAL", None)
os.environ.update(
    X_ZOHO_CATALYST_CONSOLE_URL=fake_server.url,
    DJANGO_SETTINGS_MODULE="config.settings",
    SECRET_KEY="only-for-tests-" * 5,
    TEAM_CODE=CODE,
    APP_HOSTS=HOST,
    STATIC_ROOT=static_files.name,
)
subprocess.run([sys.executable, "manage.py", "collectstatic", "--noinput", "--verbosity", "0"], cwd=APP, check=True)

import django  # noqa: E402

django.setup()


@pytest.fixture
def fake():
    fake_server.reset()
    return fake_server


@pytest.fixture
def client(fake):
    """A browser with the checks for hosts and forms switched on."""
    from django.test import Client

    return Client(enforce_csrf_checks=True, headers={"Host": HOST_HEADER, **request_headers()})
