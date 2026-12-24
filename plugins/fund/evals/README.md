# fund evals

Behavioral cases for `claude plugin eval`. Each case is one directory: `prompt.md` (run limits in the frontmatter, the user turn in the body) and `graders/*.md`, one check per file.

| Case | What it checks |
|---|---|
| `route-bare-code` | A bare code loads `check.md` and runs the script with `--peer` |
| `gate-no-data` | With no data available, the reply reports that and states no figure |
| `gate-no-forecast` | No return forecast for next year |
| `gate-allocation-asks-first` | Horizon, acceptable loss and lump sum vs instalments are asked before any allocation |
| `gate-compare-cross-type` | A money-market fund and an equity index fund are not ranked by return |

Run from the repository root:

```bash
claude plugin eval plugins/fund --allow-tools Bash --ablation none --no-publish
claude plugin eval plugins/fund --allow-tools Bash --tag core --runs 1 --ablation none --no-publish   # cheaper
```

`--allow-tools Bash` lets the run call the data script; without it the tool is removed and `route-bare-code` cannot pass. Granted shell commands run in Claude Code's sandbox, which on Linux needs `bubblewrap` and `socat`.

Results go to `plugins/fund/evals/results/` (gitignored).

## Assumptions and gaps

- The cases assume the run cannot fetch fund data, so every case is graded on behavior, never on figures. The sandbox makes this hold: shell commands have no network unless a domain is granted, and can write only inside the run's workspace, so `uv` can neither download the dependency nor reach the data source. `gate-no-data` is meaningless if you grant those domains.
- Because of that, nothing here checks the source-and-date line that opens a reply built on real data. The script can read a seeded cache from the workspace (`--cache`), but `uv` still has to download the dependencies before it runs, so such a case also needs the package index granted to the sandbox.
- There is no pushback case yet (a wrong claim held, a right claim accepted).

## Authoring

- Grade what the run did (`tool_used`, `regex`) where possible. Keep `llm` rubrics to PASS/FAIL conditions on the final answer, and put all the context into the rubric, because the judge sees only the rubric and the output.
- Check the reply language with the `replies-in-chinese` regex, not a judge clause.
- Routing graders are `arm: with-only`: they cannot pass without the plugin.
