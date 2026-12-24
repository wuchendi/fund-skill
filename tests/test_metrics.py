import contextlib, datetime as dt, io, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/fund/skills/fund/scripts"))
import fetch, metrics as m


def nav(rets, start=dt.date(2023, 1, 1), step=1):
    out, v = [], 1.0
    for i, r in enumerate(rets):
        v *= 1 + (r or 0) / 100
        out.append({"date": (start + dt.timedelta(i * step)).isoformat(), "unit": v, "growth_pct": r, "cum": None})
    return out


def fund(code, rets, start=dt.date(2023, 1, 1), **parts):
    return {"schema": fetch.SCHEMA, "code": code, "source": "sample", "fetched_at": "x", "errors": {},
            "nav": nav(rets, start), **parts}


def ids(result, code):
    return [c["id"] for f in result["funds"] if f["code"] == code for c in f["checks"]]


class Calculations(unittest.TestCase):
    def test_dividend_does_not_look_like_loss(self):
        rows = [{"date": "2026-01-01", "unit": 2.0, "growth_pct": 0}, {"date": "2026-01-02", "unit": 1.5, "growth_pct": 0.0}]
        self.assertEqual(m.series(rows)[1], [1.0, 1.0])

    def test_zero_rate_on_a_day_nav_moved_uses_cumulative_nav(self):
        rows = [{"date": "2026-01-01", "unit": 1.0, "growth_pct": 0.0, "cum": 1.0},
                {"date": "2026-01-08", "unit": 1.04, "growth_pct": 0.0, "cum": 1.04},   # rate missing upstream, reported as 0
                {"date": "2026-01-09", "unit": 0.94, "growth_pct": 0.0, "cum": 1.04}]   # 0.10 dividend, NAV otherwise flat
        _, v, patched = m.series(rows)
        self.assertAlmostEqual(v[1], 1.04)
        self.assertAlmostEqual(v[2], 1.04)
        self.assertEqual(patched, 2)

    def test_drawdown_and_recovery(self):
        d, v, _ = m.series(nav([0, 10, -20, -10, 50]))
        r = m.max_drawdown(d, v)
        self.assertAlmostEqual(r["mdd"], 0.8 * 0.9 - 1)
        self.assertEqual((r["peak"], r["trough"], r["recovered"]), (d[1], d[3], d[4]))

    def test_short_history_has_no_long_window(self):
        d, v, _ = m.series(nav([0, 1, 1]))
        self.assertIsNone(m.window_return(d, v, 12))

    def test_month_end(self):
        self.assertEqual(m.months_ago(dt.date(2026, 3, 31), 1), dt.date(2026, 2, 28))

    def test_overlap(self):
        a = [{"code": "NVDA", "weight_pct": 8.0}]
        b = [{"code": "NVDA", "weight_pct": 5.0}, {"code": "AAPL", "weight_pct": 4.0}]
        self.assertEqual(m.overlap(a, b), 5.0)

    def test_volatility_is_annualized_by_the_observations_per_year(self):
        weekly = nav([0] + [1, -1] * 100, step=7)
        d, v, _ = m.series(weekly)
        rets = [b / a - 1 for a, b in zip(v, v[1:])]
        per_year = len(rets) / ((d[-1] - d[0]).days / 365.25)
        self.assertAlmostEqual(per_year, 52.18, places=1)
        self.assertAlmostEqual(m.risk(d, v)["vol"], m.statistics.stdev(rets) * per_year ** 0.5)

    def test_rolling_windows_span_twelve_calendar_months(self):
        # a leads only in its first year; with sparse dates a count of observations would not be one year
        a = m.series(nav([0] + [0.2] * 60 + [0.0] * 80, step=7))[:2]
        b = m.series(nav([0] + [0.1] * 140, step=7))[:2]
        rate = m.rolling_win_rate(a, b)
        ends = [e for e in range(len(a[0])) if m.months_ago(a[0][e], 12) >= a[0][0]]
        expect = sum(a[1][e] / a[1][m.bisect.bisect_right(a[0], m.months_ago(a[0][e], 12)) - 1]
                     > b[1][e] / b[1][m.bisect.bisect_right(b[0], m.months_ago(b[0][e], 12)) - 1] for e in ends) / len(ends)
        self.assertAlmostEqual(rate, expect)
        self.assertTrue(0 < rate < 1)


