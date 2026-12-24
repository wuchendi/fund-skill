# /// script
# requires-python = ">=3.11"
# dependencies = ["akshare>=1.20,<2"]
# ///
"""Compute fund metrics and print them as Markdown or JSON. Standard library only.

analyze() turns fetched data (the schema in fetch.py) into a plain result; render() turns that
result into the Markdown report the skill reads.
"""
import argparse, bisect, calendar, datetime as dt, json, math, statistics, sys

NO_LIMIT = 1e9  # CNY per day; at or above this the purchase limit is an upstream placeholder
WINDOWS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36}


# ---------- calculations ----------
def series(nav):
    """Compound daily growth rates into a dividend-inclusive curve.

    Upstream reports a growth rate of 0 on some days when the NAV did move. On those days, and on
    days with no rate, the return is the change in cumulative NAV over the previous unit NAV, which
    adds a dividend back. Returns (dates, values, days not taken from the growth rate).
    """
    rows = sorted((r for r in nav if r.get("date") and r.get("unit")), key=lambda r: r["date"])
    dates, values, patched = [], [], 0
    prev = None
    for r in rows:
        unit, rate = r["unit"], r.get("growth_pct")
        if prev is None:
            v = 1.0
        elif rate is None or (rate == 0 and abs(unit / prev["unit"] - 1) > 0.0005):
            if r.get("cum") is not None and prev.get("cum") is not None:
                patched += 1
                v = values[-1] * (1 + (r["cum"] - prev["cum"]) / prev["unit"])
            elif rate is None:
                patched += 1
                v = values[-1] * unit / prev["unit"]
            else:  # cannot tell a dividend from a missing rate, so keep the reported 0
                v = values[-1]
        else:
            v = values[-1] * (1 + rate / 100)
        dates.append(dt.date.fromisoformat(r["date"]))
        values.append(v)
        prev = r
    return dates, values, patched


