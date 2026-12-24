"""Check every fund code in references/peers.md against the live fund list. Needs the network.

    uv run --with 'akshare>=1.20,<2' python tests/check_peers.py

A code fails if it is not listed, is not an index fund, or is an enhanced index fund. The names are
printed so a person can confirm each one tracks the index of its row.
"""
import re, sys
from pathlib import Path
import akshare as ak

PEERS = Path(__file__).resolve().parents[1] / "plugins/fund/skills/fund/references/peers.md"


def main():
    funds = ak.fund_name_em().set_index("基金代码")
    bad = 0
    for line in PEERS.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 2 or not re.search(r"\d{6}", cells[1]):
            continue
        for code in re.findall(r"\d{6}", cells[1]):
            if code not in funds.index:
                problem, name, kind = "not in the fund list", "", ""
            else:
                name, kind = funds.at[code, "基金简称"], funds.at[code, "基金类型"]
                problem = ("not an index fund" if not kind.startswith("指数型") else
                           "enhanced index fund" if "增强" in name else "")
            bad += bool(problem)
            print(f"{'FAIL' if problem else 'ok  '} {cells[0]:28} {code} {name} [{kind}] {problem}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
