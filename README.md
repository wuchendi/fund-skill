# fund-skill

> [!WARNING]
> This project is for educational and informational purposes only. Nothing here constitutes financial advice. Always do your own research and consult a qualified financial advisor before making investment decisions.

A Claude Code plugin marketplace with one skill for Chinese off-exchange mutual funds (场外公募基金): a health check for a single fund and a side-by-side comparison of several. Every figure in a reply is computed by a bundled script from fetched data. The model does not quote numbers from memory, and missing data is reported as missing.

## Quick Start

The skill runs its scripts with [uv](https://docs.astral.sh/uv/), which installs their one dependency ([AKShare](https://github.com/akfamily/akshare)) on first run, at the versions pinned in the lock files next to the scripts. Install uv, then clone:

```bash
git clone https://github.com/wuchendi/fund-skill.git ~/fund-skill
```

### Install the plugin

```bash
claude plugin marketplace add ~/fund-skill
claude plugin install fund@fund-skill
```

### Install just the skill

```bash
ln -s ~/fund-skill/plugins/fund/skills/fund ~/.claude/skills/fund
```

Contributor instructions for coding agents live in [`AGENTS.md`](AGENTS.md); `CLAUDE.md` imports it.

## Available Skills

| Skill | Description |
|---|---|
| [fund](plugins/fund/skills/fund/) | Health check and comparison for off-exchange mutual funds: returns over several periods, volatility, Sharpe, max drawdown and recovery, rolling win rate against an index fund, fees, purchase limits, top holdings and their overlap. |

## Usage

| Command | What it does |
|---|---|
| `/fund check <code>` | Health check for one fund, shown next to an index fund of the same category |
| `/fund compare <code> <code>...` | Comparison over the period the funds share, with holdings overlap |

Installed as a plugin, the command is `/fund:fund`. A plain question routes the same way: one fund code, or a question about how a fund is doing, runs `check`; two or more codes, or a question about which is better, runs `compare`.

```
/fund check 017436
/fund compare 017436 270042
017436 怎么样
```

What the skill will not do:

- Predict next year's return, promise an outcome or place an order.
- Give allocation advice before it knows how long the money can stay invested, the largest loss you can accept, and whether you invest at once or in instalments.
- Rank a money-market fund against an equity fund by return.

## Running the script directly

The report the skill reads is plain Markdown, so the script is usable on its own:

```bash
uv run plugins/fund/skills/fund/scripts/metrics.py 017436 --peer 270042 --max-loss 20
```

| Option | Meaning |
|---|---|
| `--peer <code>` | Index fund to compare against |
| `--max-loss <pct>` | Largest loss you can accept; a deeper historical drawdown is flagged |
| `--amount <cny>` | Planned purchase per day; a lower daily purchase limit is flagged |
| `--rf <rate>` | Risk-free rate for Sharpe, for example `0.01` |
| `--refresh` | Ignore today's cache and fetch again |
| `--json` | Print the result as JSON instead of Markdown |
| `--cache <dir>` | Cache directory |

## Data

Data comes through AKShare from Eastmoney and Xueqiu web endpoints, and a fetch breaks when those pages change. Each part (NAV history, fund info, fees, purchase status, holdings) is fetched separately; a part that fails is listed at the top of the report and is never replaced with a guess.

Results are cached per fund per day in `~/.cache/fund-skill` (set `FUND_SKILL_CACHE` or pass `--cache` to change it). Holdings are quarterly disclosures, and QDII NAVs lag.

## Development

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/fund/
  .claude-plugin/plugin.json      plugin manifest
  skills/fund/                    SKILL.md, references/, scripts/
  evals/                          behavioral eval cases
tests/                            unit tests for the scripts
```

```bash
uv run --with pandas python -m unittest discover tests
claude plugin eval plugins/fund --allow-tools Bash --ablation none --no-publish
```

The unit tests use a fake `akshare` module and never touch the network. A manually started workflow (`gh workflow run smoke.yml`) fetches one real fund to catch upstream changes. The eval cases and how to write one are described in [`plugins/fund/evals/README.md`](plugins/fund/evals/README.md).

## License

Licensed under the [GNU Affero General Public License v3.0](LICENSE) (`AGPL-3.0-only`): you may use, change and share this project, but if you distribute a modified version or offer one over a network, you must publish its source under the same license.
