"""Requests are gentle: sequential, few per run, waiting between them, and naming the project."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from conftest import CONFIG, at, sitting_22_dec

from lag_logger import FetchError, HttpTransport, run_once


def test_a_sitting_day_run_makes_at_most_ten_requests_one_at_a_time_with_a_wait_between(data_dir: Path) -> None:
    sansad = sitting_22_dec(slices=2, answered={360})
    events: list[str] = []
    replay_get = sansad.get

    def get(url: str) -> bytes:
        events.append("request")
        return replay_get(url)

    sansad.get = get  # type: ignore[method-assign]
    run_once(
        sansad,
        lambda: at("2026-12-22 13:15"),
        data_dir,
        config=replace(CONFIG, delay_seconds=2.0),
        sleep=lambda seconds: events.append(f"wait {seconds}s"),
    )

    assert sansad.unmatched == []
    assert 0 < len(sansad.requests) <= 10
    assert events == ["request"] + ["wait 2.0s", "request"] * (len(sansad.requests) - 1)


class Recorder(BaseHTTPRequestHandler):
    user_agents: list[str] = []

    def do_GET(self) -> None:
        Recorder.user_agents.append(self.headers["User-Agent"])
        self.send_response(403 if self.path == "/refused" else 200)
        if self.path == "/cut-off":  # promises more than it sends, then closes
            self.send_header("Content-Length", "100")
        self.end_headers()
        self.wfile.write(b"[]")

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def local_server() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_the_real_transport_names_the_project_and_reports_a_refusal_or_a_cut_off_answer(local_server: str) -> None:
    transport = HttpTransport(timeout_seconds=5)

    assert transport.get(f"{local_server}/api") == b"[]"
    with pytest.raises(FetchError, match="HTTP 403"):
        transport.get(f"{local_server}/refused")
    with pytest.raises(FetchError, match="no answer"):
        transport.get(f"{local_server}/cut-off")

    assert len(Recorder.user_agents) == 3
    assert all("DOGE" in ua and "https://github.com/ark4u/DOGE" in ua for ua in Recorder.user_agents)
