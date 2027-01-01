from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path


class DedupStore:
    def __init__(self, path: str, ttl_seconds: int = 900):
        self.path = Path(path)
        self.ttl = ttl_seconds

    def seen_recently(self, key: str) -> bool:
        data = self._load()
        now = time.time()
        data = {k: v for k, v in data.items() if now - v < self.ttl}
        return key in data

    def mark(self, key: str) -> None:
        data = self._load()
        now = time.time()
        data = {k: v for k, v in data.items() if now - v < self.ttl}
        data[key] = now
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)

    def _load(self) -> dict[str, float]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(k): float(v) for k, v in raw.items()}
        except Exception:
            return {}


def opportunity_key(opp) -> str:
    legs = "|".join(f"{q.bookmaker}:{q.outcome}:{q.odds}" for q in opp.quotes)
    raw = f"{opp.sport}|{opp.league}|{opp.home}|{opp.away}|{opp.market}|{opp.line}|{opp.starts_at.isoformat()}|{legs}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
