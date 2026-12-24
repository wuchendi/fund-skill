import json, re, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/fund/skills/fund"


class T(unittest.TestCase):
    def test_versions_match(self):
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        plugin = json.loads((ROOT / "plugins/fund/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
        versions = {market["metadata"]["version"], market["plugins"][0]["version"], plugin["version"]}
        self.assertEqual(len(versions), 1, versions)

    def test_scripts_declare_the_same_dependencies(self):
        blocks = {re.match(r"# /// script\n(?:#.*\n)*?# ///\n", (SKILL / "scripts" / f).read_text(encoding="utf-8"))[0]
                  for f in ("fetch.py", "metrics.py")}
        self.assertEqual(len(blocks), 1)

    def test_scripts_have_identical_lock_files(self):
        locks = {(SKILL / "scripts" / f"{f}.lock").read_text(encoding="utf-8") for f in ("fetch.py", "metrics.py")}
        self.assertEqual(len(locks), 1)

    def test_metrics_knows_no_upstream_names(self):
        source = (SKILL / "scripts/metrics.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[\u4e00-\u9fff]", source), "upstream names belong in fetch.py")

    def test_reference_files_named_in_skill_exist(self):
        for ref in re.findall(r"references/[\w-]+\.md", (SKILL / "SKILL.md").read_text(encoding="utf-8")):
            self.assertTrue((SKILL / ref).exists(), ref)


if __name__ == "__main__":
    unittest.main()
