"""The read API as uvicorn serves it: `uvicorn doge.main:app` (reads DATABASE_URL,
and DOGE_FIXED_NOW only in browser tests)."""

from __future__ import annotations

import os

from doge.api import create_app
from doge.clock import clock_from_env
from doge.db import make_engine

app = create_app(make_engine(os.environ["DATABASE_URL"]), clock_from_env(os.environ.get("DOGE_FIXED_NOW")))
