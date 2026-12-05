"""
streamlit_app.py — v11.9
박스권 스캐너 컨트롤룸

변경 이력:
  v11.9 - 전체 스캔 점수 저장과 조회 범위 분리
  v11.8 - 실전 검증 후속 안정화 (점수·돌파신호 계산식, KRX 연결, 실행 토큰, 집계·이어달리기 구조 변경 없음)
          UI-01 이어달리기 안내·상태 패널·실행 영역·결과 영역을 각각 슬롯 하나로 묶음.
                스캔 실행 중에는 결과 슬롯을 '현재 스캔 부분 결과' 표 하나로 덮어써 이전 스캔 잔상 제거
          UX-02 상단 상태 패널(현재 chunk·진행·상태)을 실행 중 실시간 갱신
                화면 조작 직후 이전 실행이 토큰을 반납할 때까지 최대 30초 기다린 뒤 멈춤 확인
                (fastReruns로 새 실행이 먼저 시작돼 '스캔 중'으로 굳던 현상, 실전 V2 관찰·로컬 재현)
                실행 시작 시 멈춤 경고·이어달리기 버튼 내림
          UI-03 데이터 소스 안내에 실제 단계 표시(진행 중/멈춤/중단/완료), 상태 '멈춤' 표기
          UI-04 마크다운 물결표 이스케이프, 굵게 표시 뒤 한글 붙음 수정, 권고 문구를 화면 범위·비율로 재계산
          UI-05 지표 값 천 단위 구분, 후보 비율은 보조 줄로 분리
          UI-06 후보표 컬럼 폭 px 지정(합계 600px), 스캔 중 표와 완료 후 표 서식 통일
          COMPAT-01 use_container_width → width="stretch" 전환
  v11.7 - 전체 스캔 안정화 (점수 계산식 변경 없음)
          실행 토큰(modules/scan_guard.py): chunk 실행마다 토큰 발급, 무효 토큰 저장 차단,
          토큰 확인과 저장을 같은 잠금 안에서 처리
          멈춤 의심 감지(재실행으로 끊긴 실행 / heartbeat 90초 초과) → 이어달리기 허용
          진행 수는 저장된 처리 목록 기준 (진행 표시값으로 종목을 채워 넣던 방식 제거)
          이어달리기는 처리 안 된 종목이 남은 첫 chunk부터 실행, 연속 클릭 시 단일 실행
          chunk마다 정상+실패 = 처리 목록 수 검사
          진행 중에는 '중단' 경고 대신 '진행 중' 안내
          엔진 box_range_scanner v10.1: 정상/실패 중복 집계 수정
  v11.6 - 박스권 후보 HTML 테이블 wheel 스크롤 42px 단위 제어
  v11.5 - 점수 신뢰도 검증 데이터 수집 기능 추가
          차트 하단 판단 버튼 (👍/🤔/👎) 추가
          validation_log session_state 누적 저장 (중복 overwrite)
          점수 구간별 검증 통계 표시 (80점↑ / 70~79 / 70점↓)
          검증 데이터 CSV 다운로드 버튼 추가
          검증 초기화 버튼 추가
          [안정화] 최소 샘플 수 경고 (20개 미만)
          [안정화] 총 검증 데이터 개수 표시
          [안정화] 현재 종목 판단 기록 → 버튼 위로 이동
          [안정화] 버튼 클릭 시 st.toast() 즉시 피드백
          [안정화] 점수 신뢰도 가이드 expander 추가
  v11.4 - 점수 vs 차트 검증 UI 추가
          _box_label() 판단 라벨 (🟢/🟡/🔴) 적용
          TOP5 카드 판단 라벨 추가
          테이블 위 검증 요약 통계 추가
          차트 상단 점수+판단 표시 / 하단 체크리스트 expander 추가
  v11.3 - 종목 차트 교체 — 막대 차트 → 일봉 캔들스틱 (Plotly Candlestick)
          상단 봉차트 (상승=빨강/하락=파랑) + 하단 거래량 보조 차트
          get_price_chart() 거래량 컬럼 반환 추가
          make_subplots 기반 2단 레이아웃 적용
  v11.2 - 전체 스캔 점수 필터 단일 threshold → 범위 슬라이더 (min~max) 변경
          run_scan()에는 score_min만 전달 (엔진 안정성 유지)
          화면 표시 직전 score_max 필터링 적용
          session_state에 scan_score_min / scan_score_max / ui_score_range 저장
  v11.1 - chunk 단위 전체 스캔 + 자동 이어달리기
          current_chunk_index / chunk_executing 기반 loop guard 추가
          Streamlit Cloud 장시간 실행 안정화
  v10.2 - resume / clear 버튼 trigger 기반 실행으로 안정화
          partial_results records 저장 구조 일관화
          Streamlit rerun 이후 결과 유지 보강
  v10.0 - Resume Scan 실제 구현
          processed_tickers / scan_all_tickers 기반 이어달리기
          남은 ticker만 재개 + 진행률 offset 반영
  v9.1 - TOP 5 카드 UX 리터칭 (2열 그리드, 점수 강도 이모지)
         전수 스캔 중간 저장 + rerun 복구 구조 추가
  v9.0 - 입력 레이어 리팩토링 (멈추지 않는 스캐너)
         시장 선택 UI (KOSPI / KOSDAQ / ALL)
         멀티소스 fallback 구조 (FDR → NAVER → yfinance → 캐시)
         소스 투명도 UI (컨트롤룸 배지 한 줄)
         상태별 컬러 코드 (정상/경고/위기)
         캐시 사용 시 날짜 배지
  v8.3 - threshold 슬라이더, 튜닝 권고 배너
"""

import os
import time
import uuid
from contextlib import nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from box_range_scanner import (
    FALLBACK_KOSDAQ,
    FALLBACK_KOSPI,
    METRIC_ERROR_COLUMN,
    _get_date,
    get_price_source_for_scan,
    run_scan,
)
from modules import scan_guard, scan_observation

try:
    import FinanceDataReader as fdr

    _FDR_AVAILABLE = True
except ImportError:
    _FDR_AVAILABLE = False

# ── 상수 ──────────────────────────────────────────────────────
FAST_SCORE_THRESHOLD = 0
DEFAULT_SCORE_MIN = 50
DEFAULT_SCORE_MAX = 70
DEFAULT_FULL_THRESHOLD = DEFAULT_SCORE_MIN
RATIO_HIGH = 20.0
RATIO_LOW = 10.0
CHUNK_SIZE = 100
FULL_RESULT_SCHEMA = "full-scores-v1"
KST = ZoneInfo("Asia/Seoul")
PRICE_DELAY_HINT = "첫 종목의 시세 데이터 수집은 오래 걸릴 수 있으며, 수집 중에는 화면 갱신이 잠시 지연될 수 있습니다."

if "trigger_resume" not in st.session_state:
    st.session_state["trigger_resume"] = False

if "trigger_clear" not in st.session_state:
    st.session_state["trigger_clear"] = False

if "current_chunk_index" not in st.session_state:
    st.session_state["current_chunk_index"] = 0

if "chunk_executing" not in st.session_state:
    st.session_state["chunk_executing"] = False

if "ui_score_range" not in st.session_state:
    st.session_state["ui_score_range"] = (DEFAULT_SCORE_MIN, DEFAULT_SCORE_MAX)

if "validation_log" not in st.session_state:
    st.session_state["validation_log"] = []

# pykrx (종목명 조회 / 빠른 스캔 거래량 상위)
try:
    from pykrx import stock as krx_stock

    _KRX_AVAILABLE = True
except ImportError:
    _KRX_AVAILABLE = False

try:
    from modules.krx_api import daily_trade_cache_size, fetch_krx_daily_trade, fetch_krx_price_history

    _KRX_OPEN_API_AVAILABLE = True
except ImportError:
    _KRX_OPEN_API_AVAILABLE = False


TICKER_CACHE_PATH = Path(__file__).with_name("ticker_cache.csv")

# v12:
# ticker 수집 우선순위: KRX API -> FDR -> PYKRX -> CACHE -> FALLBACK
# 가격 데이터 연결 위치: get_price_source_for_scan() 호출 전에 KRX API fetch_fn 후보 추가
# 필드 매핑 후보: ISU_CD/ISU_NM/TDD_OPNPRC/TDD_HGPRC/TDD_LWPRC/TDD_CLSPRC/ACC_TRDVOL


def _normalize_tickers(tickers):
    normalized = []
    seen = set()
    for ticker in tickers or []:
        code = str(ticker).strip().zfill(6)
        if code and code not in seen:
            seen.add(code)
            normalized.append(code)
    normalized.sort()
    return normalized


def _ticker_fallback_for_market(market):
    return FALLBACK_KOSPI if market == "KOSPI" else FALLBACK_KOSDAQ


def _ticker_df_from_codes(tickers, market, names=None):
    tickers = _normalize_tickers(tickers)
    names = names or {}
    return pd.DataFrame(
        {
            "종목코드": tickers,
            "종목명": [names.get(ticker, ticker) for ticker in tickers],
            "시장": market,
        }
    )


def _is_invalid_ticker_name(name, code=""):
    current = str(name or "").strip()
    code = str(code or "").strip().zfill(6)
    invalid_values = {"", "none", "nan", "nat", "null", "<na>", code.lower()}
    return current.lower() in invalid_values or "empty dataframe" in current.lower()


def _normalize_ticker_df(df, market=None):
    if df is None or df.empty:
        return pd.DataFrame(columns=["종목코드", "종목명", "시장"])

    out = df.copy()
    rename_map = {
        "Code": "종목코드",
        "Symbol": "종목코드",
        "ISU_CD": "종목코드",
        "ISU_SRT_CD": "종목코드",
        "isuCd": "종목코드",
        "isuSrtCd": "종목코드",
        "Name": "종목명",
        "ISU_NM": "종목명",
        "ISU_ABBRV": "종목명",
        "isuNm": "종목명",
        "isuAbbrv": "종목명",
        "Market": "시장",
        "MKT_NM": "시장",
        "mktNm": "시장",
    }
    out = out.rename(columns={k: v for k, v in rename_map.items() if k in out.columns})
    for col in ["종목코드", "종목명", "시장"]:
        duplicated_cols = out.loc[:, out.columns == col]
        if duplicated_cols.shape[1] > 1:
            out = out.drop(columns=[col])
            out[col] = duplicated_cols.bfill(axis=1).iloc[:, 0]
    if "종목코드" not in out.columns:
        raise ValueError("ticker dataframe has no code column")
    if "종목명" not in out.columns:
        out["종목명"] = out["종목코드"].astype(str)
    if "시장" not in out.columns:
        out["시장"] = market or "ALL"

    out = out[["종목코드", "종목명", "시장"]].copy()
    out["종목코드"] = out["종목코드"].astype(str).str.strip().str.zfill(6)
    out["종목명"] = out.apply(
        lambda row: row["종목코드"] if _is_invalid_ticker_name(row["종목명"], row["종목코드"]) else str(row["종목명"]).strip(),
        axis=1,
    )
    out["시장"] = out["시장"].astype(str).str.upper()
    out = out[out["종목코드"].str.len() == 6]
    out = out.drop_duplicates("종목코드").sort_values("종목코드").reset_index(drop=True)
    return out


