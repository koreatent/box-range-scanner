from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest

import box_range_scanner as scanner
from modules import krx_api, scan_observation
from test_app_flow import FULL, _assert_clean_completion, _interrupt_once_at, _open, _resume_button, _start
from test_full_score_storage import _chart_data, _chart_picker, _fixed_market


def _range(at, bounds):
    at.sidebar.slider(key="_w_score_range").set_value(bounds).run()
    assert not at.exception
    assert at.session_state["ui_score_range"] == bounds


def test_single_slider_edits_and_mode_roundtrip_survive_clear(fake_market, app_path):
    at = _open(app_path)
    fast = at.sidebar.radio[0].options[0]
    for bounds in [(60, 80), (55, 80), (55, 85), (50, 85)]:
        _range(at, bounds)
    at.sidebar.radio[0].set_value(fast).run()
    at.sidebar.radio[0].set_value(FULL).run()
    assert at.sidebar.slider(key="_w_score_range").value == (50, 85)
    _interrupt_once_at(fake_market, 7)
    _start(at)
    _range(at, (60, 90))
    next(button for button in at.button if "중간 결과 비우기" in button.label).click().run()
    assert at.sidebar.slider(key="_w_score_range").value == (60, 90)
    assert at.session_state["ui_score_range"] == (60, 90)
    assert not at.session_state["partial_results"]


def test_start_range_and_judgment_survive_view_changes_and_resume(monkeypatch, fake_market, app_path):
    fake_market.tickers = fake_market.tickers[:16]
    _interrupt_once_at(fake_market, 7)
    sources = iter(["KRX_API", "CACHE"])
    monkeypatch.setattr(scanner, "get_price_source_for_scan", lambda *a, **k: {
        "source": next(sources), "fetch_fn": fake_market.fetch,
    })
    at = _open(app_path)
    _range(at, (60, 80))
    _start(at)
    ss = at.session_state
    context = dict(scan_id=ss["scan_id"], scan_market=ss["scan_market"], scan_days=ss["scan_days"])
    judgment = {
        "종목코드": "000001", "종목명": "종목000001", "점수": 65, "판단": "애매",
        "시장": ss["scan_market"], "analysis_days": ss["scan_days"],
        "score_min": 60, "score_max": 80, "scan_date": ss["scan_date"],
    }
    ss["validation_log"] = [judgment]
    _range(at, (55, 80))
    assert ss["scan_stalled"] and _resume_button(at)
    assert any("현재 조회 범위" in el.value and "시작 시 보기 범위" in el.value for el in at.caption)
    _resume_button(at).click().run()
    _assert_clean_completion(at, 16)
    assert ss["scan_transition"] == "resume"
    assert ss["scan_chunk_finished"] is True
    assert ss["scan_chunk_sources"] == {1: ("KRX_API", "CACHE")}
    assert (ss["scan_score_min"], ss["scan_score_max"]) == (60, 80)
    assert ss["ui_score_range"] == (55, 80)
    assert all(ss[key] == value for key, value in context.items())
    assert ss["validation_log"] == [judgment]


def test_auto_transition_mixed_sources_and_final_checkpoint(monkeypatch, fake_market, app_path):
    fake_market.tickers = fake_market.tickers[:104]
    sources = iter(["KRX_API", "CACHE"])
    monkeypatch.setattr(scanner, "get_price_source_for_scan", lambda *a, **k: {
        "source": next(sources), "fetch_fn": fake_market.fetch,
    })
    at = _open(app_path)
    _start(at)
    _assert_clean_completion(at, 104)
    assert at.session_state["scan_transition"] == "auto"
    assert at.session_state["scan_chunk_sources"] == {1: ("KRX_API",), 2: ("CACHE",)}
    assert any(metric.label == "가격 소스" and metric.value == "혼합" for metric in at.metric)
    assert any("중간 저장 완료 104 / 104" in el.value for el in at.caption)
    assert not any("직전 구간" in el.value or "첫 종목의 시세" in el.value for el in at.caption)
    assert fake_market.calls == 104


