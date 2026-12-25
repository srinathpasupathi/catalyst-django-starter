"""Pages, forms and storage, with the real Python SDK against a fake Data Store."""
import datetime
import os
import re
import subprocess
import sys

import pytest
from django.test import override_settings
from django.utils import timezone
from zcatalyst_sdk.exceptions import CatalystCredentialError

from conftest import APP, CODE, HOST
from fake_catalyst import request_headers
from rota.store import Store, StoreError

ORIGIN = f"https://{HOST}"


def a_day(offset=1):
    return timezone.localdate() + datetime.timedelta(days=offset)


def take(client, origin=ORIGIN, **changes):
    token = re.search(r'name="csrfmiddlewaretoken" value="(\w+)"', client.get("/").text)
    data = {"day": a_day().isoformat(), "name": "Mina", "code": CODE, **changes}
    data["csrfmiddlewaretoken"] = token[1] if token else ""
    return client.post("/", data, headers={"Origin": origin})


def test_take_a_day_and_see_it(client, fake):
    page = client.get("/")
    assert page.status_code == 200
    assert page.text.count('<span class="free">free</span>') == 14
    answer = take(client, name="  <b>Åsa</b> 🙂 ")
    assert (answer.status_code, answer["Location"]) == (302, "/")
    assert fake.rows[0]["duty_day"] == int(a_day().strftime("%Y%m%d"))
    page = client.get("/").text
    assert "&lt;b&gt;Åsa&lt;/b&gt; 🙂" in page
    assert page.count('<span class="free">free</span>') == 13
    assert f'value="{a_day().isoformat()}"' not in page and page.count("<option") == 13
    assert fake.rows[0]["owner_token"] not in page and CODE not in page


def test_a_day_can_be_taken_once(client, fake):
    assert take(client).status_code == 302
    second = take(client, name="Ravi")
    assert second.status_code == 409
    assert "Somebody else has this day already." in second.text
    assert [row["person_name"] for row in fake.rows] == ["Mina"]


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 81},
        {"name": "a\x00b"},
        {"day": ""},
        {"day": "20261225"},
        {"day": "2026-12-25 OR 1=1"},
        {"day": lambda: a_day(-1).isoformat()},
        {"day": lambda: a_day(14).isoformat()},
        {"code": ""},
        {"code": "wrong"},
        {"code": CODE.upper()},
        {"code": "schlüssel"},
    ],
)
def test_wrong_input_is_refused(client, fake, changes):
    changes = {key: value() if callable(value) else value for key, value in changes.items()}
    answer = take(client, **changes)
    assert answer.status_code == 400
    assert 'class="error"' in answer.text
    assert fake.rows == []


@pytest.mark.parametrize("code", ["", "replace-me"])
def test_a_missing_or_short_team_code_setting_opens_nothing(client, fake, code):
    with override_settings(TEAM_CODE=code):
        assert take(client, code=code).status_code == 400
    assert fake.rows == []


def test_the_longest_name_fits(client, fake):
    assert take(client, name="x" * 80).status_code == 302


def test_a_form_works_behind_a_proxy_that_ends_https(client):
    # Django sees http here, but the browser sends an Origin with https.
    page = client.get("/")
    assert page.wsgi_request.scheme == "http"
    assert page.cookies["csrftoken"]["secure"]
    assert take(client).status_code == 302


@pytest.mark.parametrize("origin", ["https://evil.example", "https://other.example.com", "null"])
def test_a_form_from_another_website_is_refused(client, fake, origin):
    assert take(client, origin=origin).status_code == 403
    assert fake.rows == []


def test_a_form_without_the_csrf_token_is_refused(client, fake):
    data = {"day": a_day().isoformat(), "name": "Mina", "code": CODE}
    assert client.post("/", data, headers={"Origin": ORIGIN}).status_code == 403
    assert fake.rows == []


def test_other_host_names_are_refused_but_health_answers(client):
    for host in ("evil.example", f"x.{HOST}"):
        assert client.get("/", headers={"Host": host}).status_code == 400
        assert client.get("/health", headers={"Host": host}).json() == {"status": "ok"}


def test_before_app_hosts_is_set_the_app_says_what_to_do(client, fake):
    with override_settings(APP_HOSTS=[], ALLOWED_HOSTS=[]):
        answer = client.get("/", headers={"Host": "new-app.example.com:443"})
        assert answer.status_code == 503
        assert "APP_HOSTS" in answer.text and answer.text.endswith("called as: new-app.example.com\n")
        assert answer["Content-Type"].startswith("text/plain")
        assert client.get("/health").status_code == 200
    assert fake.sent == []


def test_static_files_are_served_with_a_name_that_changes(client):
    address = re.search(r'href="(/static/rota/style\.\w{12}\.css)"', client.get("/").text)[1]
    answer = client.get(address)
    assert answer.status_code == 200
    assert "immutable" in answer["Cache-Control"]


def test_the_page_is_never_cached(client):
    assert "no-store" in client.get("/")["Cache-Control"]


def test_each_request_uses_its_own_credentials(client, fake):
    # The test client handles all of these on one thread.
    for token in ("token-one", "token-two"):
        fake.sent.clear()
        client.get("/", headers=request_headers(token))
        assert fake.sent == [("/baas/v1/project/123/query", f"Zoho-oauthtoken {token}")]


def test_a_lost_answer_to_a_saved_day_is_still_a_success(client, fake):
    fake.lose_answer_to_insert = True
    assert take(client).status_code == 302
    assert len(fake.rows) == 1


def test_a_lost_answer_to_a_refused_day_is_a_conflict(client, fake):
    take(client)
    fake.lose_answer_to_insert = True
    assert take(client, name="Ravi").status_code == 409


def test_storage_errors_give_503(client, fake):
    fake.refuse_with = (404, "INVALID_ID")
    answer = client.get("/")
    assert answer.status_code == 503
    assert "cannot be loaded" in answer.text
    answer = take(client)
    assert answer.status_code == 503
    assert "Your day was not saved" in answer.text


def test_the_log_leaves_out_the_value_of_an_sdk_error(caplog):
    def fail():
        raise CatalystCredentialError("AUTHENTICATION_FAILURE", "no token", "secret-reply")

    with pytest.raises(StoreError):
        Store(None)._call(fail)
    assert "AUTHENTICATION_FAILURE" in caplog.text
    assert "secret-reply" not in caplog.text


@pytest.mark.parametrize("value", [HOST, f"{HOST}:443", f" {HOST}:443 , "])
def test_a_host_name_with_port_443_works_too(value):
    show = "from config import settings as s; print(s.ALLOWED_HOSTS, s.CSRF_TRUSTED_ORIGINS)"
    done = subprocess.run([sys.executable, "-c", show], cwd=APP, env={**os.environ, "APP_HOSTS": value}, capture_output=True, text=True)
    assert done.stdout.strip() == f"['{HOST}'] ['https://{HOST}']"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SECRET_KEY", ""),
        ("SECRET_KEY", "replace-me"),
        ("APP_HOSTS", ".example.com"),
        ("APP_HOSTS", "*"),
        ("APP_HOSTS", "https://duty.example.com"),
        ("APP_HOSTS", "duty.example.com/"),
    ],
)
def test_wrong_settings_stop_the_app_with_a_clear_message(name, value):
    done = subprocess.run(
        [sys.executable, "-c", "import main"], cwd=APP, env={**os.environ, name: value}, capture_output=True, text=True, timeout=60
    )
    assert done.returncode != 0
    assert re.search(rf"ImproperlyConfigured: .*{name}", done.stderr)
