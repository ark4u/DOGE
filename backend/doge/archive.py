"""The raw archive: every sansad.in response, saved as it came, before it is read."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Engine, insert

from doge.db import raw_response
from doge.sansad import Response


class RawArchive:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def save(self, response: Response, fetched_at: datetime) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                insert(raw_response).values(
                    url=response.url, fetched_at=fetched_at, status=response.status, body=response.body
                )
            )
