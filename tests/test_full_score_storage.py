import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

import box_range_scanner as scanner
import modules.krx_api as krx_api
from test_app_flow import _assert_clean_completion, _interrupt_once_at, _open, _resume_button, _start


ERROR = scanner.METRIC_ERROR_COLUMN


def _candidate_table(at):
    return next(table.value for table in at.dataframe if "종목코드" in table.value.columns)


def _chart_picker(at):
    return next(select for select in at.selectbox if select.label == "차트 볼 종목 선택")


def _view(at, bounds):
    at.sidebar.slider[0].set_value(bounds).run()
    if at.session_state["ui_score_range"] != bounds:
        # UI-07 can discard an edit while the implicit widget ID changes.
        at.sidebar.slider[0].set_value(bounds).run()
    assert at.session_state["ui_score_range"] == bounds
    assert not at.exception
    return next(metric.value for metric in at.metric if metric.label == "박스권 후보")


def _fixed_market(monkeypatch, market, scores, bad_volume=(), missing=()):
    market.tickers = [f"{i:06d}" for i in range(1, len(scores) + 1)]
    dates = set()

    def fetch(ticker, start, end):
        market.calls += 1
        dates.add((start, end))
        if market.on_call:
            market.on_call(market.calls)
        if ticker in missing:
            return None
        score = scores[int(ticker) - 1]
        volume = None if ticker in bad_volume else int(ticker) + 100
        return pd.DataFrame({"종가": [score], "고가": [score], "저가": [score], "거래량": [volume]})

    monkeypatch.setattr(market, "fetch", fetch)
    monkeypatch.setattr(scanner, "analyze_box", lambda df: (int(df["종가"].iat[0]), "고정 이유"))
    monkeypatch.setattr(scanner, "get_breakout_signal", lambda df: "○ 중립")
    return dates


def test_range_expansion_matches_fresh_scan_without_price_requests(monkeypatch, fake_market, app_path):
    scores = [55] * 127 + [60] * 103 + [75] * 111 + [80] * 7 + [0, 100] + [45] * 585
    _fixed_market(monkeypatch, fake_market, scores)
    chart_calls = []
    def chart(*args, **kwargs):
        chart_calls.append(args)
        return _chart_data()

    monkeypatch.setattr(krx_api, "fetch_krx_price_history", chart)
    if scanner._KRX_AVAILABLE:
        monkeypatch.setattr(scanner.krx_stock, "get_market_ohlcv_by_date", lambda *a, **kw: None)
    at = _open(app_path)
    at.sidebar.slider[0].set_value((60, 80)).run()
    _start(at)
    _assert_clean_completion(at, 935)
    assert fake_market.calls == 935
    assert len(_candidate_table(at)) == 221
    stored = at.session_state["result"].sort_values("종목코드").reset_index(drop=True)
    assert len(stored) == len(at.session_state["partial_results"]) == 935
    assert {0, 100}.issubset(stored["점수"])
    picker = _chart_picker(at)
    assert len(picker.options) == 222
    picker.select(picker.options[1].split(" · ", 1)[0]).run()
    at.run()
    assert len(chart_calls) == 1

    assert _view(at, (50, 80)) == "348개"
    expanded = _candidate_table(at)
    assert len(_chart_picker(at).options) == 349
    assert expanded["점수"].between(50, 59).sum() == 127
    assert _view(at, (90, 95)) == "0개"
    assert _view(at, (60, 80)) == "221개"
    assert _view(at, (50, 80)) == "348개"
    assert _view(at, (0, 100)) == "935개"
    assert fake_market.calls == 935
    assert len(chart_calls) == 1

    _view(at, (50, 80))
    _start(at)
    _assert_clean_completion(at, 935)
    assert fake_market.calls == 1870
    pd.testing.assert_frame_equal(_candidate_table(at), expanded)
    fresh = at.session_state["result"].sort_values("종목코드").reset_index(drop=True)
    pd.testing.assert_frame_equal(fresh, stored)


