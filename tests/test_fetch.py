import datetime as dt, json, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/fund/skills/fund/scripts"))
import fetch, metrics


def fake_akshare(calls=None):
    """Frames shaped like the upstream ones, with upstream column names."""
    calls = {} if calls is None else calls
    days = [dt.date.today() - dt.timedelta(i) for i in range(500, 0, -1)]
    ak = types.ModuleType("akshare")
    ak.fund_open_fund_info_em = lambda **k: pd.DataFrame(
        {"净值日期": days, "累计净值": [1.5] * 500} if k["indicator"] == "累计净值走势" else
        {"净值日期": days, "单位净值": [1.0] * 500, "日增长率": [0.1] * 500})
    ak.fund_individual_basic_info_xq = lambda **k: pd.DataFrame(
        {"item": ["基金名称", "基金经理"], "value": ["Sample Fund", "Zhang San"]})
    ak.fund_fee_em = lambda **k: pd.DataFrame(
        {"适用期限": ["小于7天"], "赎回费率": ["1.50%"]} if k["indicator"] == "赎回费率" else
        {0: ["管理费率"], 1: ["1.20%"], 2: ["托管费率"], 3: ["0.20%"]})
    def purchases():
        calls["purchases"] = calls.get("purchases", 0) + 1
        return pd.DataFrame({"基金代码": ["111111", "222222"], "基金简称": ["Sample", "Other"], "基金类型": ["QDII", "QDII"],
                             "申购状态": ["暂停申购", "开放申购"], "赎回状态": ["开放赎回", "开放赎回"],
                             "下一开放日": [None, None], "购买起点": [10.0, 10.0], "日累计限定金额": [200.0, 9999999999.0],
                             "手续费": [0.15, 0.1]})
    ak.fund_purchase_em = purchases
    ak.fund_portfolio_hold_em = lambda **k: pd.DataFrame(
        {"股票代码": ["NVDA", "AAPL"], "股票名称": ["NVIDIA", "Apple"], "占净值比例": [8.0, 5.0],
         "季度": ["2026年3季度股票投资明细", "2026年1季度股票投资明细"]})
    return ak


class T(unittest.TestCase):
    def setUp(self):
        self.calls = {}
        patch = mock.patch.dict(sys.modules, {"akshare": fake_akshare(self.calls)})
        patch.start()
        self.addCleanup(patch.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_upstream_data_is_translated_to_the_schema(self):
        d = fetch.load("111111", self.tmp)
        self.assertEqual(d["errors"], {})
        self.assertEqual(d["schema"], fetch.SCHEMA)
        self.assertRegex(d["nav"][0]["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual({k: d["nav"][0][k] for k in ("unit", "growth_pct", "cum")}, {"unit": 1.0, "growth_pct": 0.1, "cum": 1.5})
        self.assertEqual(d["info"], {"name": "Sample Fund", "managers": "Zhang San", "size": None, "benchmark": None})
        self.assertEqual(d["running_fees"], [{"label": "管理费率", "value": "1.20%"}, {"label": "托管费率", "value": "0.20%"}])
        self.assertEqual(d["redemption_fees"], [{"label": "小于7天", "value": "1.50%"}])
        self.assertEqual(d["trading"]["daily_limit"], 200.0)
        self.assertTrue(d["trading"]["purchase_suspended"])
        self.assertFalse(d["trading"]["redemption_suspended"])
        self.assertEqual(d["holdings"], [{"code": "NVDA", "name": "NVIDIA", "weight_pct": 8.0, "quarter": "2026年3季度股票投资明细"}])
        out = metrics.report([d])
        for s in ("Sample Fund", "NVIDIA 8.00%", "Zhang San", "daily limit 200 CNY", "管理费率 1.20%", "Type: QDII", "1Y"):
            self.assertIn(s, out)

    def test_a_failed_part_is_recorded_and_left_out(self):
        sys.modules["akshare"].fund_fee_em = mock.Mock(side_effect=RuntimeError("page changed"))
        d = fetch.load("111111", self.tmp)
        self.assertEqual(sorted(d["errors"]), ["redemption_fees", "running_fees"])
        self.assertNotIn("running_fees", d)
        self.assertIn("nav", d)

    def test_fund_missing_from_the_purchase_list(self):
        d = fetch.load("333333", self.tmp)
        self.assertIn("not in the purchase list", d["errors"]["trading"])
        self.assertNotIn("trading", d)

    def test_same_day_cache_is_reused_and_purchase_list_is_downloaded_once(self):
        shared = {}
        a = fetch.load("111111", self.tmp, shared=shared)
        fetch.load("222222", self.tmp, shared=shared)
        self.assertEqual(self.calls["purchases"], 1)
        with mock.patch.object(fetch, "fetch", side_effect=AssertionError("should not fetch")):
            self.assertEqual(fetch.load("111111", self.tmp), a)

    def test_unusable_cache_files_are_fetched_again(self):
        path = self.tmp / "111111.json"
        good = fetch.load("111111", self.tmp)
        stale = dict(good, fetched_at="2020-01-01T00:00:00+00:00")
        for content in ("{trunc", '{"x": 1}', json.dumps(dict(good, schema=fetch.SCHEMA - 1)), json.dumps(stale)):
            path.write_text(content, encoding="utf-8")
            with mock.patch.object(fetch, "fetch", return_value=good) as f:
                self.assertEqual(fetch.load("111111", self.tmp), good)
                f.assert_called_once()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema"], fetch.SCHEMA)

    def test_code_must_be_six_digits(self):
        cache = self.tmp / "cache"
        for bad in ("../x", "12345", "1234567", "abcdef", ""):
            with self.assertRaises(ValueError):
                fetch.load(bad, cache, refresh=True)
        self.assertEqual(list(self.tmp.iterdir()), [])   # nothing written, inside or outside the cache dir

    def test_unwritable_cache_still_returns_the_data(self):
        blocker = self.tmp / "file"
        blocker.write_text("x")
        with mock.patch("sys.stderr") as err:
            d = fetch.load("111111", blocker / "cache")
        self.assertEqual(d["errors"], {})
        self.assertIn("cache not saved", "".join(c.args[0] for c in err.write.call_args_list))

    def test_cache_dir_default_and_override(self):
        with mock.patch.dict("os.environ", {"FUND_SKILL_CACHE": "/x/y"}):
            self.assertEqual(fetch.default_cache_dir(), Path("/x/y"))
        with mock.patch.dict("os.environ", {"XDG_CACHE_HOME": "/c"}, clear=True):
            self.assertEqual(fetch.default_cache_dir(), Path("/c/fund-skill"))

    def test_redemption_table_with_an_amount_column_keeps_the_rate(self):
        rows = [{"适用金额": "---", "适用期限": "小于7天", "赎回费率": "1.50%"},
                {"适用金额": "小于100万", "适用期限": "大于等于7天", "赎回费率": "0.50%"},
                {"适用期限": "大于等于2年", "赎回费率": "0.00%"},
                {"适用金额": None, "适用期限": None, "赎回费率": "0.10%"}]   # no label: nothing to print it under
        self.assertEqual(fetch.redemption_pairs(rows), [
            {"label": "小于7天", "value": "1.50%"}, {"label": "小于100万 大于等于7天", "value": "0.50%"},
            {"label": "大于等于2年", "value": "0.00%"}])

    def test_latest_quarter(self):
        q = [{"季度": "2026年1季度股票投资明细"}, {"季度": "2026年3季度股票投资明细"}]
        self.assertEqual(fetch.latest_quarter(q), q[1:])


if __name__ == "__main__":
    unittest.main()