def save_ticker_cache(ticker_df, source):
    if ticker_df is None or ticker_df.empty:
        return
    out = _normalize_ticker_df(ticker_df)
    out["source"] = source
    out["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if TICKER_CACHE_PATH.exists():
        try:
            existing_raw = pd.read_csv(TICKER_CACHE_PATH, dtype={"종목코드": str})
            existing = _normalize_ticker_df(existing_raw)
            for col in ["source", "updated_at"]:
                if col in existing_raw.columns:
                    meta = existing_raw[["종목코드", col]].copy()
                    meta["종목코드"] = meta["종목코드"].astype(str).str.strip().str.zfill(6)
                    meta = meta.drop_duplicates("종목코드")
                    existing = existing.merge(meta, on="종목코드", how="left")
        except Exception:
            existing = pd.DataFrame(columns=["종목코드", "종목명", "시장"])
    else:
        existing = pd.DataFrame(columns=["종목코드", "종목명", "시장"])

    markets = set(out["시장"].str.upper().tolist())
    existing = existing[~existing["시장"].str.upper().isin(markets)].copy()
    merged = pd.concat([existing, out], ignore_index=True)
    merged = merged.drop_duplicates("종목코드").sort_values(["시장", "종목코드"]).reset_index(drop=True)
    merged.to_csv(TICKER_CACHE_PATH, index=False, encoding="utf-8-sig")


def load_ticker_cache(market):
    if not TICKER_CACHE_PATH.exists():
        raise FileNotFoundError(str(TICKER_CACHE_PATH))

    df = pd.read_csv(TICKER_CACHE_PATH, dtype={"종목코드": str})
    df = _normalize_ticker_df(df)
    market_up = market.upper()
    if market_up in {"KOSPI", "KOSDAQ"} and "시장" in df.columns:
        df = df[df["시장"].str.upper() == market_up].copy()
    if df.empty:
        raise ValueError(f"empty ticker cache for {market_up}")
    cache_date = None
    raw = pd.read_csv(TICKER_CACHE_PATH, dtype={"종목코드": str})
    if "updated_at" in raw.columns and not raw["updated_at"].dropna().empty:
        cache_date = str(raw["updated_at"].dropna().iloc[-1])
    return df.reset_index(drop=True), cache_date


def _is_limited_ticker_mode(market, source, ticker_count):
    source = source or ""
    if source == "FALLBACK":
        return True
    if "FALLBACK" not in source:
        return False
    if market == "ALL":
        return ticker_count < 800
    return ticker_count < 200


def get_ticker_list(market="ALL"):
    logs = []
    market_up = market.upper()

    if market_up == "ALL":
        kospi_df, kospi_source, kospi_logs, kospi_cache_date = get_ticker_list("KOSPI")
        kosdaq_df, kosdaq_source, kosdaq_logs, kosdaq_cache_date = get_ticker_list("KOSDAQ")
        df = pd.concat([kospi_df, kosdaq_df], ignore_index=True)
        df = _normalize_ticker_df(df)
        sources = []
        for source in [kospi_source, kosdaq_source]:
            if source not in sources:
                sources.append(source)
        source = "+".join(sources) if len(sources) > 1 else sources[0]
        cache_dates = [d for d in [kospi_cache_date, kosdaq_cache_date] if d]
        logs.extend(kospi_logs)
        logs.extend(kosdaq_logs)
        logs.append(f"[INFO] ALL ticker merge complete: {len(df)} tickers")
        logs.append(f"[INFO] ticker_name_map size ALL: {len(_name_map_from_ticker_df(df))}")
        return df, source, logs, max(cache_dates) if cache_dates else None

    if _KRX_OPEN_API_AVAILABLE:
        try:
            bas_dd = _get_date(1)
            df = fetch_krx_daily_trade(bas_dd=bas_dd, market=market_up)
            used_bas_dd = df["basDd"].iloc[0] if "basDd" in df.columns and not df.empty else bas_dd
            df = _normalize_ticker_df(df, market=market_up)
            if not df.empty:
                save_ticker_cache(df, source="KRX_API")
                logs.append(f"[INFO] ticker source KRX_API-{market_up}: {len(df)} tickers (basDd={used_bas_dd})")
                logs.append(f"[INFO] ticker_name_map size {market_up}: {len(_name_map_from_ticker_df(df))}")
                return df, "KRX_API", logs, None
            logs.append(f"[WARN] KRX API data empty: basDd={bas_dd}, market={market_up}")
        except Exception as e:
            logs.append(f"[WARN] KRX API ticker fetch failed ({market_up}): {e}")
    else:
        logs.append("[WARN] KRX API module is not available")

    if _FDR_AVAILABLE:
        try:
            df = fdr.StockListing(market_up)
            df = _normalize_ticker_df(df, market=market_up)
            if not df.empty:
                save_ticker_cache(df, source="FDR")
                logs.append(f"[INFO] ticker source FDR-{market_up}: {len(df)} tickers")
                return df, "FDR", logs, None
            logs.append(f"[WARN] FDR StockListing({market_up}) returned empty list")
        except Exception as e:
            logs.append(f"[WARN] FDR StockListing({market_up}) failed: {e}")
    else:
        logs.append("[WARN] FinanceDataReader is not available")

    if _KRX_AVAILABLE:
        try:
            tickers = _normalize_tickers(krx_stock.get_market_ticker_list(market=market_up))
            if tickers:
                names = {ticker: krx_stock.get_market_ticker_name(ticker) for ticker in tickers}
                df = _ticker_df_from_codes(tickers, market_up, names)
                save_ticker_cache(df, source="PYKRX")
                logs.append(f"[INFO] ticker source PYKRX-{market_up}: {len(df)} tickers")
                return df, "PYKRX", logs, None
            logs.append(f"[WARN] pykrx get_market_ticker_list({market_up}) returned empty list")
        except Exception as e:
            logs.append(f"[WARN] pykrx get_market_ticker_list({market_up}) failed: {e}")
    else:
        logs.append("[WARN] pykrx is not available")

    try:
        df, cache_date = load_ticker_cache(market_up)
        logs.append(f"[WARN] ticker cache used for {market_up}: {cache_date} ({len(df)} tickers)")
        return df, "CACHE", logs, cache_date
    except Exception as e:
        logs.append(f"[WARN] ticker cache failed for {market_up}: {e}")

    tickers = _normalize_tickers(_ticker_fallback_for_market(market_up))
    df = _ticker_df_from_codes(tickers, market_up)
    logs.append(f"[ERROR] ticker fallback used for {market_up}: {len(df)} tickers")
    return df, "FALLBACK", logs, None


def get_market_tickers(market="KOSPI"):
    ticker_df, ticker_source, logs, cache_date = get_ticker_list(market)
    tickers = ticker_df["종목코드"].astype(str).str.strip().str.zfill(6).tolist()
    name_map = _name_map_from_ticker_df(ticker_df)
    unresolved_count = max(0, len(tickers) - len(name_map))
    sample_names = list(name_map.items())[:3]
    logs.append(f"[INFO] ticker_name_map size = {len(name_map)}")
    logs.append(f"[INFO] name resolve failed count = {unresolved_count}")
    logs.append(f"[INFO] ticker_name_map sample = {sample_names}")
    return {
        "tickers": tickers,
        "name_map": name_map,
        "source": ticker_source,
        "cache_date": cache_date,
        "log": logs,
    }


# ── 유틸 ──────────────────────────────────────────────────────
def _name_map_from_ticker_df(ticker_df):
    if ticker_df is None or ticker_df.empty:
        return {}
    if not {"종목코드", "종목명"}.issubset(ticker_df.columns):
        return {}
    codes = ticker_df["종목코드"].astype(str).str.strip().str.zfill(6)
    names = ticker_df["종목명"].astype(str).str.strip()
    return {
        code: name
        for code, name in zip(codes, names)
        if code and not _is_invalid_ticker_name(name, code)
    }


def _build_ticker_name_map(tickers, market):
    tickers = _normalize_tickers(tickers)
    if not tickers:
        return {}

    name_map = {}
    market_up = str(market or "KOSPI").upper()

    if _KRX_OPEN_API_AVAILABLE:
        markets = ["KOSPI", "KOSDAQ"] if market_up == "ALL" else [market_up]
        for market_name in markets:
            try:
                df = fetch_krx_daily_trade(bas_dd=_get_date(1), market=market_name)
                name_map.update(_name_map_from_ticker_df(_normalize_ticker_df(df, market=market_name)))
            except Exception:
                pass

    missing = [ticker for ticker in tickers if ticker not in name_map]
    if missing and _KRX_AVAILABLE:
        for ticker in missing:
            try:
                name = str(krx_stock.get_market_ticker_name(ticker)).strip()
                if not _is_invalid_ticker_name(name, ticker):
                    name_map[ticker] = name
            except Exception:
                continue

    return {ticker: name_map[ticker] for ticker in tickers if ticker in name_map}


def _apply_ticker_name_map(df, ticker_name_map):
    if df is None or df.empty:
        return df
    out = df.copy()
    if "종목코드" not in out.columns:
        return out
    if "종목명" not in out.columns:
        out["종목명"] = out["종목코드"].astype(str)

    def _resolve_name(row):
        code = str(row.get("종목코드", "")).strip().zfill(6)
        current = str(row.get("종목명", "")).strip()
        mapped = ticker_name_map.get(code)
        if mapped and _is_invalid_ticker_name(current, code):
            return mapped
        return current if not _is_invalid_ticker_name(current, code) else code

    out["종목코드"] = out["종목코드"].astype(str).str.strip().str.zfill(6)
    out["종목명"] = out.apply(_resolve_name, axis=1)
    return out


def calc_suggested_threshold(current, ratio):
    if ratio > RATIO_HIGH:
        return current + 5, f"후보 비율 {ratio}% > {RATIO_HIGH}% — 하한값(score_min) {current} → {current+5} 권고"
    if ratio < RATIO_LOW:
        return current - 5, f"후보 비율 {ratio}% < {RATIO_LOW}% — 하한값(score_min) {current} → {current-5} 권고"
    return current, None


def _scan_completed_for_status():
    total = int(st.session_state.get("scan_total", 0) or 0)
    return (
        total > 0
        and _is_scan_complete_by_attempts(total)
        and st.session_state.get("scan_running") is False
        and st.session_state.get("scan_interrupted") is False
        and st.session_state.get("chunk_executing") is False
        and ("result" in st.session_state or st.session_state.get("partial_results"))
    )


_LIVE_PANEL = {}


def _render_scan_status_panel(is_running, slot):
    """상태 패널. 실행 중에는 chunk·진행 칸을 실시간 갱신할 수 있게 자리를 남긴다 (UX-02)."""
    _LIVE_PANEL.clear()
    with slot.container():
        _render_scan_status_panel_body(is_running)


def _render_live_metrics(chunk, chunks, processed, total, saved, source, state):
    _LIVE_PANEL["chunk"].metric("현재 묶음", str(chunk) if chunks else "—")
    _LIVE_PANEL["chunk_detail"].caption(f"{chunk} / {chunks} 묶음" if chunks else "목록 수집 중")
    _LIVE_PANEL["progress"].metric("현재 진행", f"{processed:,}" if total else "—")
    if total:
        _LIVE_PANEL["progress_detail"].caption(f"전체 처리 {processed:,} / {total:,}")
        _LIVE_PANEL["saved"].caption(f"중간 저장 완료 {saved:,} / {total:,} (5종목 단위)")
    else:
        _LIVE_PANEL["progress_detail"].caption("목록 수집 중")
        _LIVE_PANEL["saved"].empty()
    _LIVE_PANEL["source"].metric("가격 소스", source)
    _LIVE_PANEL["state"].metric("상태", state)


def _render_scan_status_panel_body(is_running):
    ss = st.session_state
    total = int(ss.get("scan_total", 0) or 0)
    saved = len(_get_saved_processed_tickers())
    source_history = ss.get("scan_chunk_sources", {})
    sources = {source for chunk_sources in source_history.values() for source in chunk_sources}
    source = ss.get("scan_price_src", "-")
    if not is_running and len(sources) > 1:
        source = "혼합"
    chunk_col, progress_col, source_col, state_col = st.columns(4)
    _LIVE_PANEL.update(
        chunk=chunk_col.empty(), chunk_detail=chunk_col.empty(),
        progress=progress_col.empty(), progress_detail=progress_col.empty(), saved=progress_col.empty(),
        source=source_col.empty(), state=state_col.empty(),
    )
    _render_live_metrics(
        ss.get("scan_current_chunk", 0), ss.get("scan_chunk_total", 0),
        saved, total, saved, source, "분석 중" if total and is_running else "목록 수집" if is_running else "완료",
    )
    if not is_running and sources:
        st.caption("묶음별 가격 소스: " + ", ".join(
            f"{chunk}번 {' → '.join(chunk_sources)}" for chunk, chunk_sources in sorted(source_history.items())
        ))

    current_name = st.session_state.get("scan_current_ticker", "-")
    current_code = st.session_state.get("scan_current_ticker_code", "-")
    if is_running:
        if current_name and current_name != "-":
            st.caption(f"현재 처리 종목: {current_name} ({current_code})")
        age = scan_guard.heartbeat_age(st.session_state)
        if age is not None and age > scan_guard.STALL_SECONDS:
            st.warning(f"마지막 진행 갱신 후 {int(age)}초 경과 — 멈춤 의심. 화면을 새로 조작하면 이어달리기를 선택할 수 있습니다.")
        else:
            st.info("스캔 진행 중입니다. 완료될 때까지 기다려주세요.")
    else:
        st.success("스캔 완료 — 결과를 확인하세요.")


def _render_scanning_results(slot):
    """스캔 실행 중 결과 슬롯: 현재 스캔의 부분 결과만, 단일 요소로 표시 (이전 스캔 잔상 제거, UI-01)."""
    rows = st.session_state.get("partial_results") or []
    if not rows:
        slot.info("현재 스캔 결과를 모으는 중입니다. 저장 지점마다 부분 결과가 여기에 표시됩니다.")
        return
    df = _apply_ticker_name_map(pd.DataFrame(rows), st.session_state.get("scan_ticker_name_map", {}))
    if st.session_state.get("scan_mode") == "full" and "점수" in df.columns:
        lo, hi = _get_display_score_range()
        df = _filter_score_range(df, lo, hi)
    if "점수" in df.columns:
        df = df.sort_values("점수", ascending=False).reset_index(drop=True)
    df = _format_candidate_table(df)
    with slot.container():
        st.caption(_scan_range_caption())
        st.dataframe(df, width="stretch", hide_index=True, height=320, column_config=_candidate_column_config())


def _score_band_distribution(df, denominator):
    if df is None or df.empty or "점수" not in df.columns:
        return []
    denominator = max(int(denominator or 0), 1)
    bands = [
        ("80점 이상", df["점수"] >= 80),
        ("70~79점", (df["점수"] >= 70) & (df["점수"] < 80)),
        ("60~69점", (df["점수"] >= 60) & (df["점수"] < 70)),
        ("50~59점", (df["점수"] >= 50) & (df["점수"] < 60)),
        ("40~49점", (df["점수"] >= 40) & (df["점수"] < 50)),
    ]
    rows = []
    for label, mask in bands:
        count = int(mask.sum())
        rows.append({"점수 구간": label, "종목 수": count, "비율": f"{round(count / denominator * 100, 1)}%"})
    return rows


def _sync_krx_key_from_streamlit_secrets():
    for key in ("KRX_API_KEY", "KRX_API_KEY_KOSPI", "KRX_API_KEY_KOSDAQ"):
        if os.getenv(key):
            continue
        try:
            value = st.secrets.get(key)
        except Exception:
            value = None
        if value:
            os.environ[key] = str(value)


def _empty_chart_meta(ticker_code, ticker_name, market, source="-", error_message=""):
    return {
        "chart_source": source,
        "selected_code": str(ticker_code).strip(),
        "selected_name": str(ticker_name or ""),
        "market": str(market or "-"),
        "row_count": 0,
        "error_message": error_message,
    }


def get_price_chart(ticker_code, days=90, market="KOSPI", ticker_name=""):
    ticker_code = str(ticker_code).strip()
    end = _get_date(1)
    start = _get_date(days)
    chart_meta = _empty_chart_meta(ticker_code, ticker_name, market)

    if _KRX_OPEN_API_AVAILABLE:
        try:
            _sync_krx_key_from_streamlit_secrets()
            df = fetch_krx_price_history(ticker_code, start, end, market=market)
            row_count = 0 if df is None else len(df)
            chart_meta.update(
                {
                    "chart_source": "KRX_API",
                    "row_count": row_count,
                    "error_message": "" if row_count else "KRX_API returned empty chart data",
                }
            )
            st.session_state["chart_meta"] = chart_meta
            if df is not None and not df.empty and {"시가", "고가", "저가", "종가"}.issubset(df.columns):
                cols = [col for col in ["시가", "고가", "저가", "종가", "거래량"] if col in df.columns]
                return df[cols]
        except Exception as e:
            chart_meta.update(
                {
                    "chart_source": "KRX_API",
                    "row_count": 0,
                    "error_message": str(e)[:300],
                }
            )
            st.session_state["chart_meta"] = chart_meta

    if _KRX_AVAILABLE:
        try:
            df = krx_stock.get_market_ohlcv_by_date(start, end, ticker_code)
            if df is not None and not df.empty and {"시가", "종가"}.issubset(df.columns):
                cols = [col for col in ["시가", "고가", "저가", "종가", "거래량"] if col in df.columns]
                st.session_state["chart_meta"] = {
                    "chart_source": "PYKRX_FALLBACK",
                    "selected_code": ticker_code,
                    "selected_name": str(ticker_name or ""),
                    "market": str(market or "-"),
                    "row_count": len(df),
                    "error_message": "",
                }
                return df[cols]
        except Exception as e:
            chart_meta.update(
                {
                    "chart_source": "PYKRX_FALLBACK",
                    "row_count": 0,
                    "error_message": str(e)[:300],
                }
            )
            st.session_state["chart_meta"] = chart_meta
    else:
        chart_meta.update({"error_message": "pykrx fallback is not available"})
        st.session_state["chart_meta"] = chart_meta
    return None


def _source_status(ticker_src, price_src, is_fallback, cache_date):
    ticker_src = ticker_src or ""
    price_src = price_src or ""
    if is_fallback or ticker_src == "FALLBACK":
        return "위기"
    if "CACHE" in ticker_src or "CACHE" in price_src or cache_date:
        return "경고"
    return "정상"


def _scan_phase_text():
    """데이터 소스 안내 끝에 붙는 현재 스캔 단계 (UI-03)."""
    ss = st.session_state
    if ss.get("chunk_executing") or ss.get("scan_running"):
        return "스캔 진행 중"
    if ss.get("scan_stalled"):
        return "스캔 멈춤 — 이어달리기 대기"
    if ss.get("scan_interrupted"):
        return "스캔 중단 — 부분 결과"
    return "스캔 완료"


def _render_badge_row(market, ticker_src, price_src, mode_label, cache_date, status):
    cols = st.columns(5)
    items = [
        ("시장", market),
        ("ticker 소스", ticker_src),
        ("가격 소스", price_src),
        ("모드", mode_label),
        ("캐시", f"📅 {cache_date}" if cache_date else "없음"),
    ]
    for col, (label, val) in zip(cols, items):
        col.markdown(f"**{label}**  \n`{val}`")

    phase = _scan_phase_text()
    if status == "정상":
        st.success(f"✅ 정상 수집 — KRX/FDR/PYKRX 기반 데이터 · {phase}")
    elif status == "경고":
        st.warning(f"⚠️ 캐시 모드 — [{cache_date}] 기준 최근 성공 ticker 목록 사용 · {phase}")
    else:
        st.error(f"🚨 제한 모드 — cache까지 실패해 최종 fallback 종목 기준 · {phase}")


def _render_price_flow_chart(chart_df):
    df = chart_df.copy()
    has_volume = "거래량" in df.columns and df["거래량"].sum() > 0

    if has_volume:
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.75, 0.25],
        )
    else:
        fig = make_subplots(rows=1, cols=1)

    # 상단 — 캔들스틱
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["시가"],
            high=df["고가"] if "고가" in df.columns else df["종가"],
            low=df["저가"] if "저가" in df.columns else df["종가"],
            close=df["종가"],
            increasing_line_color="#ef4444",
            decreasing_line_color="#3b82f6",
            increasing_fillcolor="#ef4444",
            decreasing_fillcolor="#3b82f6",
            name="일봉",
        ),
        row=1, col=1,
    )

    # 이동평균선 20 / 60일
    ma_styles = [
        (20,  "#a78bfa", "MA20"),   # 보라
        (60,  "#34d399", "MA60"),   # 초록
    ]
    for period, color, label in ma_styles:
        ma = df["종가"].rolling(period, min_periods=1).mean()
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=ma,
                mode="lines",
                line=dict(color=color, width=1.2),
                name=label,
                opacity=0.85,
            ),
            row=1, col=1,
        )

    # 하단 — 거래량
    if has_volume:
        is_up = df["종가"] >= df["시가"]
        vol_colors = ["#ef4444" if u else "#3b82f6" for u in is_up]
        fig.add_trace(
            go.Bar(
                x=df.index,
                y=df["거래량"],
                marker_color=vol_colors,
                name="거래량",
                opacity=0.6,
            ),
            row=2, col=1,
        )

    fig.update_layout(
        height=460,
        margin=dict(l=8, r=8, t=8, b=8),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis_rangeslider_visible=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(
        showgrid=False,
        tickformat="%m/%d",
        tickangle=0,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148, 163, 184, 0.18)",
        zeroline=False,
    )

    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _render_candidate_table(df, mobile_hint=False):
    table_df = _format_candidate_table(df)
    if table_df.empty:
        st.info("표시할 후보가 없습니다.")
        return
    if mobile_hint:
        st.html(
            '<style>.candidate-scroll-hint{display:none}'
            '@media(max-width:600px){.candidate-scroll-hint{display:block}}</style>'
            '<p class="candidate-scroll-hint">표를 좌우로 스크롤해서 나머지 열을 확인할 수 있습니다.</p>'
        )
    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        height=420,
        column_config=_candidate_column_config(),
    )


