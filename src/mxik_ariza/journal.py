"""Local log of sent applications and received codes (one JSON object per line).

The journal is what stops a second application for the same barcode, so every
write is flushed to disk before the program moves on.
"""

import json
import os
import threading
from datetime import datetime
from pathlib import Path

SENT = "sent"
CODE = "code"
REJECTED = "rejected"  # Tasnif refused the application; the barcode may be sent again


class Journal:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue  # a half-written last line after a crash; the rest stays usable
        return out

    def _add(self, record: dict, at: str = "") -> None:
        record = {"at": at or datetime.now().isoformat(timespec="seconds"), **record}
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())

    def add_sent(self, gtin: str, name: str, ru_number: str, at: str = "", source: str = "") -> None:
        record = {"event": SENT, "gtin": gtin, "name": name, "ru_number": ru_number}
        if source:
            record["source"] = source  # "site": sent from another computer, learned from the shared log
        self._add(record, at)

    def add_code(self, gtin: str, name: str, code: str) -> None:
        if self.codes().get(gtin) != code:
            self._add({"event": CODE, "gtin": gtin, "name": name, "code": code})

    def add_rejected(self, gtin: str, name: str, reason: str) -> None:
        self._add({"event": REJECTED, "gtin": gtin, "name": name, "reason": reason})

    def _latest(self) -> dict[str, dict]:
        """Barcode -> its latest 'sent' or 'rejected' record."""
        out: dict[str, dict] = {}
        for e in self.entries():
            if e.get("event") in (SENT, REJECTED) and e.get("gtin"):
                out[e["gtin"]] = e
        return out

    def sent(self) -> dict[str, dict]:
        """Barcode -> the latest 'sent' record, unless Tasnif refused that application since."""
        return {g: e for g, e in self._latest().items() if e["event"] == SENT}

    def rejections(self) -> dict[str, dict]:
        """Barcode -> the 'rejected' record, while no new application has been sent for it."""
        return {g: e for g, e in self._latest().items() if e["event"] == REJECTED}

    def codes(self) -> dict[str, str]:
        """Barcode -> received MXIK code."""
        return {
            e["gtin"]: e["code"] for e in self.entries() if e.get("event") == CODE and e.get("gtin") and e.get("code")
        }
