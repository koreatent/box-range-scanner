from copy import deepcopy
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest
import requests
from streamlit.testing.v1 import AppTest

import box_range_scanner as scanner
from modules import fast_scan, krx_api, scan_guard
from test_app_flow import _assert_clean_completion, _interrupt_once_at, _open, _resume_button, _start
from test_full_score_storage import _fixed_market


FETCH_DAILY_TRADE = krx_api.fetch_krx_daily_trade


def rows(first, count, day=None):
    return [
        dict(ISU_CD=f"{first + i:06d}", ISU_NM=f"종목 {i}", ACC_TRDVOL="1,000",
             **({"BAS_DD": day} if day else {}))
        for i in range(count)
    ]


def mock_api(monkeypatch, response):
    calls = []

    def get(url, *, params, **kwargs):
        market = "KOSDAQ" if "ksq_" in url else "KOSPI"
        day = params["basDd"]
        calls.append((market, day))
        status, payload = response(market, day)
        if isinstance(payload, Exception):
            def invalid_json():
                raise payload
            return SimpleNamespace(status_code=status, json=invalid_json, text="secret")
        return SimpleNamespace(status_code=status, json=lambda: payload, text="secret")

    monkeypatch.setattr(krx_api, "_load_env", lambda: None)
    monkeypatch.setenv("KRX_API_KEY", "mock")
    monkeypatch.setattr(krx_api.requests, "get", get)
    return calls


@pytest.mark.parametrize(("market", "count", "expected"), [
    ("KOSPI", 50, {"KOSPI": 50}), ("KOSDAQ", 50, {"KOSDAQ": 50}),
    ("ALL", 50, {"KOSPI": 25, "KOSDAQ": 25}),
    ("ALL", 15, {"KOSPI": 8, "KOSDAQ": 7}),
    ("ALL", 55, {"KOSPI": 28, "KOSDAQ": 27}),
    ("ALL", 95, {"KOSPI": 48, "KOSDAQ": 47}),
])
def test_allocations(monkeypatch, market, count, expected):
    calls = mock_api(monkeypatch, lambda name, day: (200, {"OutBlock_1": rows(1 if name == "KOSPI" else 1000, 60)}))
    result = fast_scan.load_fast_scan_universe(market, count)
    assert result.requested == result.actual == expected
    assert len(set(result.tickers)) == count
    assert [market for market, _ in calls] == list(expected)


def test_rank_valid_codes_and_no_cross_market_fill(monkeypatch):
    def response(market, day):
        if market == "KOSDAQ":
            return 200, {"OutBlock_1": rows(1000, 7)}
        data = rows(1, 50)
        data += [
            dict(ISU_CD="000050", ACC_TRDVOL="9,999"),
            dict(ISU_CD="bad", ACC_TRDVOL="99,999"),
            dict(ISU_CD="000001", ACC_TRDVOL="-"),
            dict(ISU_CD="0005A0", ACC_TRDVOL="10,000"),
        ]
        return 200, {"OutBlock_1": list(reversed(data))}
    mock_api(monkeypatch, response)
    result = fast_scan.load_fast_scan_universe("ALL", 50)
    assert result.actual == {"KOSPI": 25, "KOSDAQ": 7}
    assert result.tickers[:5] == ["0005A0", "000050", "000001", "000002", "000003"]
    assert len(set(result.tickers)) == 32


