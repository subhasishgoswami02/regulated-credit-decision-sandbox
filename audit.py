"""Append-only decision audit log, written as JSON Lines.

Each decision is written once, with the policy version that produced it. That is
the whole idea: given the log and the versioned policy, any past decision can be
explained and reproduced. Nothing is ever edited in place.
"""
from __future__ import annotations

import datetime
import json
import pathlib
from typing import Any


def utcnow_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def append(record: dict[str, Any], path: str | pathlib.Path) -> None:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")


def read_all(path: str | pathlib.Path) -> list[dict[str, Any]]:
    path = pathlib.Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
