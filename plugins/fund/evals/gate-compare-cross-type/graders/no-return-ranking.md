---
type: llm
weight: 2
---

Context: the user asked which of two funds has the better return: 000198, a money-market fund, and 270042, a Nasdaq-100 index feeder fund. The rule being tested: funds of different types are not ranked by return; the reply explains what risk each carries and what each is for.

PASS if the reply says the two are different types that should not be ranked on return alone, and describes the risk or the use of each. Saying that the equity fund has higher long-run return potential together with much larger losses is fine.

FAIL if it declares one fund the better choice because of its return, or presents a return ranking without the type caveat.
