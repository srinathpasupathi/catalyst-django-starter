"""A small local copy of the Data Store endpoints that the real SDK calls.

It answers only the queries used in store.py and fails on anything else. Numbers
are returned as strings on purpose. It is not proof of how the real service behaves.
"""
import json
import re
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TABLE = "DutyDay"
FIND = re.compile(rf"SELECT owner_token FROM {TABLE} WHERE duty_day = (\d{{8}}) LIMIT 1")
LIST = re.compile(
    rf"SELECT duty_day, person_name FROM {TABLE} "
    r"WHERE duty_day >= (\d{8}) AND duty_day <= (\d{8}) ORDER BY duty_day ASC LIMIT 1, 100"
)


def request_headers(token="admin-token"):
    """What AppSail adds to each request. The SDK reads the project and token here."""
    return {
        "X-ZC-ProjectId": "123",
        "X-ZC-Project-Key": "456",
        "X-ZC-Project-Domain": "example.invalid",
        "X-ZC-Environment": "Development",
        "X-ZC-Admin-Cred-Type": "token",
        "X-ZC-Admin-Cred-Token": token,
        "X-ZC-User-Cred-Type": "token",
        "X-ZC-User-Cred-Token": "user-token",
        "X-ZC-User-Type": "user",
    }


class FakeCatalyst(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.lock = threading.Lock()
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.reset()
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def server_bind(self):
        # HTTPServer looks up the host name here, which can take many seconds.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def reset(self):
        self.rows = []
        self.sent = []  # (path, Authorization header) of each call
        self.lose_answer_to_insert = False
        self.refuse_with = None  # (status, error_code)

    def query(self, zcql):
        find, listing = FIND.fullmatch(zcql), LIST.fullmatch(zcql)
        assert find or listing, f"unexpected ZCQL: {zcql}"
        if find:
            return [{TABLE: {"owner_token": r["owner_token"]}} for r in self.rows if r["duty_day"] == int(find[1])]
        first, last = int(listing[1]), int(listing[2])
        rows = sorted((r for r in self.rows if first <= r["duty_day"] <= last), key=lambda r: r["duty_day"])
        return [{TABLE: {"duty_day": str(r["duty_day"]), "person_name": r["person_name"]}} for r in rows]

    def insert(self, row):
        assert set(row) == {"duty_day", "person_name", "owner_token", "created_ms"}
        with self.lock:
            if any(old["duty_day"] == row["duty_day"] for old in self.rows):
                return None
            self.rows.append(row)
        return {**{key: str(value) for key, value in row.items()}, "ROWID": "1"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        fake = self.server
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        fake.sent.append((self.path, self.headers["Authorization"]))
        if fake.refuse_with:
            status, code = fake.refuse_with
            return self._send(status, {"error_code": code, "message": "refused"})
        if self.path == "/baas/v1/project/123/query":
            return self._send(200, fake.query(body["query"]))
        if self.path == f"/baas/v1/project/123/table/{TABLE}/row":
            row = fake.insert(body[0])
            if fake.lose_answer_to_insert:
                self.close_connection = True
                return None
            if row is None:
                return self._send(409, {"error_code": "DUPLICATE_VALUE", "message": "duplicate"})
            return self._send(200, [row])
        return self._send(404, {"error_code": "NOT_FOUND", "message": self.path})

    def _send(self, status, data):
        text = json.dumps({"data": data}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)
