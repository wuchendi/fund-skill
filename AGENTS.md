# AGENTS.md

Guidance for coding agents working in this repository. `CLAUDE.md` is a one-line `@AGENTS.md` import; edit this file, never that stub.

## Project overview

A Claude Code plugin marketplace with one plugin (`fund`) that holds one skill (`fund`): a health check (`check`) and a side-by-side comparison (`compare`) for Chinese off-exchange mutual funds. The skill's prompt files tell the model how to route and reply; two Python scripts fetch the data and compute every number the reply may quote.

## Repository structure

```
.claude-plugin/marketplace.json     marketplace manifest
plugins/fund/
  .claude-plugin/plugin.json        plugin manifest
  skills/fund/
    SKILL.md                        routing, hard rules, reply rules
    references/                     check.md, compare.md, peers.md, fund-types.md, pitfalls.md
    scripts/fetch.py                AKShare fetch, translated into the skill's own schema, + daily JSON cache
    scripts/metrics.py              analyze() + render(): metrics as Markdown or JSON (standard library only)
    scripts/*.lock                  uv lock files for the two scripts
  evals/                            behavioral eval cases, see evals/README.md
tests/                              unit tests for the scripts
```

## Commands

```bash
uv run --with pandas python -m unittest discover tests
uv run plugins/fund/skills/fund/scripts/metrics.py 017436 --peer 270042 --max-loss 20
claude plugin eval plugins/fund --allow-tools Bash --ablation none --no-publish
```

The tests use a fake `akshare` module and never touch the network; `tests/test_fetch.py` needs only `pandas`.

## Conventions

### Scripts

- Python runs through `uv`. Each script declares its dependencies in an inline metadata block (`# /// script`) at the top, so `uv run <script>` works from any directory with nothing installed. The blocks in `fetch.py` and `metrics.py` must stay identical. There is no `pyproject.toml` or `requirements.txt`.
- Dependencies are pinned in `fetch.py.lock` and `metrics.py.lock`. After changing a dependency block, run `uv lock --script` on both scripts and commit both lock files.
- `fetch.py` is the only file that knows upstream names (column labels, indicator names, status words). It translates everything into the schema documented at its top; `metrics.py` and its tests use that schema only. `tests/test_repo.py` fails if upstream names appear in `metrics.py`.
- The cache file carries a `schema` number. Bump `SCHEMA` in `fetch.py` whenever the cached structure changes, so older files are fetched again instead of being read with missing fields.
- In `metrics.py`, `analyze()` computes a plain result and `render()` prints it. Add a figure to `analyze()` first, then to `render()`. Tests assert on the result (values, check ids), and on wording only where the wording is the point.
- The cache lives in `~/.cache/fund-skill` (`FUND_SKILL_CACHE` or `--cache` overrides it), never inside the skill directory. A cache that cannot be read or written must not stop a report.
- `metrics.py` imports only the standard library. `akshare` is imported inside `fetch.fetch()` so the metrics and their tests run without it.
- A failed fetch is recorded under `errors` in the cache file and shown at the top of the report. Never substitute a default, an estimate or a value from another source for missing data.
- Every number the skill may quote must be produced by `metrics.py`. When the skill needs a new figure, add it to the report, not to the prompt files.
- A change to script behavior comes with a unit test. A bug fix starts with a test that reproduces it.
- Paths are resolved from the script's own location, not the working directory: the skill is run from wherever the user happens to be.

### Language

- Files are in English: prompt files, script output, comments, tests, docs.
- Three things stay in Chinese on purpose:
  - Upstream field names and API arguments (`净值日期`, `单位净值走势`, ...). They are what AKShare returns and expects.
  - The trigger phrases in the `description` of `SKILL.md`. Users ask in Chinese and the description is what gets matched.
  - The user turns in `plugins/fund/evals/*/prompt.md`. They simulate Chinese-speaking users, and the reply-language graders depend on that.

### Prompt files

- `SKILL.md` holds routing and the rules that apply to every reply. Steps that belong to one command go in that command's file under `references/`.
- Refer to scripts as `uv run <skill dir>/scripts/...`. Never write a path relative to the repository root in a prompt file.
- Fund codes in `references/peers.md` are checked against the live fund list before they are added: run `tests/check_peers.py` (it needs the network, so it is not a unit test). Never add a code from memory.
- When a rule in `SKILL.md` changes, add or update the eval case that pins it, and keep the case table in `plugins/fund/evals/README.md` current.

### Versioning

The version appears three times and the three must match (`tests/test_repo.py` checks this): twice in `.claude-plugin/marketplace.json` (`metadata.version` and the plugin entry) and once in `plugins/fund/.claude-plugin/plugin.json`. Bump it when anything under `plugins/fund/skills/` changes. Changes to `evals/` and `tests/` alone need no bump.

## CI

`.github/workflows/ci.yml` runs the unit tests on every push to `main` and on pull requests. `.github/workflows/smoke.yml` fetches one real fund with the locked dependencies and requires every part to arrive, then checks the peer fund codes, because the unit tests use a fake data source. It runs only when started by hand (`gh workflow run smoke.yml`). Actions are pinned to commit hashes. The eval suite is not part of CI: it calls a model and costs money.

## Boundaries

- This is an educational tool. Nothing in the skill may predict returns, promise an outcome or place an order, and no change may weaken the hard rules in `SKILL.md` that enforce this.
- Do not commit `.tmp/` or `plugins/fund/evals/results/`.
- Licensed under AGPL-3.0-only (`LICENSE`).
