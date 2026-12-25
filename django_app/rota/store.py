"""The only file that talks to Catalyst."""
import datetime
import logging
import secrets
import time

import zcatalyst_sdk
from requests import RequestException
from zcatalyst_sdk.exceptions import CatalystError

log = logging.getLogger(__name__)

TABLE = "DutyDay"


class DayTaken(Exception):
    pass


class StoreError(Exception):
    pass


def open_store(request):
    # Always pass the request, so calls run with the credentials of this request.
    # `req` must be a keyword: the first argument is an app name.
    # Admin scope: people use a team code, so there is no Catalyst user whose permissions could apply.
    try:
        return Store(zcatalyst_sdk.initialize(req=request, scope="admin"))
    except CatalystError as error:
        log.error("Catalyst SDK did not start: %s", describe(error))
        raise StoreError() from error


def describe(error):
    """Text for the log. str(error) also holds `value`, which can contain tokens."""
    if isinstance(error, CatalystError):
        return f"{error.code} (status {error.status_code})"
    return type(error).__name__


def number(day):
    """25 December 2026 is 20261225. A number needs no quotes in a query."""
    return int(day.strftime("%Y%m%d"))


class Store:
    def __init__(self, app):
        self._app = app

    def claim(self, day, name):
        """The unique column duty_day decides who gets the day. No look first: two people could both see it free."""
        token = secrets.token_hex(16)
        row = {
            "duty_day": number(day),
            "person_name": name,
            "owner_token": token,
            "created_ms": int(time.time() * 1000),
        }
        try:
            self._call(lambda: self._app.datastore().table(TABLE).insert_row(row))
        except StoreError:
            # Taken, or saved although the answer got lost. The token tells which.
            saved = self._query(f"SELECT owner_token FROM {TABLE} WHERE duty_day = {number(day)} LIMIT 1")
            if not saved:
                raise
            if saved[0]["owner_token"] != token:
                raise DayTaken() from None

    def names(self, first, last):
        # One row per day at most, so 100 is plenty. A SELECT returns 300 rows at most.
        rows = self._query(
            f"SELECT duty_day, person_name FROM {TABLE} "
            f"WHERE duty_day >= {number(first)} AND duty_day <= {number(last)} ORDER BY duty_day ASC LIMIT 1, 100"
        )
        # Numbers come back from Data Store as strings.
        return {datetime.datetime.strptime(str(row["duty_day"]), "%Y%m%d").date(): row["person_name"] for row in rows}

    def _query(self, zcql):
        rows = self._call(lambda: self._app.zcql().execute_query(zcql))
        return [row[TABLE] for row in rows or []]

    def _call(self, action):
        try:
            return action()
        except (CatalystError, RequestException) as error:
            log.warning("Data Store call failed: %s", describe(error))
            raise StoreError() from error