def test_kst_boundary_and_empty_retry(monkeypatch):
    real_datetime = datetime

    class Clock(real_datetime):
        @classmethod
        def now(cls, tz):
            from datetime import UTC
            return real_datetime(2026, 12, 6, 16, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(fast_scan, "datetime", Clock)
    calls = mock_api(monkeypatch, lambda _market, day: (
        200, {"OutBlock_1": rows(1, 3, day) if day == "20261204" else []}
    ))
    result = fast_scan.load_fast_scan_universe("KOSPI", 50)
    assert result.bas_dd == "20261204"
    assert [day for _, day in calls] == ["20261206", "20261205", "20261204"]


@pytest.mark.parametrize(("status", "payload", "message", "attempts"), [
    (200, {"OutBlock_1": []}, "최근 거래일 데이터 없음", 11),
    (200, {}, "KRX 데이터 조회 오류", 1),
    (200, {"OutBlock_1": {}}, "KRX 데이터 조회 오류", 1),
    (200, {"OutBlock_1": [None]}, "KRX 데이터 조회 오류", 1),
    (200, {"OutBlock_1": [{"ISU_CD": "000001"}]}, "KRX 데이터 조회 오류", 1),
    (200, {"OutBlock_1": [{"ISU_CD": "000001", "ACC_TRDVOL": "-"}]}, "KRX 데이터 조회 오류", 1),
    (401, ValueError("secret"), "KRX API 인증 오류", 1),
    (200, {"respCode": "401"}, "KRX API 인증 오류", 1),
    (403, {}, "KRX 데이터 조회 오류", 1),
    (200, ValueError("secret"), "KRX 데이터 조회 오류", 1),
])
def test_error_classification(monkeypatch, status, payload, message, attempts):
    calls = mock_api(monkeypatch, lambda _market, _day: (status, payload))
    with pytest.raises(fast_scan.FastScanLookupError, match=message) as failure:
        fast_scan.load_fast_scan_universe("KOSDAQ", 50)
    assert "secret" not in str(failure.value)
    assert len(calls) == attempts


def test_missing_key_and_transport(monkeypatch):
    mock_api(monkeypatch, lambda *_: pytest.fail("unconfigured request reached transport"))
    for name in ("KRX_API_KEY", "KRX_API_KEY_KOSPI"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(fast_scan.FastScanLookupError, match="KRX API 설정 오류"):
        fast_scan.load_fast_scan_universe("KOSPI", 50)
    monkeypatch.setenv("KRX_API_KEY", "mock")

    def timeout(*a, **kw):
        raise requests.Timeout("secret")

    monkeypatch.setattr(krx_api.requests, "get", timeout)
    with pytest.raises(fast_scan.FastScanLookupError, match="KRX 데이터 조회 오류"):
        fast_scan.load_fast_scan_universe("KOSPI", 50)


def test_strict_mode_does_not_change_legacy_empty_retry(monkeypatch):
    calls = mock_api(monkeypatch, lambda _market, _day: (200, {}))
    assert krx_api.fetch_krx_daily_trade("20261207", max_retry_days=1, verbose=False).empty
    assert len(calls) == 2


def button(at, label):
    return next(item for item in at.button if label in item.label)


def fast_mode(at):
    return at.sidebar.radio[0].set_value("⚡ 빠른 스캔 (후보군)").run()


def start_fast(at):
    return button(at, "⚡ ").click().run()


def mock_universe(monkeypatch, scan_ids, scenario="success"):
    def lookup(market, count):
        if scenario != "success":
            raise fast_scan.FastScanLookupError(scenario)
        return fast_scan.FastScanUniverse(
            scan_ids, dict.fromkeys(scan_ids, "종목"), {market: count}, {market: len(scan_ids)}, "20261204",
        )
    monkeypatch.setattr(fast_scan, "load_fast_scan_universe", lookup)


def test_fast_completion_and_context(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [60, 70, 80], missing={"000003"})
    at = _start(_open(app_path))
    full_id = at.session_state["scan_id"]
    mock_universe(monkeypatch, fake_market.tickers)
    start_fast(fast_mode(at))
    ss = at.session_state
    assert not at.exception
    assert ss["scan_id"] != full_id and ss["scan_progress"] == 3
    assert ss["scan_processed"] == 2 and ss["scan_fail"] == 1
    assert any(metric.label == "분석 진행" and metric.value == "3 / 3" for metric in at.metric)
    assert not any(metric.label in {"현재 묶음", "박스권 후보"} for metric in at.metric)
    assert not any("100%" in item.value for item in at.success)
    first_id = ss["scan_id"]
    at.sidebar.selectbox[0].set_value("KOSDAQ").run()
    assert ss["scan_market"] == "KOSPI" and ss["fast_scan_universe"].bas_dd == "20261204"
    start_fast(at)
    assert ss["scan_id"] != first_id and ss["scan_market"] == "KOSDAQ"
    assert not at.exception


def test_fast_zero_normal(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [60], missing={"000001"})
    mock_universe(monkeypatch, fake_market.tickers)
    at = start_fast(AppTest.from_file(app_path).run())
    assert not at.exception
    assert at.session_state["scan_progress"] == 1 and at.session_state["scan_processed"] == 0
    assert any("정상 분석 0건" in w.value for w in at.warning)
    assert not at.dataframe
    assert not any("차트 볼 종목" in item.label for item in at.selectbox)


def test_interrupted_scan_confirm_cancel_change_fail_and_resume(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [60] * 12)
    _interrupt_once_at(fake_market, 7)
    at = _start(_open(app_path))
    ss = at.session_state
    scan_id = ss["scan_id"]
    saved = list(ss["processed_tickers"])
    partial = list(ss["partial_results"])
    fake_market.on_call = None
    fast_mode(at)
    mock_universe(monkeypatch, fake_market.tickers, "KOSPI · KRX 데이터 조회 오류")
    before = fake_market.calls
    start_fast(at)
    assert fake_market.calls == before
    button(at, "취소 (").click().run()
    assert ss["scan_id"] == scan_id and ss["partial_results"] == partial
    start_fast(at)
    at.sidebar.slider[0].set_value(55).run()
    assert not any("기존 기록 지우고" in item.label for item in at.button)
    start_fast(at)
    button(at, "기존 기록 지우고").click().run()
    assert any("KRX 데이터 조회 오류" in x.value for x in at.error)
    assert not any("기존 기록 지우고" in item.label for item in at.button)
    assert ss["scan_id"] == scan_id and ss["processed_tickers"] == saved and ss["partial_results"] == partial
    assert fake_market.calls == before
    _resume_button(at).click().run()
    assert at.session_state["scan_id"] == scan_id
    at.sidebar.radio[0].set_value("🔍 전체 스캔 (전종목)").run()
    _assert_clean_completion(at, 12)


def test_all_dates_mismatch_does_not_reset_or_analyze(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [60] * 12)
    _interrupt_once_at(fake_market, 7)
    at = _start(_open(app_path))
    fake_market.on_call = None
    at.sidebar.selectbox[0].set_value("ALL").run()
    fast_mode(at)
    monkeypatch.setattr(krx_api, "fetch_krx_daily_trade", FETCH_DAILY_TRADE)
    calls = mock_api(monkeypatch, lambda market, day: (
        200, {"OutBlock_1": rows(1, 3, "20261204" if market == "KOSPI" else "20261203")}
    ))
    ss = at.session_state
    before = fake_market.calls
    saved = list(ss["processed_tickers"])
    scan_id = ss["scan_id"]
    start_fast(at)
    button(at, "기존 기록 지우고").click().run()
    assert ss["scan_id"] == scan_id and ss["processed_tickers"] == saved
    assert fake_market.calls == before
    assert [market for market, _ in calls] == ["KOSPI", "KOSDAQ"]
    assert any("KOSPI 2026-12-04 / KOSDAQ 2026-12-03" in item.value for item in at.error)
    assert _resume_button(at)


def test_confirm_success_consumed_and_reset_once(monkeypatch, fake_market, app_path):
    _fixed_market(monkeypatch, fake_market, [60] * 12)
    _interrupt_once_at(fake_market, 7)
    source = Path(app_path)
    source.write_text(source.read_text().replace(
        "def _reset_scan_state_for_new_scan():",
        'def _reset_scan_state_for_new_scan():\n'
        '    st.session_state["_test_resets"] = st.session_state.get("_test_resets", 0) + 1',
    ))
    at = _start(_open(app_path))
    fake_market.on_call = None
    ss = at.session_state
    before = fake_market.calls
    old_id = ss["scan_id"]
    mock_universe(monkeypatch, fake_market.tickers[:3])
    fast_mode(at)
    start_fast(at)
    assert ss["_test_resets"] == 1
    button(at, "기존 기록 지우고").click().run()
    assert ss["_test_resets"] == 2 and ss["scan_id"] != old_id
    assert fake_market.calls == before + 3 and not _resume_button(at)
    at.run()
    assert ss["_test_resets"] == 2 and fake_market.calls == before + 3
    assert not any("기존 기록 지우고" in item.label for item in at.button)


def test_all_partial_failure_does_not_start_engine(monkeypatch, fake_market, app_path):
    monkeypatch.setattr(krx_api, "fetch_krx_daily_trade", FETCH_DAILY_TRADE)
    calls = mock_api(monkeypatch, lambda market, day: (
        (200, {"OutBlock_1": rows(1, 3)}) if market == "KOSPI" else (500, {})
    ))
    at = AppTest.from_file(app_path).run()
    at.sidebar.selectbox[0].set_value("ALL").run()
    start_fast(at)
    assert any("KOSDAQ · KRX 데이터 조회 오류" in item.value for item in at.error)
    assert fake_market.calls == 0 and "scan_id" not in at.session_state
    assert [market for market, _ in calls] == ["KOSPI", "KOSDAQ"]


def test_failed_lookup_consumes_confirmation_and_retry_requires_fresh_confirmation(
    monkeypatch, fake_market, app_path
):
    _fixed_market(monkeypatch, fake_market, [60] * 12)
    _interrupt_once_at(fake_market, 7)
    at = _start(_open(app_path))
    fake_market.on_call = None
    lookup = Mock(side_effect=fast_scan.FastScanLookupError("KOSPI · KRX 데이터 조회 오류"))
    monkeypatch.setattr(fast_scan, "load_fast_scan_universe", lookup)
    confirm_label = "기존 기록 지우고"
    fast_mode(at)
    start_fast(at)
    lookup.assert_not_called()

    button(at, confirm_label).click().run()
    lookup.assert_called_once_with("KOSPI", 50)
    assert any("KRX 데이터 조회 오류" in item.value for item in at.error)
    assert "_pending_fast_request" not in at.session_state

    at.run()
    lookup.assert_called_once()
    assert not any(confirm_label in item.label for item in at.button)
    start_fast(at)
    lookup.assert_called_once()
    button(at, confirm_label).click().run()
    assert lookup.call_count == 2
    assert "_pending_fast_request" not in at.session_state


def test_fast_busy_blocks_pending_confirmation_and_preserves_checkpoint(
    monkeypatch, fake_market, app_path
):
    _fixed_market(monkeypatch, fake_market, [60] * 12)
    _interrupt_once_at(fake_market, 7)
    at = _start(_open(app_path))
    fake_market.on_call = None
    fast_mode(at)
    start_fast(at)

    ss = at.session_state
    checkpoint_keys = (
        "scan_id", "scan_mode", "scan_market", "scan_result_schema", "scan_exec_token",
        "scan_total", "scan_progress", "scan_interrupted", "scan_stalled",
        "current_chunk_index", "processed_tickers", "partial_results",
    )
    checkpoint = deepcopy({key: ss[key] for key in checkpoint_keys})
    mock_universe(monkeypatch, fake_market.tickers[:3])
    lookup = Mock(wraps=fast_scan.load_fast_scan_universe)
    engine = Mock(wraps=scanner.run_scan)
    invalidate = Mock(wraps=scan_guard.invalidate)
    monkeypatch.setattr(fast_scan, "load_fast_scan_universe", lookup)
    monkeypatch.setattr(scanner, "run_scan", engine)
    monkeypatch.setattr(scan_guard, "invalidate", invalidate)

    # Queue requests from the previous render, before the busy run disables them.
    button(at, "빠른 스캔 시작").click()
    button(at, "기존 기록 지우고").click()
    ss["_fast_scan_busy"] = True
    at.run()
    lookup.assert_not_called()
    engine.assert_not_called()
    invalidate.assert_not_called()
    assert not at.exception
    assert button(at, "빠른 스캔 시작").disabled
    assert "_pending_fast_request" not in ss
    assert checkpoint == {key: ss[key] for key in checkpoint_keys}
    assert _resume_button(at)
