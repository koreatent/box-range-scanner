"""
v11.8 후속 안정화 회귀 테스트 (Streamlit AppTest, 가짜 시장 250종목).
브라우저 화면에서만 보이는 부분(흐린 잔상 요소, 실시간 패널 갱신, 실제 가로 스크롤 폭)은
AppTest로 확인할 수 없어 관제실 기록의 Playwright 점검 결과로 확인함.
"""
import json
import os
import re

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import box_range_scanner as brs
from conftest import ROOT, FakeMarket

FULL = "🔍 전체 스캔 (전종목)"


def _open(app_path, score_range=None):
    at = AppTest.from_file(app_path, default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value(FULL).run()
    if score_range is not None:
        at.sidebar.slider[0].set_value(score_range).run()
    return at


def _start(at):
    [b for b in at.button if "전체 스캔 시작" in b.label][0].click().run()
    return at


def _interrupt_once_at(market, call_no):
    fired = {"done": False}

    def hook(n):
        if n == call_no and not fired["done"]:
            fired["done"] = True
            st.rerun()

    market.on_call = hook


def _markdown_texts(at):
    out = []
    for group in (at.success, at.info, at.warning, at.error, at.markdown, at.caption):
        out += [str(e.value) for e in group]
    out += [str(e.value) for e in at.sidebar.caption]
    return out


def _metric(at, label):
    return [m for m in at.metric if m.label == label][0]


# ── UI-01 ───────────────────────────────────────────────────────
def test_ui01_new_scan_drops_previous_results_and_keeps_validation_log(fake_market, app_path):
    at = _start(_open(app_path))
    assert "result" in at.session_state
    at.session_state["validation_log"] = [{"종목코드": "000001", "판단": "맞음", "점수": 90}]
    first_result_codes = set(at.session_state["result"]["종목코드"])

    fake_market.calls = 0
    _interrupt_once_at(fake_market, 42)            # 두 번째 스캔 도중 끊김 → 부분 결과 화면
    _start(at)
    ss = at.session_state
    assert ss["scan_stalled"] is True
    assert "result" not in ss                       # 이전 스캔의 완료 결과는 사라짐
    partial_codes = {r["종목코드"] for r in ss["partial_results"]}
    assert partial_codes <= set(ss["processed_tickers"])   # 현재 스캔에서 처리한 종목만
    assert len(ss["processed_tickers"]) == 40
    assert partial_codes < first_result_codes or not partial_codes
    assert ss["validation_log"] == [{"종목코드": "000001", "판단": "맞음", "점수": 90}]   # 검증 기록 보존


def test_ui01_resume_keeps_saved_partial_rows(fake_market, app_path):
    _interrupt_once_at(fake_market, 137)
    at = _start(_open(app_path))
    saved = {r["종목코드"]: r["점수"] for r in at.session_state["partial_results"]}
    assert saved
    [b for b in at.button if "이어서 스캔 재개" in b.label][0].click().run()
    final = dict(zip(at.session_state["result"]["종목코드"], at.session_state["result"]["점수"]))
    assert all(final[code] == score for code, score in saved.items())


# ── UX-02 (패널 표기) / UI-03 ──────────────────────────────────
def test_ui03_completed_screen_says_completed_not_scanning(fake_market, app_path):
    at = _start(_open(app_path))
    assert _metric(at, "상태").value == "완료"
    assert _metric(at, "현재 진행").value == "250"
    assert any("전체 처리 250 / 250" in caption.value for caption in at.caption)
    badge = [t for t in _markdown_texts(at) if "정상 수집" in t]
    assert badge and "스캔 완료" in badge[0]
    assert not any("스캔 중" in t or "스캔 진행 중" in t for t in _markdown_texts(at))


def test_ui03_stalled_screen_says_stalled(fake_market, app_path):
    _interrupt_once_at(fake_market, 60)
    at = _start(_open(app_path))
    badge = [t for t in _markdown_texts(at) if "정상 수집" in t]
    assert badge and "스캔 멈춤" in badge[0]
    assert not any("스캔 진행 중" in t for t in _markdown_texts(at))


# ── UI-04 ───────────────────────────────────────────────────────
UNESCAPED_TILDE = re.compile(r"(?<!\\)~")
BROKEN_BOLD = re.compile(r"[^\s\w*]\*\*[가-힣]")   # 문장부호 뒤 닫는 ** 바로 뒤 한글 → 별표 노출


@pytest.mark.parametrize("score_range", [(50, 70), (0, 100), (40, 70)])
def test_ui04_markdown_has_no_strikethrough_or_raw_asterisks(fake_market, app_path, score_range):
    at = _start(_open(app_path, score_range))
    texts = _markdown_texts(at)
    assert not [t for t in texts if UNESCAPED_TILDE.search(t)]
    assert not [t for t in texts if BROKEN_BOLD.search(t)]


@pytest.mark.parametrize("score_range", [(0, 100), (40, 70)])
def test_ui04_recommendation_matches_shown_range_and_ratio(fake_market, app_path, score_range):
    lo, hi = score_range
    at = _start(_open(app_path, score_range))
    shown_ratio = _metric(at, "박스권 후보").delta.replace("비율 ", "")
    advice = [t for t in _markdown_texts(at) if "후보 비율" in t and ("권고" in t or "설정 범위" in t)]
    assert advice, "후보 비율이 목표를 넘으면 권고 문구가 나와야 함"
    for t in advice:
        assert shown_ratio in t                                     # 화면 비율과 같은 숫자
        if "설정 범위" in t:
            assert f"{lo}\\~{hi}점" in t                            # 실제 설정 범위
        assert "40\\~80점" not in t or (lo, hi) == (40, 80)         # 예전 고정 문구 제거


# ── UI-05 ───────────────────────────────────────────────────────
def test_ui05_candidate_metric_short_value_with_ratio_line(fake_market, app_path):
    at = _start(_open(app_path))
    m = _metric(at, "박스권 후보")
    assert re.fullmatch(r"[\d,]+개", m.value)
    assert re.fullmatch(r"비율 [\d.]+%", m.delta)
    for label in ("총 대상", "정상 처리", "실패/스킵"):
        assert re.fullmatch(r"[\d,]+개", _metric(at, label).value)


# ── UI-06 ───────────────────────────────────────────────────────
def test_ui06_candidate_table_columns_fit_desktop_width(fake_market, app_path):
    at = _start(_open(app_path))
    tables = [json.loads(d.proto.columns) for d in at.dataframe if d.proto.columns]
    cand = [c for c in tables if set(c) >= {"종목코드", "종목명", "점수", "거래량", "이유", "돌파신호"}]
    assert cand
    for cfg in cand:
        widths = [cfg[k]["width"] for k in ("종목코드", "종목명", "점수", "거래량", "이유", "돌파신호")]
        assert all(isinstance(w, int) for w in widths)
        assert sum(widths) <= 704                                   # 기본 본문 폭 안


# ── COMPAT-01 ───────────────────────────────────────────────────
def test_compat01_no_use_container_width():
    src = open(os.path.join(ROOT, "streamlit_app.py"), encoding="utf-8").read()
    assert not re.search(r"use_container_width\s*=", src)   # 호출 인자로 쓰인 곳 0 (변경 이력 문구는 제외)


# ── 점수 계산 불변 ──────────────────────────────────────────────
def test_scores_unchanged_vs_v117_golden(monkeypatch):
    monkeypatch.setattr(brs, "_get_ticker_name", lambda t: t)
    golden = json.load(open(os.path.join(ROOT, "tests", "golden_scores_v117.json"), encoding="utf-8"))
    market = FakeMarket()
    for ticker, expected in golden.items():
        df = market.fetch(ticker, None, None)
        if expected[0] == "ERROR":
            with pytest.raises(Exception):
                brs.analyze_box(df)
            continue
        score, reason = brs.analyze_box(df)
        assert [int(score), reason, brs.get_breakout_signal(df)] == expected, ticker


def test_app_result_scores_equal_engine_scores(fake_market, app_path):
    at = _start(_open(app_path, (0, 100)))
    app_rows = at.session_state["result"][["종목코드", "점수"]].sort_values("종목코드").reset_index(drop=True)
    golden = json.load(open(os.path.join(ROOT, "tests", "golden_scores_v117.json"), encoding="utf-8"))
    expected = pd.DataFrame(
        [(k, v[0]) for k, v in golden.items() if v[0] != "ERROR"], columns=["종목코드", "점수"]
    ).sort_values("종목코드").reset_index(drop=True)
    assert app_rows["종목코드"].tolist() == expected["종목코드"].tolist()
    assert app_rows["점수"].astype(int).tolist() == expected["점수"].astype(int).tolist()


# ── UX-02: 화면 조작 직후 이전 실행이 아직 토큰을 반납하지 못한 경우 ──────────
def test_ux02_waits_for_previous_run_then_marks_stalled(fake_market, app_path):
    """fastReruns로 새 실행이 먼저 시작돼도, 이전 실행이 반납하면 '스캔 중' 고정 대신 멈춤+이어달리기로 넘어간다."""
    import threading
    import time as _time
    from modules import scan_guard

    at = _open(app_path)
    state = {}
    token = scan_guard.begin(state)                       # 느린 조회 중인 이전 실행 흉내
    at.session_state["scan_mode"] = "full"
    at.session_state["scan_result_schema"] = "full-scores-v1"
    at.session_state["scan_all_tickers"] = fake_market.tickers
    at.session_state["scan_total"] = 250
    at.session_state["processed_tickers"] = fake_market.tickers[:100]
    at.session_state["scan_processed"] = 90
    at.session_state["scan_fail"] = 10
    at.session_state["partial_results"] = []
    at.session_state["scan_running"] = True
    at.session_state["chunk_executing"] = True
    at.session_state["scan_exec_token"] = token
    at.session_state["scan_heartbeat"] = state["scan_heartbeat"]
    threading.Timer(1.5, scan_guard.end, args=(token,)).start()   # 1.5초 뒤 이전 실행이 멈추며 반납
    t0 = _time.time()
    at.run()
    assert _time.time() - t0 >= 1.4                       # 반납될 때까지 기다렸음
    assert at.session_state["scan_stalled"] is True
    assert [b for b in at.button if "이어서 스캔 재개" in b.label]
    [b for b in at.button if "이어서 스캔 재개" in b.label][0].click().run()
    assert at.session_state["scan_processed"] + at.session_state["scan_fail"] == 250
    assert at.session_state["scan_current_status"] == "스캔 완료"
