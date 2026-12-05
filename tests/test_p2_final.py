"""Counterexamples for checkpoint display and Seoul time on a UTC server."""

import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from streamlit.delta_generator import DeltaGenerator

from modules import scan_guard
from test_app_flow import _assert_clean_completion, _open, _start


def _capture_captions(monkeypatch):
    observed = []
    caption = DeltaGenerator.caption

    def capture(self, body, *args, **kwargs):
        observed.append(str(body))
        return caption(self, body, *args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "caption", capture)
    return observed


def test_failed_checkpoint_never_displays_unsaved_rows(monkeypatch, fake_market, app_path):
    fake_market.tickers = fake_market.tickers[:12]
    captions = _capture_captions(monkeypatch)
    commit = scan_guard.commit
    rejected = []

    def reject_second_checkpoint(state, token, updates):
        if len(updates.get("processed_tickers", ())) == 10:
            rejected.append(10)
            return False
        return commit(state, token, updates)

    monkeypatch.setattr(scan_guard, "commit", reject_second_checkpoint)
    at = _start(_open(app_path))

    assert rejected == [10]
    assert len(at.session_state["processed_tickers"]) == 5
    assert "9 / 12건" in captions
    saved = [caption for caption in captions if caption.startswith("중간 저장 완료")]
    assert "중간 저장 완료: 5 / 12건 (5종목 단위)" in saved
    assert set(saved) <= {
        "중간 저장 완료: 0 / 12건 (5종목 단위)",
        "중간 저장 완료: 5 / 12건 (5종목 단위)",
    }, saved
    assert not at.exception


def test_progress_timestamp_is_kst_on_utc_server(monkeypatch, fake_market, app_path):
    fake_market.tickers = fake_market.tickers[:3]
    utc = datetime(2026, 12, 5, 16, 23, 45, tzinfo=timezone.utc)
    clock = SimpleNamespace(time=lambda: utc.timestamp(), perf_counter=time.perf_counter, sleep=time.sleep)
    monkeypatch.setitem(sys.modules, "test_utc_clock", SimpleNamespace(clock=clock))
    app = Path(app_path)
    app.write_text(app.read_text().replace("import time\n", "from test_utc_clock import clock as time\n", 1))
    captions = _capture_captions(monkeypatch)

    try:
        with monkeypatch.context() as env:
            env.setenv("TZ", "UTC")
            time.tzset()
            assert datetime.fromtimestamp(utc.timestamp()).hour == 16
            at = _start(_open(app_path))
    finally:
        time.tzset()

    _assert_clean_completion(at, 3)
    timestamps = [caption for caption in captions if "마지막 갱신" in caption]
    assert timestamps
    assert all("01:23:45 KST (Asia/Seoul)" in caption for caption in timestamps), timestamps
