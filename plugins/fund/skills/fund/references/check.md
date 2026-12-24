# check <code>

1. Pick the peer: choose an index fund of the same category from this fund's performance benchmark, following [peers.md](peers.md), and tell the user which one you chose and why. When the benchmark is not known yet, run the script once without `--peer` to read it, then run again with the peer.
2. `uv run <skill dir>/scripts/metrics.py <code> --peer <index fund> [--max-loss N] [--amount N]`
3. Read the `Type` line of the report and the matching section of [fund-types.md](fund-types.md).
4. Order of the reply:
   - Data source and date
   - One-sentence conclusion
   - Return and risk, next to the index fund
   - Fees and trading limits: the fund's sales page is authoritative
   - Holdings and managers
   - Checks that were triggered
   - What would change this conclusion