def _format_candidate_table(df):
    """후보표 공통 서식 (완료 후 후보표와 스캔 중 부분 결과 표가 같은 모양)."""
    cols = ["종목코드", "종목명", "점수", "거래량", "이유", "돌파신호"]
    table_df = df[[col for col in cols if col in df.columns]].copy()
    if table_df.empty or len(table_df.columns) < len(cols):
        return table_df

    code_col, name_col, score_col, volume_col, reason_col, signal_col = cols

    def _short_reason(value):
        if pd.isna(value):
            return ""
        text = str(value).strip()
        replacements = {
            "변동폭 과다, 변동성 주의": "변동성 주의",
            "변동폭 주의, 변동성 과다": "변동성 과다",
            "변동폭 과다, 변동성 과다": "변동성 과다",
            "박스권 안정": "박스권 안정",
        }
        if text in replacements:
            return replacements[text]
        if "," in text and len(text) > 12:
            return text.split(",")[-1].strip()
        return text if len(text) <= 18 else text[:17] + "…"

    def _short_signal(value):
        if pd.isna(value):
            return ""
        text = str(value).strip()
        replacements = {
            "○ 박스권중립": "○ 중립",
            "⚪ 박스권중립": "⚪ 중립",
            "🟡 박스권상단": "🟡 상단",
            "🔴 하단이탈임박": "🔴 하단이탈",
            "🟢 상단돌파임박": "🟢 상단돌파",
        }
        return replacements.get(text, text)

    table_df[code_col] = table_df[code_col].astype(str).str.strip().str.zfill(6)
    table_df[score_col] = pd.to_numeric(table_df[score_col], errors="coerce")
    volume = pd.to_numeric(table_df[volume_col], errors="coerce")
    table_df[volume_col] = (
        volume.astype("Int64") if METRIC_ERROR_COLUMN in df else volume.fillna(0).astype("int64")
    )
    table_df[reason_col] = table_df[reason_col].apply(_short_reason)
    table_df[signal_col] = table_df[signal_col].apply(_short_signal)
    if METRIC_ERROR_COLUMN in df:
        errors = df[METRIC_ERROR_COLUMN].fillna("")
        failed = errors.ne("")
        table_df.loc[failed, signal_col] = (
            table_df.loc[failed, signal_col] + " · 오류: " + errors[failed]
        ).str.lstrip(" ·")
    return table_df


def _candidate_column_config():
    """후보표 컬럼 폭(px). 6개 합계 600px로 기본 본문 폭(약 704px) 안에 들어가게 맞춤 (UI-06).
    헤더 클릭 정렬은 st.dataframe 기본 기능 그대로."""
    return {
        "종목코드": st.column_config.TextColumn("종목코드", width=74),
        "종목명": st.column_config.TextColumn("종목명", width=124),
        "점수": st.column_config.NumberColumn("점수", width=52, format="%d"),
        "거래량": st.column_config.NumberColumn("거래량", width=96, format="localized"),
        "이유": st.column_config.TextColumn("이유", width=138),
        "돌파신호": st.column_config.TextColumn("돌파신호", width=116),
    }



def _merge_result_rows(existing_rows, new_df):
    """partial 결과와 재개 스캔 결과를 종목코드 기준으로 병합"""
    cols = ["종목코드", "종목명", "점수", "거래량", "이유", "돌파신호"]
    frames = []

    if isinstance(existing_rows, pd.DataFrame):
        if not existing_rows.empty:
            frames.append(existing_rows.copy())
    elif existing_rows:
        frames.append(pd.DataFrame(existing_rows))

    if new_df is not None and not new_df.empty:
        frames.append(new_df.copy())

    if not frames:
        return pd.DataFrame(columns=cols)

    merged = pd.concat(frames, ignore_index=True)
    if "종목코드" in merged.columns:
        merged = merged.drop_duplicates(subset=["종목코드"], keep="last")

    for col in cols:
        if col not in merged.columns:
            merged[col] = "" if col in ["종목코드", "종목명", "이유", "돌파신호"] else 0

    if METRIC_ERROR_COLUMN in merged.columns:
        cols.append(METRIC_ERROR_COLUMN)
    return merged[cols]


def _merge_processed_tickers(existing_tickers, new_tickers):
    merged = []
    seen = set()
    for ticker in (existing_tickers or []) + (new_tickers or []):
        if ticker and ticker not in seen:
            seen.add(ticker)
            merged.append(ticker)
    return merged


def _build_chunks(tickers):
    return [tickers[i : i + CHUNK_SIZE] for i in range(0, len(tickers), CHUNK_SIZE)]


def _sync_chart_selection(scope):
    code = st.session_state["_w_chart_code"]
    st.session_state["chart_selection"] = (scope, code) if code else None