def months_ago(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def window_return(dates, values, months):
    start = months_ago(dates[-1], months)
    i = bisect.bisect_right(dates, start) - 1
    return None if i < 0 else values[-1] / values[i] - 1


def max_drawdown(dates, values):
    peak = 0
    worst = (0.0, 0, 0)  # drawdown, peak, trough
    for i, v in enumerate(values):
        if v > values[peak]:
            peak = i
        dd = v / values[peak] - 1
        if dd < worst[0]:
            worst = (dd, peak, i)
    dd, p, t = worst
    rec = next((dates[i] for i in range(t, len(values)) if values[i] >= values[p]), None) if dd else None
    return {"mdd": dd, "peak": dates[p], "trough": dates[t], "recovered": rec,
            "from_high": values[-1] / max(values) - 1}


def risk(dates, values, rf=0.0):
    rets = [b / a - 1 for a, b in zip(values, values[1:])]
    years = (dates[-1] - dates[0]).days / 365.25
    if len(rets) < 60 or years <= 0:
        return {"ann": None, "vol": None, "sharpe": None}
    ann = (values[-1] / values[0]) ** (1 / years) - 1
    # annualize by the observations this series really has per year, not an assumed 252
    vol = statistics.stdev(rets) * math.sqrt(len(rets) / years)
    return {"ann": ann if years >= 1 else None, "vol": vol,
            "sharpe": (ann - rf) / vol if vol and years >= 1 else None}


def align(a, b):
    """Cut both funds to their common dates so the comparison period matches."""
    da, va = dict(zip(a[0], a[1])), dict(zip(b[0], b[1]))
    common = sorted(da.keys() & va.keys())
    return (common, [da[d] for d in common]), (common, [va[d] for d in common])


def rolling_win_rate(a, b):
    """Share of 12-month windows, one ending on each common date, in which a beat b. None if under 60 windows."""
    (d, x), (_, y) = align(a, b)
    wins = total = 0
    for end in range(len(d)):
        start = bisect.bisect_right(d, months_ago(d[end], 12)) - 1
        if start >= 0:
            total += 1
            wins += x[end] / x[start] > y[end] / y[start]
    return wins / total if total >= 60 else None


def top10(holdings):
    rows = sorted((h for h in holdings or [] if h.get("weight_pct") is not None),
                  key=lambda h: -h["weight_pct"])[:10]
    return rows, sum(h["weight_pct"] for h in rows)


def overlap(a, b):
    wa = {h["code"]: h["weight_pct"] for h in top10(a)[0]}
    wb = {h["code"]: h["weight_pct"] for h in top10(b)[0]}
    return sum(min(wa[k], wb[k]) for k in wa.keys() & wb.keys())


def pct(x, sign=True):
    if x is None:
        return "—"
    return f"{x * 100:+.2f}%" if sign else f"{x * 100:.2f}%"


def checks(data, dates, values, peer=None, max_loss=None, amount=None, today=None):
    """Each check is {id, text}. The id is stable; the text is what the report prints."""
    out = []
    add = lambda id, text: out.append({"id": id, "text": text})
    age = ((today or dt.date.today()) - dates[-1]).days
    if age > 10:
        add("stale_nav", f"Latest NAV is {dates[-1]}, {age} days old: stale data")
    if (dates[-1] - dates[0]).days < 3 * 365:
        add("short_history", "Less than 3 years of history, so drawdown and return figures are of limited use")
    dd = max_drawdown(dates, values)
    if max_loss is not None and -dd["mdd"] * 100 > max_loss:
        add("drawdown_exceeds_max_loss",
            f"Max drawdown since {dates[0]} is {pct(dd['mdd'])} ({dd['peak']} → {dd['trough']}), "
            f"deeper than the -{max_loss:g}% you can accept")
    if peer:
        a, b = align((dates, values), peer)
        if a[0]:
            behind = [k for k, m in (("1Y", 12), ("3Y", 36))
                      if (x := window_return(*a, m)) is not None and x < window_return(*b, m)]
            if behind:
                add("behind_peer", f"Behind the peer fund over {', '.join(behind)} "
                                   f"in the period they share ({a[0][0]} to {a[0][-1]})")
    total = top10(data.get("holdings"))[1]
    if total > 60:
        add("concentrated", f"Top 10 holdings are {total:.1f}% of NAV: concentrated")
    trading = data.get("trading") or {}
    if trading.get("purchase_suspended"):
        add("purchases_suspended", f"Purchases are suspended ({trading.get('purchase_status')})")
    if trading.get("redemption_suspended"):
        add("redemptions_suspended", f"Redemptions are suspended ({trading.get('redemption_status')})")
    limit = trading.get("daily_limit")
    if amount and limit is not None and limit < amount:
        add("daily_limit_below_amount", f"Daily purchase limit is {limit:g} CNY, below the planned {amount:g} CNY")
    return out


def analyze(datas, peer_code=None, max_loss=None, amount=None, rf=0.0, today=None):
    curves, sources = {}, []
    for d in datas:
        src = {"code": d["code"], "source": d.get("source"), "fetched_at": d.get("fetched_at"),
               "nav_through": None, "patched_days": 0, "errors": d.get("errors") or {}}
        if d.get("nav"):
            dates, values, patched = series(d["nav"])
            curves[d["code"]] = (dates, values)
            src.update(nav_through=dates[-1], patched_days=patched)
        sources.append(src)
    result = {"sources": sources, "period": None, "risk_free": rf, "funds": [], "overlap": [],
              "peer": peer_code if peer_code in curves else None}
    if not curves:
        return result
    codes = list(curves)
    # with several funds, the table is cut to the period all of them share
    common = sorted(set.intersection(*(set(curves[c][0]) for c in codes)))
    if not common:
        return result
    result["period"] = {"start": common[0], "end": common[-1]}
    by_code = {d["code"]: d for d in datas}
    for c in codes:
        d, lookup = by_code[c], dict(zip(*curves[c]))
        same = (common, [lookup[x] for x in common])
        r, dd = risk(*same, rf), max_drawdown(*same)
        info, trading = d.get("info") or {}, d.get("trading") or {}
        rows, total = top10(d.get("holdings"))
        peer = curves.get(peer_code) if c != peer_code else None
        result["funds"].append({
            "code": c, "name": info.get("name") or trading.get("short_name") or c, "type": trading.get("type"),
            "returns": {k: window_return(*same, m) for k, m in WINDOWS.items()},
            "annualized_return": r["ann"], "annualized_volatility": r["vol"], "sharpe": r["sharpe"],
            "max_drawdown": dd["mdd"], "drawdown_peak": dd["peak"], "drawdown_trough": dd["trough"],
            "recovered": dd["recovered"], "from_high": dd["from_high"],
            "rolling_win_rate": rolling_win_rate(curves[c], peer) if peer else None,
            # None: holdings were not fetched. An empty top10: the fund discloses no stock holdings.
            "holdings": None if d.get("holdings") is None else
                        {"quarter": rows[0].get("quarter") if rows else None, "top10": rows, "top10_pct": total},
            "running_fees": d.get("running_fees"), "redemption_fees": d.get("redemption_fees"),
            "trading": d.get("trading"), "managers": info.get("managers"), "size": info.get("size"),
            "benchmark": info.get("benchmark"),
            "checks": checks(d, *curves[c], peer=peer, max_loss=max_loss, amount=amount, today=today)})
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            ha, hb = by_code[a].get("holdings"), by_code[b].get("holdings")
            result["overlap"].append({"a": a, "b": b, "overlap_pct": overlap(ha, hb) if ha and hb else None,
                                      "no_stock_holdings": [c for c, h in ((a, ha), (b, hb)) if h == []]})
    return result


# ---------- rendering ----------
def table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def fees_text(pairs):
    return ", ".join(f"{p['label']} {p['value']}" for p in pairs)


def trading_text(t):
    cny = lambda x: f"{x:,.2f}".rstrip("0").rstrip(".") + " CNY"
    limit = lambda x: "no daily limit" if x >= NO_LIMIT else "daily limit " + cny(x)
    fields = (("purchase_status", "purchase {}", str), ("redemption_status", "redemption {}", str),
              ("next_open_day", "next open day {}", str), ("min_purchase", "minimum {}", cny),
              ("daily_limit", "{}", limit), ("purchase_fee_pct", "purchase fee {}%", str))
    return ", ".join(text.format(fmt(t[k])) for k, text, fmt in fields if t.get(k) is not None)


def render(result):
    out = ["## Data sources"]
    for s in result["sources"]:
        if s["nav_through"]:
            note = f"; {s['patched_days']} days had no usable growth rate and are computed from NAV" if s["patched_days"] else ""
            out.append(f"- {s['code']}: {s['source']}, fetched {s['fetched_at']}, NAV through {s['nav_through']}{note}")
        else:
            out.append(f"- {s['code']}: **no NAV data**, so no return or risk conclusion is drawn")
        out += [f"  - missing {k}: {v}" for k, v in s["errors"].items()]
    funds = result["funds"]
    if not funds:
        if any(s["nav_through"] for s in result["sources"]):
            out += ["", "These funds share no trading days, so they cannot be compared."]
        return "\n".join(out)

    col = lambda f: [f(x) for x in funds]
    rows = [[k] + col(lambda x: pct(x["returns"][k])) for k in WINDOWS]
    rows += [["Annualized return"] + col(lambda x: pct(x["annualized_return"])),
             ["Annualized volatility"] + col(lambda x: pct(x["annualized_volatility"], False)),
             [f"Sharpe (risk-free {result['risk_free']:.2%})"] + col(lambda x: "—" if x["sharpe"] is None else f"{x['sharpe']:.2f}"),
             ["Max drawdown"] + col(lambda x: pct(x["max_drawdown"])),
             ["Drawdown period"] + col(lambda x: f"{x['drawdown_peak']} → {x['drawdown_trough']}" if x["max_drawdown"] else "—"),
             ["Recovered on"] + col(lambda x: x["recovered"] or ("not recovered" if x["max_drawdown"] else "—")),
             ["From period high"] + col(lambda x: pct(x["from_high"]))]
    period = result["period"]
    out += ["", f"## Return and risk ({period['start']} to {period['end']})",
            table(["Metric"] + col(lambda x: f"{x['name']} ({x['code']})"), rows)]

    if result["peer"]:
        out += ["", f"Share of rolling 1-year windows ahead of {result['peer']}: " + "; ".join(
            f"{x['code']} {'not enough data' if x['rolling_win_rate'] is None else pct(x['rolling_win_rate'], False)}"
            for x in funds if x["code"] != result["peer"])]

    for x in funds:
        out += ["", f"## {x['name']} ({x['code']})"]
        h = x["holdings"]
        if h and h["top10"]:
            out.append(f"Top 10 holdings ({h['quarter'] or 'quarter unknown'}, {h['top10_pct']:.1f}% in total): "
                       + ", ".join(f"{s['name']} {s['weight_pct']:.2f}%" for s in h["top10"]))
            if h["top10_pct"] < 20:
                out.append("Stock holdings are a small share of NAV; this may be an ETF feeder fund, so concentration and overlap do not apply.")
        elif h:
            out.append("Holdings: no stock holdings disclosed. An ETF feeder fund holds its target ETF, "
                       "so concentration and overlap do not apply.")
        else:
            out.append("Holdings: no data")
        out.append("Running fees: " + (fees_text(x["running_fees"]) if x["running_fees"] else "no data"))
        out.append("Redemption fees: " + (fees_text(x["redemption_fees"]) if x["redemption_fees"] else "no data"))
        out.append("Trading: " + (trading_text(x["trading"]) if x["trading"] else "no data"))
        out.append(f"Type: {x['type'] or 'no data'}")
        out.append("Managers: {}; size: {}; benchmark: {}".format(
            *(x[k] or "no data" for k in ("managers", "size", "benchmark"))))
        out.append("Checks: " + ("; ".join(c["text"] for c in x["checks"]) if x["checks"] else "none triggered"))

    if result["overlap"]:
        out += ["", "## Top 10 holdings overlap"]
        for o in result["overlap"]:
            empty = o["no_stock_holdings"]
            out.append(f"- {o['a']} / {o['b']}: " + (
                f"{o['overlap_pct']:.1f}%" if o["overlap_pct"] is not None else
                f"not applicable, {' and '.join(empty)} {'has' if len(empty) == 1 else 'have'} no stock holdings"
                if empty else "holdings data missing"))
    return "\n".join(out)


def report(datas, **options):
    return render(analyze(datas, **options))


def main(argv=None):
    from fetch import default_cache_dir, load
    p = argparse.ArgumentParser(description="check: one code; compare: several codes")
    p.add_argument("codes", nargs="+")
    p.add_argument("--peer", help="code of the index fund to compare against")
    p.add_argument("--max-loss", type=float, help="largest acceptable loss in percent, e.g. 15")
    p.add_argument("--amount", type=float, help="planned purchase amount per day, in CNY")
    p.add_argument("--rf", type=float, default=0.0, help="risk-free rate, e.g. 0.01")
    p.add_argument("--cache", help="cache directory (default: $FUND_SKILL_CACHE or ~/.cache/fund-skill)")
    p.add_argument("--refresh", action="store_true", help="ignore the cache and fetch again")
    p.add_argument("--json", action="store_true", help="print the result as JSON instead of Markdown")
    a = p.parse_args(argv)
    codes = list(dict.fromkeys(a.codes + ([a.peer] if a.peer else [])))
    shared = {}
    try:
        datas = [load(c, a.cache or default_cache_dir(), a.refresh, shared) for c in codes]
    except ValueError as e:
        sys.exit(str(e))
    result = analyze(datas, peer_code=a.peer, max_loss=a.max_loss, amount=a.amount, rf=a.rf)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # the Windows console may default to GBK
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str) if a.json else render(result))


if __name__ == "__main__":
    main()