def test_auxiliary_errors_preserve_scores_and_are_counted_once(monkeypatch):
    def signal(df):
        if df["종가"].iat[0] in (15, 85):
            raise ValueError("signal")
        return "○ 중립"

    def score(df):
        value = df["종가"].iat[0]
        if value == 90:
            raise ValueError("score")
        return value, "이유"

    def fetch(code, *_):
        if code == "fetch":
            raise ValueError("fetch")
        if code == "columns":
            return pd.DataFrame({"종가": [10]})
        value = int(code)
        volume = {} if value == 35 else {"거래량": [None if value == 85 else 100]}
        return pd.DataFrame({"종가": [value], "고가": [value], "저가": [value], **volume})

    monkeypatch.setattr(scanner, "_get_ticker_name", str)
    monkeypatch.setattr(scanner, "get_breakout_signal", signal)
    monkeypatch.setattr(scanner, "analyze_box", score)
    tickers = ["15", "35", "75", "85", "90", "fetch", "columns"]
    snapshots = []
    args = dict(tickers=tickers, price_source_info={"fetch_fn": fetch}, score_threshold=60)

    raw, ok, fail, attempted = scanner.run_scan(
        **args, store_all_scores=True, partial_callback=lambda **state: snapshots.append(state), save_every=2
    )
    assert (ok, fail, attempted) == (1, 6, tickers)
    assert all(s["processed_count"] + s["fail_count"] == s["current_index"] for s in snapshots)
    rows = raw.set_index("종목코드")
    assert rows[ERROR].to_dict() == {"85": "돌파신호, 거래량", "75": "", "35": "거래량", "15": "돌파신호"}
    assert pd.isna(rows.loc["85", "돌파신호"])
    assert pd.isna(rows.loc["85", "거래량"])
    assert pd.isna(rows.loc["35", "거래량"])
    assert rows.loc["15", "거래량"] == 100
    assert snapshots[-1]["partial_rows"][-1][ERROR] == "돌파신호, 거래량"

    legacy, ok, fail, attempted = scanner.run_scan(**args)
    assert (ok, fail, attempted) == (3, 4, tickers)
    assert legacy["종목코드"].tolist() == ["75"]
    assert ERROR not in legacy


def test_resume_retains_failed_metric_rows_and_original_requested_dates(monkeypatch, fake_market, app_path):
    class ScanClock(datetime):
        current = datetime(2026, 11, 30, 23, 59)

        @classmethod
        def now(cls):
            return cls.current

    monkeypatch.setitem(sys.modules, "test_scan_clock", SimpleNamespace(
        datetime=ScanClock, timedelta=timedelta,
    ))
    app_source = Path(app_path)
    app_source.write_text(
        app_source.read_text().replace("from datetime import datetime, timedelta", "from test_scan_clock import datetime, timedelta")
    )
    dates = _fixed_market(
        monkeypatch, fake_market, [55, 75] * 53,
        bad_volume={"000001", "000105"}, missing={"000090"},
    )
    uninterrupted = _start(_open(app_path))
    expected = uninterrupted.session_state["result"].sort_values("종목코드").reset_index(drop=True)
    assert (uninterrupted.session_state["scan_processed"], uninterrupted.session_state["scan_fail"]) == (103, 3)

    fake_market.calls = 0
    dates.clear()
    _interrupt_once_at(fake_market, 103)
    resumed = _start(_open(app_path))
    assert len(resumed.session_state["processed_tickers"]) == 100
    assert _view(resumed, (55, 75)) == "99개"
    row = _candidate_table(resumed).set_index("종목코드").loc["000001"]
    assert pd.isna(row["거래량"]) and "오류: 거래량" in row["돌파신호"]
    assert resumed.session_state["scan_result_schema"] == "full-scores-v1"
    ScanClock.current += timedelta(days=1)
    _resume_button(resumed).click().run()
    _assert_clean_completion(resumed, 106)
    assert len(dates) == 1
    assert (resumed.session_state["scan_processed"], resumed.session_state["scan_fail"]) == (103, 3)
    actual = resumed.session_state["result"].sort_values("종목코드").reset_index(drop=True)
    pd.testing.assert_frame_equal(actual, expected)


@pytest.mark.parametrize("completed", [False, True])
def test_legacy_full_session_warns_and_never_merges_old_partial(monkeypatch, fake_market, app_path, completed):
    _fixed_market(monkeypatch, fake_market, [55, 75])
    at = _open(app_path)
    row = {"종목코드": "000002", "종목명": "기존", "점수": 75, "거래량": 10, "이유": "기존", "돌파신호": "-"}
    validation = [{"종목코드": "000002", "점수": 75, "판단": "아님"}]
    for key, value in {
        "scan_mode": "full", "scan_total": 2, "scan_running": not completed,
        "scan_all_tickers": fake_market.tickers, "scan_processed": 2 if completed else 1,
        "scan_interrupted": False, "processed_tickers": fake_market.tickers if completed else ["000002"],
        "partial_results": [row], "validation_log": validation,
    }.items():
        at.session_state[key] = value
    at.run()
    assert not at.exception
    assert any("이전 저장 형식" in warning.value for warning in at.warning)
    assert _resume_button(at) is None
    assert fake_market.calls == 0
    _start(at)
    _assert_clean_completion(at, 2)
    assert set(at.session_state["result"]["종목코드"]) == set(fake_market.tickers)
    assert at.session_state["validation_log"] == validation


