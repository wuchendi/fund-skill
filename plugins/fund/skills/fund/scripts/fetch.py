# /// script
# requires-python = ">=3.11"
# dependencies = ["akshare>=1.20,<2"]
# ///
"""Fetch fund data and cache it as JSON in this skill's own schema.

Everything the upstream source names (column labels, indicator names, status words) is translated
here, so metrics.py depends only on the schema below. A failed part is recorded under "errors" and
its key is left out. Nothing is ever filled in.

    nav             [{date, unit, growth_pct, cum}]        cum is None when cumulative NAV is missing
    info            {name, managers, size, benchmark}
    running_fees    [{label, value}]
    redemption_fees [{label, value}]
    trading         {type, short_name, purchase_status, redemption_status, purchase_suspended,
                     redemption_suspended, next_open_day, min_purchase, daily_limit, purchase_fee_pct}
    holdings        [{code, name, weight_pct, quarter}]     latest disclosed quarter; [] when none
"""
import argparse, datetime as dt, json, os, re, sys
from pathlib import Path

SCHEMA = 2  # bump when the cached structure changes; older cache files are fetched again
FAILED = object()


def default_cache_dir():
    if os.environ.get("FUND_SKILL_CACHE"):
        return Path(os.environ["FUND_SKILL_CACHE"])
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "fund-skill"


def records(df):
    return json.loads(df.to_json(orient="records", force_ascii=False, date_format="iso"))


def nav_rows(unit, cum):
    by_day = {str(r["净值日期"])[:10]: r.get("累计净值") for r in cum}
    return [{"date": str(r["净值日期"])[:10], "unit": r["单位净值"], "growth_pct": r.get("日增长率"),
             "cum": by_day.get(str(r["净值日期"])[:10])}
            for r in unit if r.get("净值日期") and r.get("单位净值")]


def label_value_pairs(rows):
    """The running-fee table is rows of alternating label and value cells."""
    out = []
    for r in rows:
        cells = [str(v) for v in r.values() if v is not None]
        out += [{"label": a, "value": b} for a, b in zip(cells[::2], cells[1::2])]
    return out


def redemption_pairs(rows):
    """The redemption table has one tier per row: the rate is the last cell, the cells before it
    (holding period, sometimes an amount band) are the label. "---" is upstream's empty cell."""
    out = []
    for r in rows:
        cells = [str(v) for v in r.values() if v not in (None, "---")]
        if len(cells) >= 2:
            out.append({"label": " ".join(cells[:-1]), "value": cells[-1]})
    return out


def latest_quarter(rows):
    def key(r):
        m = re.search(r"(\d{4})年(\d)季度", str(r.get("季度", "")))
        return (int(m[1]), int(m[2])) if m else (0, 0)
    if not rows:
        return []
    top = max(map(key, rows))
    return [r for r in rows if key(r) == top]


def holdings(ak, code, year):
    for y in (year, year - 1):
        rows = records(ak.fund_portfolio_hold_em(symbol=code, date=str(y)))
        if rows:
            return [{"code": r.get("股票代码"), "name": r.get("股票名称"), "weight_pct": r.get("占净值比例"),
                     "quarter": r.get("季度")} for r in latest_quarter(rows)]
    return []


def trading(ak, code, shared):
    if "purchases" not in shared:  # one download of the whole list serves every fund in a run
        shared["purchases"] = ak.fund_purchase_em()
    df = shared["purchases"]
    row = next(iter(records(df[df["基金代码"] == code])), None)
    if row is None:
        raise LookupError("not in the purchase list")
    purchase, redemption = row.get("申购状态"), row.get("赎回状态")
    return {"type": row.get("基金类型"), "short_name": row.get("基金简称"),
            "purchase_status": purchase, "redemption_status": redemption,
            "purchase_suspended": "暂停" in (purchase or ""), "redemption_suspended": "暂停" in (redemption or ""),
            "next_open_day": row.get("下一开放日"), "min_purchase": row.get("购买起点"),
            "daily_limit": row.get("日累计限定金额"), "purchase_fee_pct": row.get("手续费")}


def info(ak, code):
    raw = {r["item"]: r["value"] for r in records(ak.fund_individual_basic_info_xq(symbol=code))}
    return {"name": raw.get("基金名称"), "managers": raw.get("基金经理"), "size": raw.get("最新规模"),
            "benchmark": raw.get("业绩比较基准")}


def fetch(code, shared=None):
    import akshare as ak
    shared = {} if shared is None else shared
    out = {"schema": SCHEMA, "code": code, "fetched_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "source": "AKShare (Eastmoney / Xueqiu)", "errors": {}}

    def part(name, fn):
        try:
            return fn()
        except Exception as e:  # upstream page changes can raise anything
            out["errors"][name] = f"{type(e).__name__}: {e}"[:160]
            return FAILED

    def keep(key, value):
        if value is not FAILED:
            out[key] = value

    unit = part("nav", lambda: records(ak.fund_open_fund_info_em(symbol=code, indicator="单位净值走势")))
    cum = part("cum_nav", lambda: records(ak.fund_open_fund_info_em(symbol=code, indicator="累计净值走势")))
    if unit is not FAILED:
        out["nav"] = nav_rows(unit, [] if cum is FAILED else cum)
    keep("info", part("info", lambda: info(ak, code)))
    keep("running_fees", part("running_fees", lambda: label_value_pairs(records(ak.fund_fee_em(symbol=code, indicator="运作费用")))))
    keep("redemption_fees", part("redemption_fees", lambda: redemption_pairs(records(ak.fund_fee_em(symbol=code, indicator="赎回费率")))))
    keep("trading", part("trading", lambda: trading(ak, code, shared)))
    keep("holdings", part("holdings", lambda: holdings(ak, code, dt.date.today().year)))
    return out


def read_cache(path):
    """A cache file is used only if it is today's, in the current schema, and has no errors."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fresh = (isinstance(data, dict) and data.get("schema") == SCHEMA and not data.get("errors")
             and str(data.get("fetched_at", ""))[:10] == dt.date.today().isoformat())
    return data if fresh else None


def load(code, cache_dir, refresh=False, shared=None):
    if not re.fullmatch(r"\d{6}", str(code)):
        raise ValueError(f"Fund code must be 6 digits: {code}")
    path = Path(cache_dir) / f"{code}.json"
    data = None if refresh else read_cache(path)
    if data is None:
        data = fetch(code, shared)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{code}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as e:
            print(f"warning: cache not saved ({e})", file=sys.stderr)
    return data


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("codes", nargs="+")
    p.add_argument("--cache", help="cache directory (default: $FUND_SKILL_CACHE or ~/.cache/fund-skill)")
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args(argv)
    shared = {}
    for c in a.codes:
        try:
            d = load(c, a.cache or default_cache_dir(), a.refresh, shared)
        except ValueError as e:
            sys.exit(str(e))
        print(c, "NAV rows", len(d.get("nav") or []), "errors", d["errors"] or "none")


if __name__ == "__main__":
    main()
