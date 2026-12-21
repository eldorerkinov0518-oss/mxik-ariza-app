"""The application log shared through the mxik bayan site's database.

Each sent application is written to mxikApps/<barcode> in the site's shared
database, with the person's own sign-in. The site's Asl Belgisi page shows it,
and every copy of the program reads it, so a second application for the same
barcode is not sent from another computer. The local journal stays the safety
net when the site cannot be reached.
"""

import base64
import json
import re
from collections.abc import Callable
from datetime import datetime

import requests

from .i18n import tr

DB_URL = "https://bayan-chat-1b132-default-rtdb.europe-west1.firebasedatabase.app"
NODE = "mxikApps"
CHECKS = "mxikCheck"  # the latest Tasnif answer per barcode: {"state": "yes" | "no", "code", "at"}


class SharedError(Exception):
    """The shared log could not be read or written; the message is shown to the user."""


def uid_of(id_token: str) -> str:
    """The signed-in person's id, read from the token itself (no network call)."""
    try:
        part = id_token.split(".")[1]
        data = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return str(data.get("user_id") or data.get("sub") or "")
    except (IndexError, ValueError):
        return ""


def _said(resp) -> str:
    """The database's own short reason («Permission denied»), so a screenshot shows what failed."""
    try:
        body = resp.json()
        return str(body.get("error", ""))[:120] if isinstance(body, dict) else ""
    except (ValueError, AttributeError):
        return ""


class SharedLog:
    def __init__(self, token: Callable[[], str], db_url: str = DB_URL, session=None, timeout: float = 20):
        self.token, self.db_url, self.http, self.timeout = token, db_url.rstrip("/"), session or requests, timeout

    def _call(self, method: str, path: str, body=None):
        url = f"{self.db_url}/{path}.json"
        try:
            resp = self.http.request(
                method,
                url,
                params={"auth": self.token()},
                data=None if body is None else json.dumps(body),
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            raise SharedError(tr("Sayt bazasiga ulanib bo'lmadi: {error}", error=e)) from None
        if resp.status_code in (401, 403):
            raise SharedError(
                tr("Sayt bazasi arizalar ro'yxatiga ruxsat bermadi. Admin bazaga qoida qo'shishi kerak.")
                + f" ({method} {path}: {resp.status_code} {_said(resp)})"
            )
        try:
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as e:
            raise SharedError(tr("Sayt bazasiga ulanib bo'lmadi: {error}", error=e)) from None

    @staticmethod
    def _key(gtin: str) -> str:
        if not re.fullmatch(r"\d{8,14}", gtin or ""):
            raise SharedError(tr("Shtrix-kod noto'g'ri: {gtin}", gtin=gtin))
        return gtin

    def all(self) -> dict[str, dict]:
        data = self._call("GET", NODE)
        return {k: v for k, v in (data or {}).items() if isinstance(v, dict)} if isinstance(data, dict) else {}

    def one(self, gtin: str) -> dict | None:
        data = self._call("GET", f"{NODE}/{self._key(gtin)}")
        return data if isinstance(data, dict) else None

    def mark_sent(self, gtin: str, name: str, ru_number: str, by: str = "") -> None:
        record = {
            "gtin": gtin,
            "name": name,
            "ruNo": ru_number,
            "sentAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "by": by,
        }
        self._call("PATCH", f"{NODE}/{self._key(gtin)}", record)

    def mark_rejected(self, gtin: str, reason: str) -> None:
        """Tasnif refused the application: clear sentAt so any computer may send it again."""
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        self._call("PATCH", f"{NODE}/{self._key(gtin)}", {"sentAt": None, "rejectedAt": stamp, "reason": reason})

    def put_checks(self, answers: dict[str, str | None]) -> None:
        """Save Tasnif answers so the site shows the same «no code» list in every browser."""
        if not answers:
            return
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        body = {self._key(g): {"state": "yes" if c else "no", "code": c or "", "at": stamp} for g, c in answers.items()}
        self._call("PATCH", CHECKS, body)

    def mark_code(self, gtin: str, code: str) -> None:
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        self._call("PATCH", f"{NODE}/{self._key(gtin)}", {"code": code, "codeAt": stamp})
