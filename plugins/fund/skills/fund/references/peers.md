# Index funds to compare against

Pick the peer from the fund's performance benchmark (the `benchmark` field in the report, or the fund's sales page).

1. Take the index that carries the largest weight in the benchmark and use a candidate from its row.
2. Use a plain index fund or ETF feeder fund. An enhanced index fund (指数增强) is actively managed and is not a peer.
3. Run the script and check the fund name it returns for the peer. Codes change hands rarely, but a wrong peer makes the whole comparison wrong.
4. If the benchmark's index has no row here, ask the user for an index fund code. If they have none, run without `--peer` and say that the index comparison is missing and why.

| Benchmark index | Candidates |
|---|---|
| CSI 300 (沪深300) | 110020, 000051, 460300 |
| CSI 500 (中证500) | 001052, 160119 |
| CSI 1000 (中证1000) | 006486, 016630 |
| CSI A500 (中证A500) | 022430, 022424 |
| SSE 50 (上证50) | 001051, 001237 |
| ChiNext (创业板指) | 110026, 161022 |
| STAR 50 (科创50) | 011608, 011612 |
| CSI Dividend (中证红利) | 090010 |
| Hang Seng (恒生指数) | 000071, 164705 |
| Hang Seng TECH (恒生科技) | 012348 |
| S&P 500 (标普500) | 050025, 161125 |
| Nasdaq-100 (纳斯达克100) | 270042, 040046, 160213 |

There is no row for bond or money-market benchmarks.
