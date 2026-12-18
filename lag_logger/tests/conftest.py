"""Test helpers: replayed sansad.in responses, an injected clock, and the CSVs a run leaves."""

from __future__ import annotations

import copy
import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest

from lag_logger import IST, FetchError

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> Any:
    """A fresh copy of a saved response, safe to edit."""
    return copy.deepcopy(json.loads((FIXTURES / name).read_text()))


def at(text: str) -> datetime:
    """An IST time, written as 'YYYY-MM-DD HH:MM'."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST)


@dataclass
class Replay:
    """A transport that answers from saved responses.

    Each route is an endpoint path and the query parameters that pick out
    one response; a URL matches when its path ends with the route's path and
    its query holds those parameters. Unmatched URLs fail like a 404 and are
    kept, so a test can assert that no unexpected request was made.
    """

    routes: list[tuple[str, dict[str, str], Any]] = field(default_factory=list)
    requests: list[str] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)

    def on(self, path: str, body: Any, **params: str) -> Replay:
        self.routes.append((path, params, body))
        return self

    def get(self, url: str) -> bytes:
        self.requests.append(url)
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        for path, params, body in self.routes:
            if parts.path.endswith(path) and all(query.get(k) == v for k, v in params.items()):
                return json.dumps(body).encode()
        self.unmatched.append(url)
        raise FetchError("HTTP 404")


class Refusing:
    """A transport whose every request is refused, as a blocked runner would see."""

    def __init__(self) -> None:
        self.requests: list[str] = []

    def get(self, url: str) -> bytes:
        self.requests.append(url)
        raise FetchError("HTTP 403")


def rows(data_dir: Path, name: str = "observations.csv") -> list[dict[str, str]]:
    with (data_dir / name).open(newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "lag-log"
