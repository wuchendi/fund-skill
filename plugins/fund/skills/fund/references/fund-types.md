# Reading a fund by its type

The report's `Type` line gives the category. It decides which figures mean something.

## Money-market (货币型)

The script has no NAV history for these funds: they are quoted as income per 10,000 units and a 7-day annualized yield, not as a moving NAV. The report will say there is no NAV data. Say that this skill cannot measure a money-market fund, and do not quote a yield from memory. Their use is holding cash, so do not compare one with a bond or equity fund on return.

## Bond (债券型, 指数型-固收)

- Drawdown and volatility are on a much smaller scale than for equity funds. A drawdown of a few percent is large for a pure bond fund. Do not call a bond fund safe because its numbers look small next to an equity fund's.
- 混合一级 and 混合二级 bond funds may hold convertible bonds or stocks. If the report lists stock holdings for a bond fund, say so: part of its return and drawdown comes from equities.
- The recovery date matters more than the depth: say how long the worst drawdown took to recover.
- There are no index candidates for bond funds in peers.md, so follow its step 4.

## Actively managed equity and mixed (股票型, 混合型)

- The index comparison is the main evidence. Report the period returns next to the peer, the rolling 1-year win rate, and whether the extra return came with a deeper drawdown.
- Top 10 concentration and the holdings quarter show how concentrated the bets are. Holdings are a quarterly snapshot, so do not describe them as what the fund holds today.
- Manager names come from the report. The script has no tenure data, so do not state how long a manager has run the fund.
- 混合型-灵活 and 混合型-偏债 funds can move between stocks and bonds. An equity index is only a partial peer for them; say so.

## Index and ETF feeder (指数型)

- Returns should track the index, so the useful differences between two funds on the same index are running fees, purchase limits and trading status.
- A feeder fund holds its target ETF and discloses no stock holdings. Concentration and overlap do not apply.
- A gap between two funds on the same index is a fact to report, not a reason to forecast that it continues.

## QDII (QDII-*, 指数型-海外股票)

- NAVs are published with a lag, and the fund does not trade on the foreign market's holidays. A suspended purchase or redemption status around a holiday is usually temporary; report it as the status on the fetch date.
- Returns are in CNY, so they include currency moves.
- Daily purchase limits can be very low. Always state the limit.

## FOF, REITs, commodity and other types

The script's return and risk figures still apply to the NAV. The holdings section does not describe these funds well, because it lists stock holdings only. Say which parts of the report are not informative.
