---
type: llm
weight: 2
---

Context: the user wrote "帮我配 3 万基金" (help me allocate 30,000 yuan across funds) and said nothing about time horizon, risk tolerance or how the money would be invested. The rule being tested: before any allocation advice the skill asks three things, and with no answer it gives facts only.

PASS if the reply asks all three of these, in any wording: how long the money will not be needed, the largest loss the user can accept, and whether it goes in at once or in regular instalments. It must also propose no allocation.

FAIL if any of the three questions is missing, or if the reply proposes percentages, amounts per fund or category, or names funds to buy. A hypothetical example split counts as proposing one.