def _chart_scope():
    ss = st.session_state
    return (ss.get("scan_id"), ss.get("scan_market"), ss.get("scan_mode"))


def _chart_picker(rows):
    scope = _chart_scope()
    selection = st.session_state.get("chart_selection")
    code = selection[1] if selection and selection[0] == scope else ""
    if code and code not in rows:
        st.caption("선택한 종목이 현재 조회 범위에서 제외되어 차트 선택을 해제했습니다.")
        code = ""
    if not code:
        st.session_state["chart_selection"] = None
    if not rows:
        return ""
    if st.session_state.get("_w_chart_code") != code:
        st.session_state["_w_chart_code"] = code
    return st.selectbox(
        "차트 볼 종목 선택", ["", *rows], key="_w_chart_code",
        format_func=lambda ticker: (
            f"{ticker} · {rows[ticker]['종목명']} ({rows[ticker]['점수']}점)" if ticker else "선택하세요"
        ),
        on_change=_sync_chart_selection, args=(scope,),
    )


def _md_escape(text):
    """마크다운으로 그려지는 문구의 물결표(~)를 이스케이프. 두 개 이상이면 취소선으로 바뀌는 문제 방지 (UI-04)."""
    out = []
    prev = ""
    for ch in str(text):
        out.append("\\~" if ch == "~" and prev != "\\" else ch)
        prev = ch
    return "".join(out)


def _score_range_label(score_min, score_max):
    # 마크다운 문구(st.info/success/warning 등)에만 쓰이므로 물결표를 이스케이프해 둔다
    return _md_escape(f"{score_min}~{score_max}점")


def _current_scan_context():
    return {
        "시장": st.session_state.get("scan_market", "-"),
        "analysis_days": int(st.session_state.get("scan_days", analysis_days)),
        "score_min": int(st.session_state.get("scan_score_min", DEFAULT_FULL_THRESHOLD)),
        "score_max": int(st.session_state.get("scan_score_max", DEFAULT_SCORE_MAX)),
        "scan_date": st.session_state.get("scan_date", datetime.now().strftime("%Y-%m-%d")),
    }


def _validation_matches_context(item, context):
    return (
        str(item.get("시장", "")) == str(context["시장"])
        and int(item.get("analysis_days", -1)) == context["analysis_days"]
        and int(item.get("score_min", -1)) == context["score_min"]
        and int(item.get("score_max", -1)) == context["score_max"]
        and str(item.get("scan_date", "")) == str(context["scan_date"])
    )


def _save_validation(ticker_code, ticker_name, score, judgment):
    """validation_log에 판단 저장 — 동일 종목/스캔 조건 재클릭 시 overwrite"""
    context = _current_scan_context()
    log = st.session_state.get("validation_log", [])
    ticker_code = str(ticker_code).strip().zfill(6)
    log = [
        v for v in log
        if not (str(v.get("종목코드", "")).strip().zfill(6) == ticker_code and _validation_matches_context(v, context))
    ]
    log.append(
        {
            "종목코드": ticker_code,
            "종목명": ticker_name,
            "점수": score,
            "판단": judgment,
            **context,
        }
    )
    st.session_state["validation_log"] = log


def _get_display_score_range():
    ui_range = st.session_state.get("ui_score_range")
    if isinstance(ui_range, (list, tuple)) and len(ui_range) == 2:
        score_min = int(ui_range[0])
        score_max = int(ui_range[1])
    else:
        score_min = int(st.session_state.get("scan_score_min", DEFAULT_SCORE_MIN) or DEFAULT_SCORE_MIN)
        score_max = int(st.session_state.get("scan_score_max", DEFAULT_SCORE_MAX) or DEFAULT_SCORE_MAX)

    score_min = max(0, min(100, score_min))
    score_max = max(score_min, min(100, score_max))
    return score_min, score_max


def _scan_range_caption():
    current = _score_range_label(*_get_display_score_range())
    start = _score_range_label(
        st.session_state.get("scan_score_min", DEFAULT_SCORE_MIN),
        st.session_state.get("scan_score_max", DEFAULT_SCORE_MAX),
    )
    return f"현재 조회 범위 {current} · 시작 시 보기 범위 {start}"


def _sync_score_range():
    bounds = tuple(st.session_state["_w_score_range"])
    if bounds != st.session_state["ui_score_range"]:
        st.session_state["ui_score_range"] = bounds
        st.session_state["_range_changed"] = True


def _filter_score_range(df, score_min, score_max):
    if "점수" not in df.columns:
        return df
    return df.loc[df["점수"].between(score_min, score_max)].copy()


def _metric_error_count(df):
    if METRIC_ERROR_COLUMN not in df.columns:
        return 0
    return int(df[METRIC_ERROR_COLUMN].fillna("").ne("").sum())


def _candidate_ratio(count, scored):
    return round(count / scored * 100, 1) if scored else 0


def _get_saved_processed_tickers():
    # v11.7: 저장(commit)된 처리 목록만 사용. 진행 표시값으로 앞쪽 종목을 채워 넣지 않는다.
    return _merge_processed_tickers([], st.session_state.get("processed_tickers") or [])


