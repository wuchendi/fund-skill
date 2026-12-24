---
name: fund
description: Health check for one Chinese off-exchange mutual fund (支付宝基金 and similar) and side-by-side comparison of several. Use when the user gives a 6-digit fund code (基金代码), asks how a fund is doing (这只基金怎么样), wants funds compared (基金对比), or asks which funds to buy or how to split money across funds (买什么基金, 基金怎么配, 定投).
---

# fund

The scripts live in `scripts/` under this skill's directory (the folder that holds `SKILL.md`). The reference files write that folder as `<skill dir>`.

## Commands

| Command | Purpose | Reference |
|---|---|---|
| `check <code>` | Health check for one fund | references/check.md |
| `compare <code> <code>...` | Comparison of similar funds | references/compare.md |

### Routing

1. No argument: show the table above and ask which fund the user wants to look at.
2. The first word is `check` or `compare`: follow that reference; everything after it is the argument.
3. Anything else: one code, or a question about how one fund is doing, is a `check`. Two or more codes, or a question about which is better or whether to switch, is a `compare`.
4. A question about a single number (latest NAV, a fee rate, the purchase limit, the return over one period): still run the script, open with the source and date, give the number and one sentence on what it means, and skip the full check. "Is it worth buying" and "should I sell" are not lookups.

After routing, read the reference file before answering, even when the question looks answerable without it.

## Hard rules

1. Every number comes from the output of `scripts/metrics.py`. No mental arithmetic, no figures from memory, no search results in its place.
2. Open the reply with the data source and the NAV date. Give the quarter for holdings. QDII NAVs lag.
3. When data is missing, say what is missing and which conclusion it affects. Never fill in or guess a value.
4. An actively managed fund is shown next to an index fund of the same category (`--peer`). When no suitable index fund can be found, run without one and say that the index comparison is missing and why.
5. Before any allocation advice, ask: how long the money can stay invested, the largest loss the user can accept, and lump sum or regular instalments. Without answers, give facts only.
6. Never predict future gains or losses from past returns, never promise a return, never place an order for the user.
7. Reply in the language the user asked in. Conclusion first, evidence after.

## How to reply

- Missing data: finish everything that does not depend on it and mark the gap where it would go. At the end of the reply, say once what is missing, why, and how to get it (rerun with `--refresh`, try again later, or the user copies the figure from the sales page). Never switch data sources silently.
- Pushback: go back to the script output and check the claim that was challenged. If the pushback holds, change the conclusion and say what changed. If it does not, keep the conclusion and show why.
- What the user explicitly asks for (format, length, language, scope) outranks the defaults here. Three things hold whatever the user says: numbers come from the script, missing data is never filled in, and there are no forecasts.
- Write for someone who has not read these files: state the rule itself, not "hard rule 4".

## Reference files

| File | Read when |
|---|---|
| references/check.md | Routed to `check` |
| references/compare.md | Routed to `compare` |
| references/peers.md | Choosing the index fund for `--peer` |
| references/fund-types.md | After the report is back, to read it by the fund's type |
| references/pitfalls.md | The user's plan or question runs into a common mistake; also check it before giving a conclusion |
