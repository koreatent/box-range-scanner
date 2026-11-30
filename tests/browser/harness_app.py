"""로컬 재현용: 네트워크를 가짜 시장으로 바꾸고 앱 실행 (종목당 지연으로 실제처럼 느리게)."""
import os, sys, time
REPO = os.environ.get("REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
APP = os.environ.get("APP_FILE", os.path.join(REPO, "streamlit_app.py"))
for p in (REPO, os.path.join(REPO, "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)
import box_range_scanner as brs
import modules.krx_api as krx_api
from conftest import FakeMarket, make_price_df
N = int(os.environ.get("FAKE_N", "300")); DELAY = float(os.environ.get("FAKE_DELAY", "0.02"))
if not getattr(brs, "_HARNESS", None):
    m = FakeMarket(n=N)
    def slow_fetch(t, s, e):
        time.sleep(DELAY); return m.fetch(t, s, e)
    brs.get_price_source_for_scan = lambda t, s, e, market="KOSPI": {"source": "TEST", "fetch_fn": slow_fetch, "cache_date": None, "log": ["[INFO] price source: TEST"]}
    brs._get_ticker_name = lambda t: t
    krx_api.fetch_krx_daily_trade = m.daily_trade
    krx_api.fetch_krx_price_history = lambda tk, s, e, market="KOSPI": make_price_df(tk).assign(시가=lambda d: d["종가"])
    brs._HARNESS = m
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "appdir"), exist_ok=True)
src = open(APP, encoding="utf-8").read()
exec(compile(src, APP, "exec"), {"__name__": "__main__", "__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "appdir", "streamlit_app.py")})
