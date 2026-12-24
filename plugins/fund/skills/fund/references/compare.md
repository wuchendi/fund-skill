# compare <code> <code>...

1. First check that the fund types match, from the `Type` line of each fund in the report and [fund-types.md](fund-types.md). Money-market, bond and equity funds are not ranked against each other by return; describe the risk and the use of each instead.
2. `uv run <skill dir>/scripts/metrics.py <code1> <code2> [--peer <index fund>]`
3. The script has already cut the data to the common period, so give its start and end dates when quoting figures. A fund launched later shortens the period; say so.
4. Reply with one comparison table, the three largest differences, and the holdings overlap. High overlap means holding both does not diversify.