def test_chart_selection_uses_code_and_clears_without_reselecting(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [65, 75])
    calls = []
    monkeypatch.setattr(krx_api, "fetch_krx_price_history", lambda code, *a, **k: calls.append(code) or _chart_data())
    at = _open(app_path)
    _range(at, (60, 80))
    _start(at)
    picker = _chart_picker(at)
    assert any(label.startswith("000001 · ") for label in picker.options)
    picker.select("000001").run()
    assert calls == ["000001"]
    _range(at, (55, 80))
    assert _chart_picker(at).value == "000001"
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[0]).run()
    at.sidebar.radio[0].set_value(FULL).run()
    assert _chart_picker(at).value == "000001"
    assert calls == ["000001"]
    _range(at, (70, 80))
    assert not _chart_picker(at).value
    assert any("차트 선택을 해제" in el.value for el in at.caption)
    _range(at, (55, 80))
    assert not _chart_picker(at).value
    assert calls == ["000001"]
    assert fake_market.calls == 2
    _chart_picker(at).select("000001").run()
    _range(at, (90, 95))
    assert at.session_state["chart_selection"] is None
    _range(at, (55, 80))
    assert not _chart_picker(at).value
    _chart_picker(at).select("000001").run()
    old_scan_id = at.session_state["scan_id"]
    _start(at)
    assert at.session_state["scan_id"] != old_scan_id
    assert not _chart_picker(at).value


def test_krx_observation_counts_requests_without_changing_cache(monkeypatch):
    calls = []
    logs = []
    monkeypatch.setattr(scan_observation._logger, "info", lambda fmt, *args: logs.append(fmt % args))
    monkeypatch.setattr(krx_api, "_DAILY_TRADE_CACHE", {})
    monkeypatch.setattr(krx_api, "_get_api_key", lambda market: "test-secret")
    def get(url, *, params, headers, timeout):
        date = params["basDd"]
        calls.append(date)
        if date == "20261202":
            raise TimeoutError("test-secret")
        rows = [{"ISU_CD": "1"}] if date == "20261203" else []
        return SimpleNamespace(status_code=200, json=lambda: {"OutBlock_1": rows})
    monkeypatch.setattr(krx_api.requests, "get", get)

    def run():
        assert not krx_api._fetch_krx_daily_trade_cached("20261203", "KOSPI").empty
        assert not krx_api._fetch_krx_daily_trade_cached("20261203", "KOSPI").empty
        assert krx_api._fetch_krx_daily_trade_cached("20261204", "KOSPI").empty
        for _ in range(2):
            with pytest.raises(TimeoutError):
                krx_api._fetch_krx_daily_trade_cached("20261202", "KOSPI")

    run()
    expected = calls.copy()
    calls.clear()
    krx_api._DAILY_TRADE_CACHE.clear()
    with scan_observation.observe("test-scan", "KOSPI", 1, "start", "price_probe", lambda: (0, 0), krx_api.daily_trade_cache_size):
        run()
    assert calls == expected == ["20261203", "20261204", "20261202", "20261202"]
    assert len(logs) == 1
    assert "logical=5 cache_hits=1 network=4" in logs[0]
    assert "'20261202': 2" in logs[0] and "'20261204': 1" in logs[0]
    assert "test-secret" not in logs[0]
    assert "shared_cache_entries=2" in logs[0]


def test_krx_counters_are_isolated_between_concurrent_scans(monkeypatch):
    logs = []
    barrier = Barrier(2)
    monkeypatch.setattr(scan_observation._logger, "info", lambda fmt, *args: logs.append(fmt % args))

    def run(scan_id, request_count):
        with scan_observation.observe(scan_id, "KOSPI", 1, "auto", "analysis", lambda: (5, 5), lambda: 10):
            barrier.wait(timeout=5)
            for _ in range(request_count):
                with scan_observation.network_request("20261203") as outcome:
                    outcome.update(kind="success", status=200)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(run, "scan-a", 1)
        second = executor.submit(run, "scan-b", 3)
        first.result()
        second.result()
    by_scan = {line.split()[1]: line for line in logs}
    assert "network=1" in by_scan["scan_id=scan-a"]
    assert "network=3" in by_scan["scan_id=scan-b"]
