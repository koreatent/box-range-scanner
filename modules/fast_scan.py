"""Load the KRX turnover-ranked universe for a single fast scan."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modules import krx_api


class FastScanLookupError(RuntimeError):
    """A fixed, user-facing message that contains no provider response text."""


@dataclass
class FastScanUniverse:
    tickers: list[str]
    names: dict[str, str]
    requested: dict[str, int]
    actual: dict[str, int]
    bas_dd: str


def fast_scan_reference_day():
    return (datetime.now(ZoneInfo("Asia/Seoul")).date() - timedelta(days=1)).strftime("%Y%m%d")


def _load_market(market, bas_dd):
    try:
        trades = krx_api.fetch_krx_daily_trade(
            bas_dd=bas_dd, market=market, retry_previous=True, max_retry_days=10,
            verbose=False, strict=True,
        )
    except krx_api.KRXConfigError:
        raise FastScanLookupError(f"{market} · KRX API 설정 오류") from None
    except krx_api.KRXAuthError:
        raise FastScanLookupError(f"{market} · KRX API 인증 오류") from None
    except Exception:
        raise FastScanLookupError(f"{market} · KRX 데이터 조회 오류") from None

    if trades.empty:
        raise FastScanLookupError(f"{market} · 최근 거래일 데이터 없음")
    if not {"종목코드", "종목명", "거래량", "basDd"}.issubset(trades.columns):
        raise FastScanLookupError(f"{market} · KRX 데이터 조회 오류")

    dates = trades["basDd"].astype(str).unique()
    try:
        used_day, = dates
        if datetime.strptime(used_day, "%Y%m%d").strftime("%Y%m%d") != used_day:
            raise ValueError
    except ValueError:
        raise FastScanLookupError(f"{market} · KRX 데이터 조회 오류") from None

    volume = trades["거래량"]
    valid = (
        trades["종목코드"].str.fullmatch(r"[0-9][0-9A-Z]{5}", na=False)
        & volume.ge(0) & volume.lt(float("inf")) & volume.mod(1).eq(0)
    )
    ranked = trades.loc[valid].sort_values(
        ["거래량", "종목코드"], ascending=[False, True],
    ).drop_duplicates("종목코드")
    if ranked.empty:
        raise FastScanLookupError(f"{market} · KRX 데이터 조회 오류")
    return ranked, used_day


def load_fast_scan_universe(market, count):
    requested = {"KOSPI": (count + 1) // 2, "KOSDAQ": count // 2} if market == "ALL" else {market: count}
    reference_day = fast_scan_reference_day()
    markets = {name: _load_market(name, reference_day) for name in requested}
    dates = {name: entry[1] for name, entry in markets.items()}
    if len(set(dates.values())) > 1:
        detail = " / ".join(f"{name} {day[:4]}-{day[4:6]}-{day[6:]}" for name, day in dates.items())
        raise FastScanLookupError(f"두 시장의 거래량 기준일이 다릅니다. {detail}")

    tickers = []
    names = {}
    actual = {}
    for name, limit in requested.items():
        ranked = markets[name][0].head(limit)
        selected = [(code, label) for code, label in zip(ranked["종목코드"], ranked["종목명"]) if code not in names]
        actual[name] = len(selected)
        for code, label in selected:
            tickers.append(code)
            names[code] = label
    return FastScanUniverse(tickers, names, requested, actual, next(iter(dates.values())))