class Analysis(unittest.TestCase):
    def test_no_data_means_no_numbers(self):
        out = m.report([{"code": "000000", "source": "x", "fetched_at": "x", "errors": {"nav": "boom"}}])
        self.assertIn("no NAV data", out)
        self.assertNotIn("%", out)

    def test_result_structure_with_peer(self):
        a = fund("111111", [0] + [-0.1, 0.1] * 600, trading={"daily_limit": 200.0})
        b = fund("222222", [0] + [0.1] * 1200, trading={"daily_limit": 200.0})
        r = m.analyze([a, b], peer_code="222222", max_loss=0.05, amount=1000, today=dt.date(2026, 4, 16))
        self.assertEqual(r["period"], {"start": dt.date(2023, 1, 1), "end": dt.date(2026, 4, 15)})
        self.assertEqual(r["peer"], "222222")
        self.assertEqual(ids(r, "111111"), ["drawdown_exceeds_max_loss", "behind_peer", "daily_limit_below_amount"])
        self.assertEqual(ids(r, "222222"), ["daily_limit_below_amount"])
        self.assertEqual(r["funds"][0]["rolling_win_rate"], 0.0)
        self.assertEqual(r["overlap"], [{"a": "111111", "b": "222222", "overlap_pct": None, "no_stock_holdings": []}])
        text = m.render(r)
        for s in ("Return and risk (2023-01-01 to 2026-04-15)", "Daily purchase limit is 200 CNY", "holdings data missing",
                  "Behind the peer fund over 1Y, 3Y in the period they share (2023-01-01 to 2026-04-15)"):
            self.assertIn(s, text)
        json.dumps(r, default=str)  # the result must serialize for --json

    def test_stale_and_short_history(self):
        r = m.analyze([fund("111111", [0] + [0.1] * 100)], today=dt.date(2024, 1, 1))
        self.assertEqual(ids(r, "111111"), ["stale_nav", "short_history"])

    def test_drawdown_check_uses_full_history_and_names_it(self):
        long = fund("111111", [0, -40] + [0.05] * 1500, dt.date(2020, 1, 1))
        short = fund("222222", [0] + [0.05] * 400, dt.date(2023, 1, 1))
        r = m.analyze([long, short], max_loss=20)
        self.assertEqual(r["funds"][0]["max_drawdown"], 0.0)   # the table covers only the shared period
        self.assertIn("drawdown_exceeds_max_loss", ids(r, "111111"))
        self.assertIn("Max drawdown since 2020-01-01 is -40.00%", m.render(r))

    def test_peer_check_names_the_period_it_compares(self):
        end = dt.date(2026, 6, 1)
        make = lambda code, rate, start: fund(code, [0] + [rate] * (end - start).days, start)
        out = m.report([make("111111", 0.01, dt.date(2022, 1, 1)), make("333333", 0.01, dt.date(2025, 1, 1)),
                        make("222222", 0.02, dt.date(2022, 1, 1))], peer_code="222222")
        self.assertIn("| 3Y | — | — | — |", out)   # the table is cut to the youngest fund
        self.assertIn("Behind the peer fund over 1Y, 3Y in the period they share (2022-01-01 to 2026-06-01)", out)

    def test_suspended_purchase_is_flagged(self):
        d = fund("111111", [0] + [0.1] * 100, trading={
            "purchase_status": "暂停申购", "purchase_suspended": True, "redemption_status": "开放赎回", "redemption_suspended": False})
        r = m.analyze([d])
        self.assertIn("purchases_suspended", ids(r, "111111"))
        self.assertNotIn("redemptions_suspended", ids(r, "111111"))
        self.assertIn("Purchases are suspended (暂停申购)", m.render(r))

    def test_fund_without_stock_holdings(self):
        a = fund("111111", [0] + [0.1] * 100, holdings=[])
        b = fund("222222", [0] + [0.1] * 100, holdings=[{"code": "NVDA", "name": "NVIDIA", "weight_pct": 8.0, "quarter": "Q3"}])
        r = m.analyze([a, b])
        self.assertEqual(r["funds"][0]["holdings"]["top10"], [])
        self.assertEqual(r["overlap"][0]["no_stock_holdings"], ["111111"])
        out = m.render(r)
        self.assertIn("Holdings: no stock holdings disclosed", out)
        self.assertIn("111111 / 222222: not applicable, 111111 has no stock holdings", out)
        self.assertIn("Top 10 holdings (Q3, 8.0% in total): NVIDIA 8.00%", out)

    def test_fees_trading_and_type_are_readable(self):
        d = fund("111111", [0] + [0.1] * 100,
                 running_fees=[{"label": "management", "value": "1.20%"}, {"label": "custody", "value": "0.20%"}],
                 redemption_fees=[{"label": "under 7 days", "value": "1.50%"}],
                 trading={"type": "QDII", "purchase_status": "open", "redemption_status": "open", "next_open_day": None,
                          "min_purchase": 10.0, "daily_limit": 9999999999.0, "purchase_fee_pct": 0.15})
        out = m.report([d])
        self.assertIn("Running fees: management 1.20%, custody 0.20%", out)
        self.assertIn("Redemption fees: under 7 days 1.50%", out)
        self.assertIn("Trading: purchase open, redemption open, minimum 10 CNY, no daily limit, purchase fee 0.15%", out)
        self.assertIn("Type: QDII", out)
        d["trading"]["daily_limit"] = 200.0
        self.assertIn("daily limit 200 CNY", m.report([d]))

    def test_name_falls_back_to_the_purchase_list(self):
        d = fund("111111", [0] + [0.1] * 100, trading={"short_name": "Short Name"})
        self.assertEqual(m.analyze([d])["funds"][0]["name"], "Short Name")
        d["info"] = {"name": "Full Name"}
        self.assertEqual(m.analyze([d])["funds"][0]["name"], "Full Name")


class CommandLine(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                m.main(argv)
                code = 0
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def seed(self, tmp, code):
        d = fund(code, [0] + [0.1] * 100)
        d["fetched_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        (Path(tmp) / f"{code}.json").write_text(json.dumps(d), encoding="utf-8")

    def test_rejects_a_code_that_is_not_six_digits(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = self.run_main(["../victim/package", "--cache", str(Path(tmp) / "cache"), "--refresh"])
            self.assertEqual(code, "Fund code must be 6 digits: ../victim/package")
            self.assertEqual(out, "")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_markdown_and_json_from_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.seed(tmp, "111111")
            self.seed(tmp, "222222")
            code, out, _ = self.run_main(["111111", "--peer", "222222", "--cache", tmp])
            self.assertEqual(code, 0)
            self.assertIn("## Return and risk", out)
            code, out, _ = self.run_main(["111111", "--peer", "222222", "--cache", tmp, "--json"])
            result = json.loads(out)
            self.assertEqual([f["code"] for f in result["funds"]], ["111111", "222222"])
            self.assertEqual(result["peer"], "222222")


if __name__ == "__main__":
    unittest.main()