def test_fast_scan_keeps_legacy_engine_and_candidate_contract(monkeypatch, fake_market, app_path):
    from streamlit.testing.v1 import AppTest

    _fixed_market(monkeypatch, fake_market, [0, 55, 100])
    if not scanner._KRX_AVAILABLE:
        pytest.skip("fast-scan ticker selection requires installed pykrx")
    tickers = fake_market.tickers
    monkeypatch.setattr(
        scanner.krx_stock, "get_market_trading_volume_by_ticker",
        lambda *a, **kw: pd.DataFrame({"거래량": [1, 2, 3]}, index=tickers), raising=False,
    )
    at = AppTest.from_file(app_path).run()
    next(button for button in at.button if "빠른 스캔 시작" in button.label).click().run()
    assert not at.exception
    assert at.session_state["scan_mode"] == "fast"
    assert at.session_state["scan_processed"] == 3
    assert at.session_state["scan_fail"] == 0
    assert at.session_state["scan_result_schema"] is None
    assert ERROR not in at.session_state["result"]
    assert set(_candidate_table(at)["점수"]) == {0, 55, 100}
    assert fake_market.calls == 3
    assert not any("개 기준" in caption.value for caption in at.caption)


def _chart_data():
    return pd.DataFrame(
        {"시가": [10, 11], "고가": [12, 13], "저가": [9, 10], "종가": [11, 12]},
        index=pd.date_range("2026-11-26", periods=2),
    )


@pytest.mark.parametrize("empty_chart", [None, pd.DataFrame()], ids=["none", "empty"])
def test_failed_chart_is_retried_for_same_selection_and_success_is_cached(
    monkeypatch, fake_market, app_path, empty_chart
):
    _fixed_market(monkeypatch, fake_market, [65] * 12)
    calls = []

    def chart(code, **kwargs):
        calls.append(code)
        return empty_chart if len(calls) == 1 else _chart_data()

    monkeypatch.setitem(sys.modules, "chart_test_stub", SimpleNamespace(get_price_chart=chart))
    source = Path(app_path)
    source.write_text(source.read_text().replace(
        'st.title("박스권 스캐너 컨트롤룸")',
        'from chart_test_stub import get_price_chart\nst.title("박스권 스캐너 컨트롤룸")',
    ))
    at = _start(_open(app_path))
    picker = _chart_picker(at)
    selected = picker.options[1].split(" · ", 1)[0]
    picker.select(selected).run()
    assert len(calls) == 1
    assert "full_scan_chart" not in at.session_state
    assert any("차트 데이터를 불러올 수 없습니다" in warning.value for warning in at.warning)

    at.run()
    assert _chart_picker(at).value == selected
    assert len(calls) == 2 and calls[0] == calls[1]
    assert at.get("plotly_chart")
    assert not any("차트 데이터를 불러올 수 없습니다" in warning.value for warning in at.warning)

    at.run()
    assert len(calls) == 2
    assert at.get("plotly_chart")
    assert not at.exception


def test_candidate_ratio_displays_actual_full_scan_denominator(monkeypatch, fake_market, app_path):
    _fixed_market(
        monkeypatch, fake_market, [95, 90, 85, 75, 70, 65, 40, 30, 20, 10],
        bad_volume={"000001", "000003"}, missing={"000010"},
    )

    def signal(df):
        if df["종가"].iat[0] == 90:
            raise ValueError("signal")
        return "○ 중립"

    monkeypatch.setattr(scanner, "get_breakout_signal", signal)
    at = _open(app_path)
    at.sidebar.slider[0].set_value((60, 100)).run()
    _start(at)
    _assert_clean_completion(at, 10)
    assert (at.session_state["scan_processed"], at.session_state["scan_fail"]) == (6, 4)
    assert len(at.session_state["result"]) == 9
    candidate = next(metric for metric in at.metric if metric.label == "박스권 후보")
    assert candidate.value == "6개"
    assert candidate.delta == "비율 66.7%"
    assert any(caption.value == "점수 9개 기준" for caption in at.caption)