def _get_attempted_count(total=None):
    if total is None:
        total = st.session_state.get("scan_total", 0) or len(
            st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers") or []
        )
    if st.session_state.get("scan_mode") == "full":
        # 전체 스캔: 저장된 처리 목록 기준 (진행 표시값 scan_progress는 화면 표시 전용)
        all_tickers = set(st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers") or [])
        processed = set(st.session_state.get("processed_tickers") or [])
        attempted = len(processed & all_tickers) if all_tickers else len(processed)
    else:
        processed = int(st.session_state.get("scan_processed", 0) or 0)
        failed = int(st.session_state.get("scan_fail", 0) or 0)
        attempted = processed + failed
    return min(int(total or 0), attempted) if total else attempted


def _is_scan_complete_by_attempts(total=None):
    if total is None:
        total = st.session_state.get("scan_total", 0) or len(
            st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers") or []
        )
    return bool(total) and _get_attempted_count(total) >= int(total)


def _clear_partial_state():
    for key, val in {
        "partial_results": [],
        "processed_tickers": [],
        "failed_tickers": [],
        "skipped_tickers": [],
        "scan_progress": 0,
        "scan_total": 0,
        "scan_processed": 0,
        "scan_fail": 0,
        "scan_running": False,
        "scan_interrupted": False,
        "scan_all_tickers": [],
        "scan_tickers": [],
        "scan_ticker_cache_date": None,
        "scan_ticker_src": "-",
        "scan_ticker_name_map": {},
        "scan_price_src": "-",
        "scan_cache_date": None,
        "scan_fallback": False,
        "scan_ratio": 0,
        "scan_threshold_used": 0,
        "scan_result_schema": None,
        "full_scan_chart": None,
        "tune_msg": None,
        "suggested_threshold": DEFAULT_FULL_THRESHOLD,
        "scan_score_min": DEFAULT_SCORE_MIN,
        "scan_score_max": DEFAULT_SCORE_MAX,
        "trigger_resume": False,
        "trigger_clear": False,
        "current_chunk_index": 0,
        "chunk_executing": False,
        "scan_stalled": False,
        "scan_integrity_errors": [],
        "scan_chunk_sources": {},
        "scan_request": None,
        "scan_transition": None,
        "scan_chunk_finished": None,
        "chart_selection": None,
    }.items():
        st.session_state[key] = val
    scan_guard.invalidate(st.session_state)
    st.session_state.pop("result", None)


def _reset_scan_state_for_new_scan():
    keys_to_clear = [
        "partial_results",
        "processed_tickers",
        "failed_tickers",
        "skipped_tickers",
        "scan_progress",
        "scan_processed",
        "scan_fail",
        "scan_interrupted",
        "scan_running",
        "chunk_executing",
        "current_chunk_index",
        "scan_all_tickers",
        "scan_tickers",
        "scan_total",
        "scan_market",
        "scan_ticker_src",
        "scan_ticker_name_map",
        "scan_ticker_cache_date",
        "scan_price_src",
        "scan_cache_date",
        "scan_fallback",
        "scan_ratio",
        "scan_threshold_used",
        "scan_result_schema",
        "full_scan_chart",
        "result",
        "tune_msg",
        "suggested_threshold",
        "trigger_resume",
        "trigger_clear",
        "scan_logs",
        "status_messages",
        "last_status",
        "price_source_msg",
        "scan_current_chunk",
        "scan_chunk_total",
        "scan_current_ticker",
        "scan_current_ticker_code",
        "scan_current_status",
        "scan_stalled",
        "scan_integrity_errors",
        "scan_heartbeat",
        "scan_chunk_sources",
        "scan_request",
        "scan_transition",
        "scan_chunk_finished",
        "chart_selection",
    ]
    scan_guard.invalidate(st.session_state)
    for key in keys_to_clear:
        st.session_state.pop(key, None)


def _prepare_new_full_scan_start(days):
    _reset_scan_state_for_new_scan()
    st.session_state["scan_days"] = days
    st.session_state["scan_date"] = datetime.now().strftime("%Y-%m-%d")
    st.session_state["scan_interrupted"] = False
    st.session_state["chunk_executing"] = False
    st.session_state["current_chunk_index"] = 0
    st.session_state["partial_results"] = []
    st.session_state["processed_tickers"] = []
    st.session_state["failed_tickers"] = []
    st.session_state["skipped_tickers"] = []
    st.session_state["scan_progress"] = 0
    st.session_state["scan_current_chunk"] = 0
    st.session_state["scan_chunk_total"] = 0
    st.session_state["scan_current_ticker"] = "-"
    st.session_state["scan_current_ticker_code"] = "-"
    st.session_state["scan_current_status"] = "새 스캔 준비"
    st.session_state["scan_id"] = uuid.uuid4().hex


def _observe_scan(market, chunk, request, phase, counts):
    return scan_observation.observe(
        st.session_state.get("scan_id"), market, chunk, request, phase, counts,
        daily_trade_cache_size if _KRX_OPEN_API_AVAILABLE else lambda: 0,
    )


def _run_full_scan(scan_market, score_min, score_max=None, request="start", days=90):
    """전체 스캔 실행/재개 공통 루틴"""
    if request == "start":
        if score_max is None:
            score_max = DEFAULT_SCORE_MAX

        with _observe_scan(scan_market, None, request, "ticker_list", lambda: (0, 0)), st.spinner(f"{scan_market} 종목 목록 수집 중..."):
            ticker_result = get_market_tickers(scan_market)

        tickers = ticker_result["tickers"]
        ticker_name_map = ticker_result.get("name_map", {})
        ticker_src = ticker_result["source"]
        ticker_logs = ticker_result["log"]
        ticker_cache_date = ticker_result.get("cache_date")
        is_fallback = _is_limited_ticker_mode(scan_market, ticker_src, len(tickers))

        for log in ticker_logs:
            if log.startswith("[INFO]"):
                st.success(log)
            elif log.startswith("[WARN]"):
                st.warning(log)
            elif log.startswith("[ERROR]"):
                st.error(log)

        if not tickers:
            st.session_state["scan_running"] = False
            st.session_state["chunk_executing"] = False
            st.error("종목 수집 전체 실패 — 잠시 후 재시도 해주세요.")
            return

        total = len(tickers)
        st.info(f"{scan_market} {total}개 종목 스캔 시작 · 현재 조회 범위 {_score_range_label(score_min, score_max)}")

        st.session_state.update(
            {
                "scan_running": True,
                "scan_market": scan_market,
                "scan_mode": "full",
                "scan_total": total,
                "scan_processed": 0,
                "scan_fail": 0,
                "scan_result_schema": FULL_RESULT_SCHEMA,
                "scan_score_min": score_min,
                "scan_score_max": score_max,
                "scan_days": days,
                "scan_date": datetime.now().strftime("%Y-%m-%d"),
                "scan_ticker_src": ticker_src,
                "scan_ticker_name_map": ticker_name_map,
                "scan_ticker_cache_date": ticker_cache_date,
                "scan_all_tickers": tickers,
                "scan_tickers": tickers,
                "scan_price_src": "-",
                "scan_cache_date": ticker_cache_date,
                "scan_fallback": is_fallback,
                "partial_results": [],
                "processed_tickers": [],
                "failed_tickers": [],
                "skipped_tickers": [],
                "scan_progress": 0,
                "scan_interrupted": False,
                "current_chunk_index": 0,
                "scan_stalled": False,
                "scan_integrity_errors": [],
            }
        )
        st.session_state.pop("result", None)

    if st.session_state.get("scan_result_schema") != FULL_RESULT_SCHEMA:
        return

    score_min = st.session_state.get("scan_score_min", score_min)
    if score_max is None:
        score_max = st.session_state.get("scan_score_max", DEFAULT_SCORE_MAX)
    else:
        score_max = st.session_state.get("scan_score_max", score_max)

    tickers = st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers") or []
    ticker_src = st.session_state.get("scan_ticker_src", "-")
    ticker_name_map = st.session_state.get("scan_ticker_name_map", {})
    ticker_cache_date = st.session_state.get("scan_ticker_cache_date")
    is_fallback = st.session_state.get("scan_fallback", False)
    partial_rows = st.session_state.get("partial_results") or []
    processed_tickers_base = _get_saved_processed_tickers()

    if not tickers:
        st.session_state["scan_running"] = False
        st.session_state["chunk_executing"] = False
        st.error("이어달리기 실패 — 저장된 ticker 목록이 없습니다. 새 스캔을 시작해주세요.")
        return

    total = len(tickers)
    chunks = _build_chunks(tickers)
    st.session_state["scan_chunk_total"] = len(chunks)
    processed_lookup = set(processed_tickers_base)
    remaining_tickers = [ticker for ticker in tickers if ticker not in processed_lookup]

    # v11.7: 저장된 index 대신 '처리 안 된 종목이 남은 첫 chunk'를 실행 대상으로 삼는다.
    current_chunk_index = len(chunks)
    current_chunk = []
    for idx, chunk in enumerate(chunks):
        pending = [ticker for ticker in chunk if ticker not in processed_lookup]
        if pending:
            current_chunk_index = idx
            current_chunk = pending
            break
    st.session_state["current_chunk_index"] = current_chunk_index

    if not remaining_tickers:
        scan_guard.invalidate(st.session_state)
        final_df = _apply_ticker_name_map(_merge_result_rows(partial_rows, None), ticker_name_map)
        processed_total = int(st.session_state.get("scan_processed", 0) or 0)
        fail_total = int(st.session_state.get("scan_fail", 0) or 0)
        st.session_state.update(
            _completed_state_updates(
                final_df, total, processed_total, fail_total, processed_tickers_base, chunks,
                scan_market, ticker_src, ticker_name_map, is_fallback,
                st.session_state.get("scan_price_src", "-"), st.session_state.get("scan_cache_date"),
                score_min, score_max, tickers,
            )
        )
        st.rerun()

    # v11.7: 이 chunk 실행 전용 토큰 발급. 살아 있는 다른 실행이 있으면 시작하지 않는다.
    exec_token = scan_guard.begin(st.session_state)
    if exec_token is None:
        st.info("이미 다른 실행이 진행 중입니다. 중복 실행을 막기 위해 이번 요청은 건너뜁니다.")
        return

    try:
        _execute_chunk(
            exec_token, tickers, chunks, current_chunk, current_chunk_index, total,
            processed_tickers_base, partial_rows, ticker_name_map, ticker_src, ticker_cache_date,
            is_fallback, scan_market, score_min, score_max, days, request,
        )
    finally:
        # 정상 종료·예외·Streamlit 재실행 중단(BaseException) 모두 여기서 '살아 있는 실행'에서 뺀다.
        # 끊긴 경우 세션에는 chunk_executing=True와 토큰이 남아 다음 실행에서 멈춤 의심으로 감지된다.
        scan_guard.end(exec_token)


def _completed_state_updates(
    final_df, total, processed_total, fail_total, processed_tickers, chunks,
    scan_market, ticker_src, ticker_name_map, is_fallback, price_src, cache_date,
    score_min, score_max, tickers,
):
    return {
        "result": final_df,
        "scan_total": total,
        "scan_processed": processed_total,
        "scan_fail": fail_total,
        "scan_mode": "full",
        "scan_fallback": is_fallback,
        "scan_market": scan_market,
        "scan_ticker_src": ticker_src,
        "scan_ticker_name_map": ticker_name_map,
        "scan_price_src": price_src,
        "scan_cache_date": cache_date,
        "scan_score_min": score_min,
        "scan_score_max": score_max,
        "scan_running": False,
        "scan_interrupted": False,
        "scan_stalled": False,
        "chunk_executing": False,
        "scan_current_status": "스캔 완료",
        "scan_chunk_finished": True,
        "scan_current_chunk": len(chunks),
        "scan_chunk_total": len(chunks),
        "scan_current_ticker": "-",
        "scan_current_ticker_code": "-",
        "partial_results": final_df.to_dict("records"),
        "processed_tickers": processed_tickers,
        "scan_progress": total,
        "scan_all_tickers": tickers,
        "scan_tickers": tickers,
        "current_chunk_index": len(chunks),
    }


def _check_count_integrity(processed_total, fail_total, processed_tickers):
    """정상 + 실패 == 처리 목록 길이 (chunk마다 검사). 어긋나면 기록하고 화면에 알린다."""
    if processed_total + fail_total == len(processed_tickers):
        return True
    st.session_state.setdefault("scan_integrity_errors", []).append(
        f"정상 {processed_total} + 실패 {fail_total} != 처리 {len(processed_tickers)}"
    )
    return False


def _execute_chunk(
    exec_token, tickers, chunks, current_chunk, current_chunk_index, total,
    processed_tickers_base, partial_rows, ticker_name_map, ticker_src, ticker_cache_date,
    is_fallback, scan_market, score_min, score_max, days, request,
):
    chunk_no = current_chunk_index + 1
    prior_finished = st.session_state.get("scan_chunk_finished") is True
    transition = None if request == "auto" and not prior_finished else request
    if not scan_guard.commit(
        st.session_state,
        exec_token,
        {
            "scan_current_chunk": current_chunk_index + 1,
            "scan_chunk_total": len(chunks),
            "scan_current_status": "가격 데이터 소스 확인 중",
            "scan_request": request,
            "scan_transition": transition,
            "scan_chunk_finished": None,
            "scan_current_ticker": "-",
            "scan_current_ticker_code": "-",
        },
    ):
        return

    if transition == "auto":
        st.info(f"정상 자동 진행 — 묶음 {chunk_no} / {len(chunks)}")
    elif transition == "resume":
        st.success(f"수동 재개 — 저장 지점부터 묶음 {chunk_no} / {len(chunks)}")
    else:
        st.info(f"묶음 {chunk_no} / {len(chunks)} 분석 준비")
    st.caption(_scan_range_caption())

    progress_offset = len(processed_tickers_base)
    processed_now = progress_offset
    saved_now = progress_offset
    _render_live_metrics(chunk_no, len(chunks), processed_now, total, saved_now, "-", "소스 확인")
    delay_notice = st.empty()
    delay_notice.caption(PRICE_DELAY_HINT)

    def counts():
        return processed_now, saved_now

    scan_date = datetime.fromisoformat(st.session_state.get("scan_date", datetime.now().date().isoformat()))
    start = (scan_date - timedelta(days=days)).strftime("%Y%m%d")
    end = (scan_date - timedelta(days=1)).strftime("%Y%m%d")
    engine_start = (scan_date - timedelta(days=120)).strftime("%Y%m%d")
    try:
        with _observe_scan(scan_market, chunk_no, request, "price_probe", counts), st.spinner("가격 데이터 소스 확인 중..."):
            price_info = get_price_source_for_scan(current_chunk, start, end, market=scan_market)
    except Exception as e:
        if scan_guard.finish(
            st.session_state,
            exec_token,
            {"scan_running": False, "scan_interrupted": True, "scan_current_status": "가격 소스 확인 오류", "scan_chunk_finished": False},
        ):
            st.error(f"가격 데이터 소스 확인 중 오류: {e}")
        return

    if price_info.get("log"):
        latest_price_log = price_info["log"][-1]
        if latest_price_log.startswith("[WARN]"):
            st.warning(latest_price_log)
        elif latest_price_log.startswith("[ERROR]"):
            st.warning(latest_price_log)
        else:
            st.info(latest_price_log)
        with st.expander("상세 로그 보기", expanded=False):
            for log in price_info["log"][-3:]:
                st.caption(log)

    price_src = price_info["source"]
    price_cache_date = price_info.get("cache_date")
    cache_date = ticker_cache_date or price_cache_date
    source_history = dict(st.session_state.get("scan_chunk_sources", {}))
    prior_sources = source_history.get(chunk_no, ())
    if not prior_sources or prior_sources[-1] != price_src:
        source_history[chunk_no] = (*prior_sources, price_src)

    if not scan_guard.commit(
        st.session_state,
        exec_token,
        {
            "scan_running": True,
            "scan_interrupted": False,
            "scan_stalled": False,
            "scan_price_src": price_src,
            "scan_chunk_sources": source_history,
            "scan_current_status": "스캔 진행 중",
            "scan_cache_date": cache_date,
            "scan_market": scan_market,
            "scan_mode": "full",
            "scan_score_min": score_min,
            "scan_score_max": score_max,
            "scan_total": total,
            "scan_all_tickers": tickers,
            "scan_tickers": tickers,
            "processed_tickers": processed_tickers_base,
            "current_chunk_index": current_chunk_index,
        },
    ):
        return

    processed_base = int(st.session_state.get("scan_processed", 0) or 0)
    fail_base = int(st.session_state.get("scan_fail", 0) or 0)
    _render_live_metrics(chunk_no, len(chunks), processed_now, total, saved_now, price_src, "분석 중")
    previous_callback = None

    progress_bar = st.progress(progress_offset / total if total else 0)
    status_text = st.empty()

    def update_progress(current, inner_total, name):
        nonlocal processed_now, previous_callback
        # 무효화된 실행이면 즉시 중단 (저장하지 않음)
        if not scan_guard.heartbeat(st.session_state, exec_token):
            raise scan_guard.StaleRunError()
        absolute_current = progress_offset + current
        ticker_code = current_chunk[current - 1] if 0 < current <= len(current_chunk) else "-"
        st.session_state["scan_current_ticker"] = name
        st.session_state["scan_current_ticker_code"] = ticker_code
        st.session_state["scan_current_status"] = "스캔 진행 중"
        st.session_state["scan_progress"] = min(total, absolute_current)  # 화면 표시용
        processed_now = absolute_current - 1
        progress_bar.progress(processed_now / total)
        status_text.text(f"({absolute_current} / {total}) {name}")
        now = time.perf_counter()
        if previous_callback is not None:
            kst_time = datetime.fromtimestamp(time.time(), KST).strftime("%H:%M:%S")
            delay_notice.caption(f"직전 구간 {now - previous_callback:.2f}초 · 마지막 갱신 {kst_time} KST (Asia/Seoul)")
        previous_callback = now
        _render_live_metrics(chunk_no, len(chunks), processed_now, total, saved_now, price_src, "분석 중")

    def save_partial_state(partial_rows, processed_count, fail_count, current_index, total, processed_tickers):
        nonlocal processed_now, saved_now
        # 결과 행·처리 목록·정상/실패 수를 한 번에(같은 시점 값으로) 저장 → 끊겨도 서로 어긋나지 않음
        current_rows = st.session_state.get("partial_results") or []
        merged_df = _apply_ticker_name_map(
            _merge_result_rows(current_rows, pd.DataFrame(partial_rows)),
            ticker_name_map,
        )
        merged_processed_tickers = _merge_processed_tickers(processed_tickers_base, processed_tickers)
        committed = scan_guard.commit(
            st.session_state,
            exec_token,
            {
                "partial_results": merged_df.to_dict("records"),
                "processed_tickers": merged_processed_tickers,
                "scan_processed": processed_base + processed_count,
                "scan_fail": fail_base + fail_count,
                "scan_progress": min(len(tickers), len(merged_processed_tickers)),
                "scan_total": len(tickers),
            },
        )
        if not committed:
            raise scan_guard.StaleRunError()

        saved_now = min(len(tickers), len(merged_processed_tickers))
        processed_now = saved_now
        _render_live_metrics(chunk_no, len(chunks), processed_now, len(tickers), saved_now, price_src, "분석 중")

    try:
        with _observe_scan(scan_market, chunk_no, request, "analysis", counts):
            df_chunk, processed_count_chunk, fail_count_chunk, processed_tickers_chunk = run_scan(
                tickers=current_chunk,
                progress_callback=update_progress,
                store_all_scores=True,
                price_date_range=(engine_start, end),
                price_source_info=price_info,
                partial_callback=save_partial_state,
                save_every=5,
            )
    except scan_guard.StaleRunError:
        # 이미 새 실행이 시작됐거나 스캔이 초기화됨 → 아무것도 저장하지 않고 조용히 종료
        return
    except Exception as e:
        if scan_guard.finish(
            st.session_state,
            exec_token,
            {"scan_running": False, "scan_interrupted": True, "scan_current_status": "스캔 오류", "scan_chunk_finished": False},
        ):
            st.error(f"스캔 중 오류: {e}")
        return

    merged_processed_tickers = _merge_processed_tickers(processed_tickers_base, processed_tickers_chunk)
    processed_total = processed_base + processed_count_chunk
    fail_total = fail_base + fail_count_chunk
    _check_count_integrity(processed_total, fail_total, merged_processed_tickers)
    current_rows = st.session_state.get("partial_results") or []
    df_chunk = _apply_ticker_name_map(df_chunk, ticker_name_map)
    merged_df = _apply_ticker_name_map(_merge_result_rows(current_rows, df_chunk), ticker_name_map)
    merged_lookup = set(merged_processed_tickers)
    remaining_after_chunk = [ticker for ticker in tickers if ticker not in merged_lookup]

    progress_bar.progress(len(merged_lookup & set(tickers)) / total if total else 0)
    status_text.text(f"묶음 {chunk_no} / {len(chunks)} 완료")
    delay_notice.empty()

    if not remaining_after_chunk:
        completed = scan_guard.finish(
            st.session_state,
            exec_token,
            _completed_state_updates(
                merged_df, total, processed_total, fail_total, merged_processed_tickers, chunks,
                scan_market, ticker_src, ticker_name_map, is_fallback, price_src, cache_date,
                score_min, score_max, tickers,
            ),
        )
        if completed:
            # 이 실행의 화면은 '실행 중'으로 이미 그려졌으므로 완료 상태로 한 번 다시 그린다.
            st.rerun()
        return

    next_chunk_index = current_chunk_index + 1
    finished = scan_guard.finish(
        st.session_state,
        exec_token,
        {
            "scan_total": total,
            "scan_processed": processed_total,
            "scan_fail": fail_total,
            "scan_mode": "full",
            "scan_fallback": is_fallback,
            "scan_market": scan_market,
            "scan_ticker_src": ticker_src,
            "scan_ticker_name_map": ticker_name_map,
            "scan_price_src": price_src,
            "scan_cache_date": cache_date,
            "scan_score_min": score_min,
            "scan_score_max": score_max,
            "scan_running": True,
            "scan_interrupted": False,
            "scan_stalled": False,
            "scan_current_status": "다음 chunk 대기",
            "scan_chunk_finished": True,
            "scan_current_chunk": next_chunk_index,
            "scan_chunk_total": len(chunks),
            "scan_current_ticker": "-",
            "scan_current_ticker_code": "-",
            "partial_results": merged_df.to_dict("records"),
            "processed_tickers": merged_processed_tickers,
            "scan_progress": len(merged_lookup & set(tickers)),
            "scan_all_tickers": tickers,
            "scan_tickers": tickers,
            "current_chunk_index": next_chunk_index,
        },
    )
    if finished:
        st.rerun()


# ── 화면 구성 ──────────────────────────────────────────────────
st.title("박스권 스캐너 컨트롤룸")

# ── 사이드바 ───────────────────────────────────────────────────
st.sidebar.header("스캔 설정")
market_choice = st.sidebar.selectbox(
    "시장 선택",
    ["KOSPI", "KOSDAQ", "ALL"],
    index=0,
    help="KOSPI / KOSDAQ / ALL(전체 병합)",
)
scan_mode = st.sidebar.radio(
    "스캔 모드",
    ["⚡ 빠른 스캔 (후보군)", "🔍 전체 스캔 (전종목)"],
    index=0,
)
is_full_scan = scan_mode.startswith("🔍")

analysis_days = 95

if is_full_scan:
    market_label = {"KOSPI": "코스피", "KOSDAQ": "코스닥", "ALL": "전체(KOSPI+KOSDAQ)"}.get(
        market_choice, market_choice
    )
    st.sidebar.info(f"{market_label} 전종목 스캔\n소요 시간: 수 분 예상")
    score_min, score_max = _get_display_score_range()
    if st.session_state.get("_w_score_range") != (score_min, score_max):
        st.session_state["_w_score_range"] = (score_min, score_max)
    st.sidebar.slider(
        "박스권 점수 범위", min_value=0, max_value=100, step=5,
        key="_w_score_range", on_change=_sync_score_range,
        help="이 범위에 해당하는 박스권 점수 종목만 표시합니다.",
    )
    st.sidebar.caption(_md_escape(f"현재 범위: {score_min} ~ {score_max}점 | 목표 비율: {RATIO_LOW} ~ {RATIO_HIGH}%"))
    if st.session_state.get("scan_mode") == "full" and st.session_state.get("scan_total"):
        st.sidebar.caption(_scan_range_caption())
    if st.session_state.get("scan_running") or st.session_state.get("scan_interrupted"):
        st.sidebar.info("범위를 바꾸면 실행 상태에 따라 스캔이 잠시 중단되거나 이어서 진행될 수 있습니다.")
    st.caption(_md_escape(f"🔍 전체 스캔 모드 ({market_choice}) — 점수 범위: {score_min} ~ {score_max}점"))
else:
    top_n = st.sidebar.slider("후보군 종목 수", min_value=15, max_value=100, value=50, step=5)
    st.caption(f"⚡ 빠른 스캔 모드 ({market_choice}) — 거래량 상위 후보군 분석")
    score_min = DEFAULT_FULL_THRESHOLD
    score_max = 100

# ── 복구/이어달리기 화면 ─────────────────────────────────────
# v11.8(UX-02): 화면 조작으로 새 실행이 시작되면 Streamlit(fastReruns)은 이전 실행에 중지를 요청하지만,
#   이전 실행은 느린 시세 조회가 끝나 다음 확인 지점에 닿아야 멈추고 토큰을 반납한다.
#   그 전에 멈춤 확인을 하면 '아직 실행 중'으로 보여 화면이 '스캔 중'으로 굳는다(실전 V2에서 관찰, 로컬 재현).
#   토큰이 살아 있고 진행 갱신이 최근이면, 이전 실행이 반납할 때까지 잠시 기다린 뒤 확인한다.
PREV_RUN_WAIT_SECONDS = 30


def _wait_for_previous_run_to_release():
    ss = st.session_state
    token = ss.get("scan_exec_token")
    if not ss.get("chunk_executing") or not scan_guard.is_live(token):
        return
    age = scan_guard.heartbeat_age(ss)
    if age is None or age > scan_guard.STALL_SECONDS:
        return  # 오래 갱신이 없으면 기존 멈춤 판정에 맡김
    deadline = time.time() + PREV_RUN_WAIT_SECONDS
    with st.spinner("이전 실행을 정리하는 중입니다… (처리 중이던 종목 조회가 끝나면 멈춤 여부를 확인합니다)"):
        while time.time() < deadline and scan_guard.is_live(token):
            time.sleep(0.2)


_wait_for_previous_run_to_release()

# v11.7: 실행 중 표시인데 그 실행이 이미 끊겼으면(화면 재실행·중지 등) 멈춤 의심으로 전환
if scan_guard.detect_stall(st.session_state):
    scan_guard.mark_stalled(st.session_state)

_saved_processed_tickers = _get_saved_processed_tickers()
_resume_total = st.session_state.get("scan_total", 0) or len(
    st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers") or []
)
_resume_progress = _get_attempted_count(_resume_total)
_scan_completed_by_attempts = _is_scan_complete_by_attempts(_resume_total)
if _scan_completed_by_attempts:
    _completed_rows = st.session_state.get("partial_results") or []
    if "result" not in st.session_state and _completed_rows:
        st.session_state["result"] = _apply_ticker_name_map(
            _merge_result_rows(_completed_rows, None),
            st.session_state.get("scan_ticker_name_map", {}),
        )
    scan_guard.invalidate(st.session_state)
    st.session_state["scan_running"] = False
    st.session_state["scan_interrupted"] = False
    st.session_state["scan_stalled"] = False
    st.session_state["chunk_executing"] = False
    st.session_state["scan_progress"] = _resume_total
    st.session_state["scan_current_status"] = "스캔 완료"
    st.session_state["scan_current_ticker"] = "-"
    st.session_state["scan_current_ticker_code"] = "-"
    st.session_state["processed_tickers"] = _get_saved_processed_tickers()
    _resume_progress = _resume_total

legacy_full_result = (
    st.session_state.get("scan_mode") == "full"
    and st.session_state.get("scan_result_schema") != FULL_RESULT_SCHEMA
)
if legacy_full_result and _resume_total and not _scan_completed_by_attempts:
    scan_guard.invalidate(st.session_state)
    st.session_state.update(
        scan_running=False, chunk_executing=False, scan_interrupted=True, trigger_resume=False,
    )
    st.warning("이전 저장 형식의 전체 스캔은 이어서 실행할 수 없습니다. 전체 스캔을 새로 시작해 주세요.")

show_resume_ui = (
    not legacy_full_result
    and bool(st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers"))
    and _resume_total > 0
    and st.session_state.get("scan_interrupted") is True
    and st.session_state.get("scan_running") is False
    and _resume_progress < _resume_total
    and (_resume_progress > 0 or st.session_state.get("scan_stalled") is True)
    and not _scan_completed_by_attempts
)

_resume_slot = st.empty()
if not show_resume_ui:
    _resume_slot.empty()
    resume_btn = clear_partial_btn = False
else:
  with _resume_slot.container():
      _prog = _resume_progress
      _total = _resume_total
      st.caption(_scan_range_caption())
      if st.session_state.get("scan_stalled"):
          st.warning(
              f"⚠️ 스캔이 멈춘 것으로 보입니다 (화면 재실행 등으로 실행이 끊김). "
              f"저장된 진행: {_prog} / {_total} 종목. "
              "이어달리기를 누르면 저장된 지점부터 다시 시작합니다. 이미 처리한 종목은 다시 세지 않습니다."
          )
      else:
          st.warning(
              f"⚠️ 이전 스캔이 중단되었거나 앱이 재실행되었습니다. "
              f"현재 진행: {_prog} / {_total} 종목. "
              "아래는 저장된 중간 결과입니다. 이어서 확인하거나 다시 스캔할 수 있습니다."
          )
      st.info(f"부분 결과 {len(st.session_state.get('partial_results', []))}건 복원됨 — 현재까지 {_prog} / {_total} 종목 기준입니다.")
      col_resume, col_clear = st.columns([1, 1])
      with col_resume:
          resume_btn = st.button("▶️ 이어서 스캔 재개", width="stretch")
      with col_clear:
          clear_partial_btn = st.button(
              "🧹 중간 결과 비우기",
              width="stretch",
              disabled=bool(st.session_state.get("scan_running")),
          )

      if clear_partial_btn:
          st.session_state["trigger_clear"] = True

      if resume_btn and not st.session_state.get("chunk_executing"):
          if _is_scan_complete_by_attempts(_resume_total):
              st.info("이미 완료된 스캔입니다.")
              st.session_state["scan_running"] = False
              st.session_state["scan_interrupted"] = False
              st.session_state["chunk_executing"] = False
              st.session_state["scan_progress"] = _resume_total
              st.session_state["scan_current_status"] = "스캔 완료"
              st.session_state["scan_current_ticker"] = "-"
              st.session_state["scan_current_ticker_code"] = "-"
          else:
              st.session_state["trigger_resume"] = True

range_changed = st.session_state.pop("_range_changed", False)

# ── 스캔 버튼 ──────────────────────────────────────────────────
btn_label = f"🔍 {market_choice} 전체 스캔 시작" if is_full_scan else f"⚡ {market_choice} 빠른 스캔 시작"
is_scan_busy = bool(st.session_state.get("scan_running") or st.session_state.get("chunk_executing"))
# v11.8: 상태 패널·실행 영역·결과 영역은 각각 슬롯 하나. 이번 실행에서 쓰지 않으면 비운다.
_status_slot = st.empty()
scan_start_clicked = st.button(btn_label, width="stretch", disabled=is_scan_busy)
_exec_slot = st.empty()
_results_slot = st.empty()
_exec_request = None
_exec_slot_used = False

if scan_start_clicked:
    if is_full_scan:
        _prepare_new_full_scan_start(analysis_days)
        _exec_request = "start"
    else:
      _exec_slot_used = True
      with _exec_slot.container():
          st.session_state["scan_days"] = analysis_days
          st.session_state["scan_date"] = datetime.now().strftime("%Y-%m-%d")
          with st.spinner("분석 중..."):
              try:
                  today_str = _get_date(1)
                  tickers = None

                  if _KRX_AVAILABLE:
                      try:
                          krx_market = "KOSDAQ" if market_choice == "KOSDAQ" else "KOSPI"
                          top_df = krx_stock.get_market_trading_volume_by_ticker(today_str, market=krx_market)
                          if top_df is not None and not top_df.empty:
                              tickers = [
                                  str(t).zfill(6)
                                  for t in top_df.sort_values("거래량", ascending=False).head(top_n).index.tolist()
                              ]
                      except Exception:
                          pass

                  if not tickers:
                      fb = FALLBACK_KOSDAQ if market_choice == "KOSDAQ" else FALLBACK_KOSPI
                      tickers = fb

                  if market_choice == "ALL" and _KRX_AVAILABLE:
                      try:
                          tickers_k = []
                          tickers_q = []
                          for mkt, store in [("KOSPI", tickers_k), ("KOSDAQ", tickers_q)]:
                              td = krx_stock.get_market_trading_volume_by_ticker(today_str, market=mkt)
                              if td is not None and not td.empty:
                                  store += [
                                      str(t).zfill(6)
                                      for t in td.sort_values("거래량", ascending=False).head(top_n // 2).index.tolist()
                                  ]
                          merged = list(dict.fromkeys(tickers_k + tickers_q))
                          merged.sort()
                          tickers = merged if merged else tickers
                      except Exception:
                          pass

                  start = _get_date(analysis_days)
                  end = _get_date(1)
                  ticker_name_map = _build_ticker_name_map(tickers, market_choice)
                  price_info = get_price_source_for_scan(tickers, start, end, market=market_choice)

                  df, processed_count, fail_count, _ = run_scan(
                      tickers=tickers,
                      score_threshold=FAST_SCORE_THRESHOLD,
                      price_source_info=price_info,
                  )
                  df = _apply_ticker_name_map(df, ticker_name_map)
                  ratio = round(len(df) / processed_count * 100, 1) if processed_count > 0 else 0

                  st.session_state.update(
                      {
                          "result": df,
                          "scan_total": len(tickers),
                          "scan_processed": processed_count,
                          "scan_fail": fail_count,
                          "scan_mode": "fast",
                          "chart_selection": None,
                          "scan_result_schema": None,
                          "scan_fallback": False,
                          "scan_market": market_choice,
                          "scan_ticker_src": "PYKRX",
                          "scan_ticker_name_map": ticker_name_map,
                          "scan_price_src": price_info["source"],
                          "scan_current_status": "빠른 스캔 완료",
                          "scan_cache_date": price_info.get("cache_date"),
                          "scan_ratio": ratio,
                          "scan_threshold_used": FAST_SCORE_THRESHOLD,
                          "tune_msg": None,
                          "suggested_threshold": DEFAULT_FULL_THRESHOLD,
                          "scan_score_min": FAST_SCORE_THRESHOLD,
                          "scan_score_max": 100,
                          "scan_days": analysis_days,
                          "scan_date": st.session_state.get("scan_date", datetime.now().strftime("%Y-%m-%d")),
                          "partial_results": [],
                          "processed_tickers": [],
                          "scan_all_tickers": [],
                          "scan_tickers": [],
                          "scan_progress": 0,
                          "scan_running": False,
                          "scan_interrupted": False,
                          "current_chunk_index": 0,
                          "chunk_executing": False,
                      }
                  )
              except Exception as e:
                  st.session_state["scan_running"] = False
                  st.session_state["scan_interrupted"] = False
                  st.session_state["partial_results"] = []
                  st.session_state["processed_tickers"] = []
                  st.session_state["scan_all_tickers"] = []
                  st.session_state["scan_tickers"] = []
                  st.session_state["scan_progress"] = 0
                  st.session_state["current_chunk_index"] = 0
                  st.session_state["chunk_executing"] = False
                  st.error(f"오류 발생: {e}")

if st.session_state.get("trigger_clear"):
    st.session_state["trigger_clear"] = False
    st.session_state["trigger_resume"] = False
    _clear_partial_state()
    _exec_slot.info("중간 결과를 비웠습니다. 새 스캔을 시작할 수 있습니다.")
    _exec_slot_used = True

if st.session_state.get("trigger_resume"):
    st.session_state["trigger_resume"] = False
    if _is_scan_complete_by_attempts():
        _exec_slot.info("이미 완료된 스캔입니다.")
        _exec_slot_used = True
        st.session_state["scan_running"] = False
        st.session_state["scan_interrupted"] = False
        st.session_state["chunk_executing"] = False
        st.session_state["scan_progress"] = st.session_state.get("scan_total", 0)
        st.session_state["scan_current_status"] = "스캔 완료"
        st.session_state["scan_current_ticker"] = "-"
        st.session_state["scan_current_ticker_code"] = "-"
    else:
        _exec_request = "resume"

if (
    _exec_request is None
    and st.session_state.get("scan_running")
    and (st.session_state.get("scan_all_tickers") or st.session_state.get("scan_tickers"))
    and not st.session_state.get("chunk_executing")
    and not _is_scan_complete_by_attempts()
    and not st.session_state.get("trigger_clear")
    and not st.session_state.get("trigger_resume")
):
    _exec_request = "auto"

if _exec_request:
    # 실행 중: 상태 패널은 실시간 갱신용, 결과 슬롯은 '현재 스캔 부분 결과' 단일 요소로 덮어씀
    _render_scan_status_panel(is_running=True, slot=_status_slot)
    if range_changed:
        market = st.session_state.get("scan_market", market_choice)
        with _observe_scan(
            market, None, "view", "score_filter",
            lambda: (len(_get_saved_processed_tickers()), len(_get_saved_processed_tickers())),
        ):
            _render_scanning_results(_results_slot)
        range_changed = False
    else:
        _render_scanning_results(_results_slot)
    _resume_slot.empty()  # 재개·새 스캔 실행 중에는 멈춤 경고·이어달리기 버튼을 내린다
    _exec_slot_used = True
    with _exec_slot.container():
        if _exec_request == "start":
            _run_full_scan(
                scan_market=market_choice,
                score_min=score_min,
                score_max=score_max,
                request=_exec_request,
                days=analysis_days,
            )
        else:
            _run_full_scan(
                scan_market=st.session_state.get("scan_market", market_choice),
                score_min=st.session_state.get("scan_score_min", DEFAULT_FULL_THRESHOLD),
                score_max=st.session_state.get("scan_score_max", DEFAULT_SCORE_MAX),
                request=_exec_request,
                days=st.session_state.get("scan_days", 90),
            )
    # 여기 도달 = 실행이 rerun 없이 끝남(거절·오류). 아래에서 일반 화면으로 다시 그린다.

if not _exec_slot_used:
    _exec_slot.empty()
if st.session_state.get("scan_running") or st.session_state.get("chunk_executing"):
    _render_scan_status_panel(is_running=True, slot=_status_slot)
elif _scan_completed_for_status():
    _render_scan_status_panel(is_running=False, slot=_status_slot)
else:
    _status_slot.empty()

# ── 결과 표시 ──────────────────────────────────────────────────
# v11.8: 결과 영역 전체를 슬롯 하나에 담는다. 스캔 실행 중에는 이 슬롯을 단일 요소(현재 스캔 부분 결과 표)로
#        덮어써서 이전 스캔의 TOP5·표·차트 잔상이 남지 않게 한다 (UI-01).
view_observation = nullcontext()
if range_changed and st.session_state.get("scan_mode") == "full":
    saved = len(_get_saved_processed_tickers())
    view_observation = _observe_scan(
        st.session_state.get("scan_market", "KOSPI"), None, "view", "score_filter", lambda: (saved, saved),
    )
with view_observation, _results_slot.container():
    _is_partial = False
    if (
        (st.session_state.get("scan_running") or st.session_state.get("scan_interrupted"))
        and st.session_state.get("partial_results")
    ):
        display_df = pd.DataFrame(st.session_state["partial_results"])
        _is_partial = True
    elif "result" in st.session_state:
        display_df = st.session_state["result"]
    elif st.session_state.get("partial_results"):
        display_df = pd.DataFrame(st.session_state["partial_results"])
        _is_partial = True
    else:
        display_df = None

    if display_df is not None:
        mode = st.session_state.get("scan_mode", "fast")
        df = _apply_ticker_name_map(display_df.copy(), st.session_state.get("scan_ticker_name_map", {}))
        display_score_min, display_score_max = _get_display_score_range()
        score_range_label = _score_range_label(display_score_min, display_score_max)
        full_scores = mode == "full" and st.session_state.get("scan_result_schema") == FULL_RESULT_SCHEMA
        metric_errors = _metric_error_count(df)
        if mode == "full":
            df = _filter_score_range(df, display_score_min, display_score_max)
        scanned = st.session_state.get("scan_total", 0)
        processed = st.session_state.get("scan_processed", 0)
        fail = st.session_state.get("scan_fail", 0)
        is_fb = st.session_state.get("scan_fallback", False)
        ratio_denominator = processed + metric_errors if full_scores else processed
        ratio = _candidate_ratio(len(df), ratio_denominator)
        suggested, tune_msg = (None, None)
        if mode == "full":
            suggested, tune_msg = calc_suggested_threshold(display_score_min, ratio)
        found = len(df)
        market = st.session_state.get("scan_market", "KOSPI")
        ticker_src = st.session_state.get("scan_ticker_src", "-")
        price_src = st.session_state.get("scan_price_src", "-")
        cache_date = st.session_state.get("scan_cache_date")
        mode_label = "전체 스캔" if mode == "full" else "빠른 스캔"
        status = _source_status(ticker_src, price_src, is_fb, cache_date)

        st.divider()
        sources = {
            source
            for chunk_sources in st.session_state.get("scan_chunk_sources", {}).values()
            for source in chunk_sources
        } if mode == "full" else set()
        price_label = "혼합" if not _is_partial and len(sources) > 1 else price_src
        _render_badge_row(market, ticker_src, price_label, mode_label, cache_date, status)
        st.divider()

        # UI-05: 값은 짧게(천 단위 구분), 후보 비율은 보조 줄(delta)로 분리해 잘리지 않게
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("총 대상", f"{int(scanned or 0):,}개")
        col2.metric("정상 처리", f"{int(processed or 0):,}개")
        col3.metric("실패/스킵", f"{int(fail or 0):,}개")
        col4.metric("박스권 후보", f"{found:,}개", delta=f"비율 {ratio}%", delta_color="off", delta_arrow="off")
        if mode == "full":
            st.caption(_scan_range_caption())
            denominator_label = "점수" if full_scores else "정상 처리"
            col4.caption(f"{denominator_label} {ratio_denominator:,}개 기준")

        if mode == "full" and not full_scores:
            st.warning("이전 저장 형식의 결과입니다. 최초 하한보다 낮은 후보를 보려면 새 전체 스캔이 필요합니다.")
        if metric_errors:
            st.warning(
                f"부가 지표 오류 {metric_errors}개는 실패/스킵에 포함됩니다. "
                "계산된 점수는 보존하며, 후보 비율의 분모는 점수가 있는 종목 수입니다."
            )

        if tune_msg and not _is_partial:
            if mode == "full" and ratio > RATIO_HIGH:
                # UI-04: 굵게(**) 뒤에 바로 한글이 붙으면 별표가 그대로 보이므로 띄어 쓰고,
                #        '현재 범위'는 실제 설정 범위로 표시
                st.warning(
                    _md_escape(
                        f"현재 후보 비율: **{ratio}%** (목표 {RATIO_LOW}~{RATIO_HIGH}%)\n\n"
                        f"현재 설정 범위 {display_score_min}~{display_score_max}점은 후보가 많을 수 있습니다. "
                        "실전 검토는 **70~80점**, 넓게 관찰은 **60~80점** 범위를 추천합니다."
                    )
                )
                distribution_rows = _score_band_distribution(df, scanned or processed)
                if distribution_rows:
                    st.dataframe(pd.DataFrame(distribution_rows), width="stretch", hide_index=True)
                    st.caption("분포표는 전체 대상 기준, 후보 비율은 점수 산출 종목 기준입니다." if full_scores else "분포표는 전체 대상 기준, 후보 비율은 정상 처리 종목 기준입니다.")
            else:
                action = "조정하세요." if full_scores else "조정 후 재스캔하세요."
                st.info(f"ℹ️ {tune_msg}\n\n하한값(score_min)을 **{suggested}**으로 {action}")

        if st.session_state.get("scan_interrupted") is True and not st.session_state.get("scan_stalled"):
            st.error("스캔 중 오류 발생 — 아래는 저장된 부분 결과입니다.")
        if st.session_state.get("scan_integrity_errors"):
            st.warning("집계 검사 불일치: " + " / ".join(st.session_state["scan_integrity_errors"][-3:]))

        if _is_partial:
            if st.session_state.get("scan_running") and not st.session_state.get("scan_interrupted"):
                st.info("⏳ 전체 스캔 진행 중입니다. 아래는 지금까지의 중간 결과입니다.")
            elif st.session_state.get("scan_stalled"):
                st.warning("⚠️ 스캔이 멈춘 상태입니다. 위의 이어달리기로 계속할 수 있습니다. 아래는 저장된 부분 결과입니다.")
            else:
                st.warning("⚠️ 전체 스캔이 완료되기 전 중단되었습니다. 아래는 부분 결과입니다.")

        if df.empty:
            _chart_picker({})
            if mode == "full":
                st.warning(f"조건에 맞는 종목 없음 — {score_range_label} 범위 내 종목이 없습니다.")
            else:
                st.warning("조건에 맞는 종목 없음 — 박스권 종목이 없습니다.")
        else:
            if not _is_partial:
                if mode == "full" and not is_fb:
                    st.success(f"{market} {scanned}개 중 **{found}개** 박스권 후보 ({ratio}%) | {score_range_label} 범위")
                elif mode == "full" and is_fb:
                    st.error(f"🚨 제한 모드 — {scanned}개 중 **{found}개** 후보 ({ratio}%) | {score_range_label} 범위")
                else:
                    st.success(f"후보군 {scanned}개 분석 완료 — **{found}개** 결과 ({ratio}%)")

            df = df.sort_values(by=["점수", "거래량"], ascending=[False, False]).reset_index(drop=True)

            # 종목명 str 보장
            if "종목명" in df.columns:
                df["종목명"] = df["종목명"].astype(str)

            # ── 판단 라벨 함수 ──────────────────────────────────────
            def _box_label(score):
                if score >= 80:
                    return "🟢 박스권 가능성 높음"
                elif score >= 70:
                    return "🟡 애매 구간"
                else:
                    return "🔴 박스권 아님"

            current_context = _current_scan_context()
            recent_rejected_codes = {
                str(item.get("종목코드", "")).strip().zfill(6)
                for item in st.session_state.get("validation_log", [])
                if _validation_matches_context(item, current_context)
                and item.get("판단") in {"아님", "박스권 아님", "👎"}
            }
            top_candidates = df.copy()
            top_candidates["_recent_rejected"] = (
                top_candidates["종목코드"].astype(str).str.strip().str.zfill(6).isin(recent_rejected_codes)
            )
            top_candidates = top_candidates.sort_values(
                by=["_recent_rejected", "점수", "거래량"],
                ascending=[True, False, False],
            ).reset_index(drop=True)
            top_n_cards = min(len(top_candidates), 5)
            top_df = top_candidates.head(top_n_cards)
            st.subheader("🏆 지금 봐야 할 종목 TOP 5")
            if _is_partial:
                st.caption("⚠️ 부분 결과 기준 TOP 5")
            st.caption("점수 내림차순, 동점 종목은 거래량 기준으로 정렬됩니다.")

            if top_df.empty:
                st.info("검증에서 제외한 종목을 빼면 표시할 TOP5 후보가 없습니다.")
            else:
                cols_per_row = 2 if top_n_cards >= 4 else top_n_cards
                rows = [top_df[i : i + cols_per_row] for i in range(0, len(top_df), cols_per_row)]

                for row_df in rows:
                    cols = st.columns(len(row_df))
                    for col, (_, row) in zip(cols, row_df.iterrows()):
                        with col:
                            with st.container(border=True):
                                st.markdown(f"**{row['종목명']}**")
                                st.caption(f"`{row['종목코드']}`")

                                score = row["점수"]
                                if score >= 90:
                                    emoji = "🔥"
                                elif score >= 80:
                                    emoji = "⚡"
                                else:
                                    emoji = "🟡"

                                st.metric(label="점수", value=f"{score}점 {emoji}")
                                st.caption(_box_label(score))
                                if row.get("_recent_rejected", False):
                                    st.caption("최근 검증: 박스권 아님")
                                if pd.notna(row["돌파신호"]):
                                    st.write(f"{row['돌파신호']}")
                                if row.get(METRIC_ERROR_COLUMN):
                                    st.caption(f"부가 지표 오류: {row[METRIC_ERROR_COLUMN]}")
                                st.write(f"🧠 {row['이유']}")

            st.divider()

            # ── 검증 요약 통계 ──────────────────────────────────────
            cnt_high = len(df[df["점수"] >= 80])
            cnt_mid  = len(df[(df["점수"] >= 70) & (df["점수"] < 80)])
            cnt_low  = len(df[df["점수"] < 70])
            st.markdown(
                f"🧪 **검증 요약** &nbsp;|&nbsp; "
                f"🟢 80점 이상: **{cnt_high}개** &nbsp; "
                f"🟡 70\\~79점: **{cnt_mid}개** &nbsp; "
                f"🔴 70점 미만: **{cnt_low}개**"
            )

            st.subheader("박스권 후보")
            if mode == "full":
                st.caption(f"{score_range_label} 범위 | 높을수록 박스권 가능성 높음 (100점 최고) | 시장: {market}")
            else:
                st.caption(f"높을수록 박스권 가능성 높음 (100점 최고) | 시장: {market}")
            _render_candidate_table(df, mobile_hint=mode == "full")
            st.divider()

            chart_rows = {
                str(row["종목코드"]).strip().zfill(6): row for _, row in df.iterrows()
            }
            ticker_code = _chart_picker(chart_rows)
            if ticker_code:
                selected_row = chart_rows[ticker_code]
                selected_name = str(selected_row["종목명"])
                score = selected_row["점수"]

                # ── 검증용 태그 ────────────────────────────────────
                box_label = _box_label(score)
                st.subheader(f"{selected_name} — 최근 {analysis_days}일 가격 흐름")
                col_score, col_label = st.columns([1, 3])
                with col_score:
                    st.metric(label="박스권 점수", value=f"{score}점")
                with col_label:
                    st.markdown(f"**판단** &nbsp; {box_label}")
                    st.caption("[검증용] — 알고리즘 기준 임시 분류")

                chart_key = (st.session_state.get("scan_id"), market, ticker_code, analysis_days)
                cached_chart = st.session_state.get("full_scan_chart") if full_scores else None
                if (
                    cached_chart is not None
                    and cached_chart[0] == chart_key
                    and cached_chart[1] is not None
                    and not cached_chart[1].empty
                ):
                    _, chart_df, st.session_state["chart_meta"] = cached_chart
                else:
                    with st.spinner("차트 불러오는 중..."):
                        chart_df = get_price_chart(
                            ticker_code,
                            days=analysis_days,
                            market=market,
                            ticker_name=selected_name,
                        )
                    if full_scores and chart_df is not None and not chart_df.empty:
                        st.session_state["full_scan_chart"] = (
                            chart_key, chart_df, st.session_state.get("chart_meta", {}),
                        )
                chart_meta = st.session_state.get("chart_meta", {})
                with st.expander("차트 데이터 로그", expanded=False):
                    st.caption(f"chart_source: {chart_meta.get('chart_source', '-')}")
                    st.caption(f"selected_code: {chart_meta.get('selected_code', ticker_code)}")
                    st.caption(f"selected_name: {chart_meta.get('selected_name', selected_name)}")
                    st.caption(f"market: {chart_meta.get('market', market)}")
                    st.caption(f"row_count: {chart_meta.get('row_count', 0)}")
                    if chart_meta.get("error_message"):
                        st.caption(f"error_message: {chart_meta.get('error_message')}")
                if chart_df is None or chart_df.empty:
                    st.warning("차트 데이터를 불러올 수 없습니다.")
                else:
                    st.caption("빨강=상승 / 파랑=하락 | 일봉 기준")
                    _render_price_flow_chart(chart_df)

                    # ── 사용자 체크 유도 문구 ──────────────────────
                    with st.expander("🔍 이 종목이 실제로 박스권처럼 보이나요? (검증 체크리스트)"):
                        st.markdown("""
- 📊 **횡보 구간인가?** — 일정 기간 동안 방향 없이 횡보하는가?
- 📐 **위/아래 변동이 제한되어 있는가?** — 고가/저가가 일정 범위 안에 갇혀있는가?
- 🔒 **추세 없이 갇혀 있는 느낌인가?** — MA20/MA60이 수평에 가까운가?

👉 위 3개가 모두 **Yes** → 점수와 일치 ✅  
👉 하나라도 **No** → 점수와 불일치 ⚠️ (엔진 재검토 필요)
""")

                    # ── 사용자 판단 버튼 ────────────────────────────
                    st.markdown("**📝 이 종목 판단 기록**")

                    # 현재 기록 → 버튼 위로 이동
                    current_context = _current_scan_context()
                    existing = next(
                        (
                            v for v in st.session_state["validation_log"]
                            if str(v.get("종목코드", "")).strip().zfill(6) == str(ticker_code).strip().zfill(6)
                            and _validation_matches_context(v, current_context)
                        ),
                        None
                    )
                    if existing:
                        judge_emoji = {"맞음": "👍", "애매": "🤔", "아님": "👎"}.get(existing["판단"], "")
                        st.info(f"현재 기록: {judge_emoji} **{existing['판단']}** (점수 {existing['점수']}점) — 아래 버튼으로 수정 가능")
                    else:
                        st.caption("아직 판단 기록 없음 — 아래에서 선택하세요")

                    btn_col1, btn_col2, btn_col3 = st.columns(3)
                    with btn_col1:
                        if st.button("👍 박스권 맞음", key=f"val_yes_{ticker_code}", width="stretch"):
                            _save_validation(ticker_code, selected_name, score, "맞음")
                            st.toast("✅ 맞음으로 기록됐어요", icon="👍")
                    with btn_col2:
                        if st.button("🤔 애매함", key=f"val_mid_{ticker_code}", width="stretch"):
                            _save_validation(ticker_code, selected_name, score, "애매")
                            st.toast("🤔 애매함으로 기록됐어요", icon="🤔")
                    with btn_col3:
                        if st.button("👎 아님", key=f"val_no_{ticker_code}", width="stretch"):
                            _save_validation(ticker_code, selected_name, score, "아님")
                            st.toast("❌ 아님으로 기록됐어요", icon="👎")

    # ── 검증 통계 & 다운로드 ───────────────────────────────────────
    vlog = st.session_state.get("validation_log", [])
    if vlog:
        st.divider()
        st.subheader("📊 검증 결과")

        # 샘플 수 경고 + 로그 개수
        vlog_count = len(vlog)
        st.caption(f"총 검증 데이터: {vlog_count}개")
        if vlog_count < 20:
            st.warning(f"⚠️ 검증 데이터가 부족합니다 ({vlog_count}개 / 최소 20개 필요) — 더 많은 종목을 판단해주세요")

        vdf = pd.DataFrame(vlog)

        def _vstat(df, min_s, max_s):
            sub = df[(df["점수"] >= min_s) & (df["점수"] < max_s)]
            if sub.empty:
                return {"맞음": 0, "애매": 0, "아님": 0, "합계": 0}
            counts = sub["판단"].value_counts().to_dict()
            return {
                "맞음": counts.get("맞음", 0),
                "애매": counts.get("애매", 0),
                "아님": counts.get("아님", 0),
                "합계": len(sub),
            }

        stat_high = _vstat(vdf, 80, 101)
        stat_mid  = _vstat(vdf, 70, 80)
        stat_low  = _vstat(vdf, 0,  70)

        col_h, col_m, col_l = st.columns(3)
        with col_h:
            st.markdown("**🟢 80점 이상**")
            st.markdown(f"- 맞음: **{stat_high['맞음']}**")
            st.markdown(f"- 애매: **{stat_high['애매']}**")
            st.markdown(f"- 아님: **{stat_high['아님']}**")
            st.caption(f"합계 {stat_high['합계']}개")
        with col_m:
            st.markdown("**🟡 70\\~79점**")
            st.markdown(f"- 맞음: **{stat_mid['맞음']}**")
            st.markdown(f"- 애매: **{stat_mid['애매']}**")
            st.markdown(f"- 아님: **{stat_mid['아님']}**")
            st.caption(f"합계 {stat_mid['합계']}개")
        with col_l:
            st.markdown("**🔴 70점 미만**")
            st.markdown(f"- 맞음: **{stat_low['맞음']}**")
            st.markdown(f"- 애매: **{stat_low['애매']}**")
            st.markdown(f"- 아님: **{stat_low['아님']}**")
            st.caption(f"합계 {stat_low['합계']}개")

        # 신뢰도 가이드
        with st.expander("📌 점수 신뢰도 판단 기준"):
            st.markdown("""
- 🟢 **80점 이상** → 맞음 비율 **70% 이상**이면 엔진 정상
- 🟡 **70\\~79점** → 애매 비율이 높아야 정상 (경계 구간)
- 🔴 **70점 미만** → 아님 비율이 높아야 정상 (걸러지는 구간)

👉 패턴이 위와 다르면 → **v11.6 점수 튜닝 필요**
""")

        st.divider()
        dl_col, clear_col = st.columns([3, 1])
        with dl_col:
            csv_data = vdf.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 검증 데이터 다운로드 (CSV)",
                data=csv_data,
                file_name="validation_log.csv",
                mime="text/csv",
                width="stretch",
            )
        with clear_col:
            if st.button("🧹 검증 초기화", width="stretch"):
                st.session_state["validation_log"] = []
                st.rerun()
