"""Starts main.py as AppSail does and talks to it over HTTP."""
import datetime
import os
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import pytest
import requests
from django.utils import timezone

from conftest import APP, CODE, HOST, HOST_HEADER
from fake_catalyst import request_headers


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    log = tmp_path_factory.mktemp("server") / "log.txt"
    with log.open("w") as output:
        process = subprocess.Popen(
            [sys.executable, "-u", "main.py"],
            cwd=APP,
            env={**os.environ, "X_ZOHO_CATALYST_LISTEN_PORT": str(port)},
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    address = f"http://127.0.0.1:{port}"
    try:
        # The first start after an install can be slow, so wait long, but notice a crash at once.
        deadline = time.monotonic() + 60
        while True:
            assert process.poll() is None, f"main.py stopped before it answered:\n{log.read_text()}"
            try:
                requests.get(f"{address}/health", timeout=5)
                break
            except (requests.ConnectionError, requests.Timeout):
                assert time.monotonic() < deadline, "main.py did not answer within 60 seconds"
                time.sleep(0.1)
        yield address, log
    finally:
        process.terminate()
        process.wait(10)


def form_and_headers(url, name="Mina"):
    page = requests.get(url, headers={"Host": HOST_HEADER, **request_headers()}, timeout=10)
    token = re.search(r'name="csrfmiddlewaretoken" value="(\w+)"', page.text)[1]
    day = (timezone.localdate() + datetime.timedelta(days=3)).isoformat()
    form = {"csrfmiddlewaretoken": token, "day": day, "name": name, "code": CODE}
    headers = {
        "Host": HOST_HEADER,
        "Origin": f"https://{HOST}",
        # The cookie is Secure, so `requests` would not send it over http by itself.
        "Cookie": f"csrftoken={page.cookies['csrftoken']}",
        "Content-Type": "application/x-www-form-urlencoded",
        **request_headers(),
    }
    return form, headers


def test_a_form_in_chunks_without_content_length(server, fake):
    # AppSail forwards requests like this.
    form, headers = form_and_headers(server[0])
    body = urlencode(form).encode()
    answer = requests.post(server[0], data=iter([body[:40], body[40:]]), headers=headers, timeout=10, allow_redirects=False)
    assert "Content-Length" not in answer.request.headers
    assert answer.status_code == 302, answer.text
    assert [row["person_name"] for row in fake.rows] == ["Mina"]


def test_large_bodies_are_refused_in_chunks_too(server, fake):
    form, headers = form_and_headers(server[0])
    body = urlencode(form).encode()
    # Django refuses the first one with a 400, Waitress the second one before it gets to Django.
    for size, status in ((40_000, 400), (400_000, 413)):
        chunks = iter([body, b"&x="] + [b"y" * 20_000] * (size // 20_000))
        answer = requests.post(server[0], data=chunks, headers=headers, timeout=10, allow_redirects=False)
        assert answer.status_code == status
    assert fake.rows == []


def test_twenty_people_want_the_same_day(server, fake):
    form, headers = form_and_headers(server[0])

    def take(number):
        return requests.post(
            server[0], data=urlencode({**form, "name": f"p{number}"}), headers=headers, timeout=30, allow_redirects=False
        )

    with ThreadPoolExecutor(20) as pool:
        codes = sorted(answer.status_code for answer in pool.map(take, range(20)))
    assert codes == [302] + [409] * 19
    assert len(fake.rows) == 1


def test_errors_are_in_the_output_without_tokens(server, fake):
    url, log = server
    fake.refuse_with = (404, "INVALID_ID")
    assert requests.get(url, headers={"Host": HOST_HEADER, **request_headers()}, timeout=10).status_code == 503
    requests.get(url, headers={"Host": "wrong.example.com"}, timeout=10)
    text = log.read_text()
    assert "WARNING rota.store Data Store call failed: INVALID_ID (status 404)" in text
    assert "ERROR django.security.DisallowedHost Invalid HTTP_HOST header: 'wrong.example.com'" in text
    assert "admin-token" not in text and CODE not in text
