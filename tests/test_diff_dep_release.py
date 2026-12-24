"""🧪 API差分・依存リスク・リリースノートのテスト。"""

import unittest

from kigaketto_urakata import api_diff, dep_risk, release_notes


class ApiDiffTest(unittest.TestCase):
    def test_added_removed_type(self):
        old = {"a": 1, "b": {"c": "x"}, "gone": True}
        new = {"a": "1", "b": {"c": "x", "d": [1]}, "fresh": None}
        diff = api_diff.diff_json(old, new)
        self.assertTrue(any("$.fresh" in item for item in diff.added))
        self.assertTrue(any("$.b.d" in item for item in diff.added))
        self.assertTrue(any("$.gone" in item for item in diff.removed))
        self.assertTrue(any("number → string" in item for item in diff.type_changed))
        self.assertFalse(diff.ok)

    def test_values_opt_in(self):
        old, new = {"a": 1}, {"a": 2}
        self.assertTrue(api_diff.diff_json(old, new).ok)
        diff = api_diff.diff_json(old, new, include_values=True)
        self.assertEqual(len(diff.value_changed), 1)

    def test_list_length_and_bool_type(self):
        diff = api_diff.diff_json({"a": [1, 2], "b": True}, {"a": [1], "b": 1})
        self.assertTrue(any("要素数" in item for item in diff.value_changed))
        self.assertTrue(any("boolean → number" in item for item in diff.type_changed))


class DepRiskTest(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(dep_risk.classify_change("^1.2.3", "^2.0.0"), "major")
        self.assertEqual(dep_risk.classify_change("^1.2.3", "^1.3.0"), "minor")
        self.assertEqual(dep_risk.classify_change("==1.2.3", "==1.2.4"), "patch")
        self.assertEqual(dep_risk.classify_change("==2.0.0", "==1.0.0"), "downgrade")
        self.assertEqual(dep_risk.classify_change(">=1.0", ">=1.0"), "unchanged")

    def test_package_json_compare(self):
        old = dep_risk.parse_package_json(
            '{"dependencies": {"a": "^1.0.0", "b": "^1.0.0"},'
            ' "devDependencies": {"c": "^1.0.0"}}')
        new = dep_risk.parse_package_json(
            '{"dependencies": {"a": "^2.0.0", "d": "^1.0.0"}}')
        report = dep_risk.compare_deps(old, new)
        kinds = {change.name: change.kind for change in report.changes}
        self.assertEqual(kinds["a"], "major")
        self.assertEqual(kinds["b"], "removed")
        self.assertEqual(kinds["c"], "removed")
        self.assertEqual(kinds["d"], "added")
        self.assertEqual(report.changes[0].name, "a")  # 💡 リスク順

    def test_requirements_parse(self):
        deps = dep_risk.parse_requirements(
            "# コメント\nRequests[security]==2.31.0\nflask>=3.0; python_version>'3.9'\n-r other.txt\n")
        self.assertEqual(deps["requests"], "==2.31.0")
        self.assertEqual(deps["flask"], ">=3.0")
        self.assertNotIn("other", deps)


class ReleaseNotesTest(unittest.TestCase):
    def test_classify_scope_breaking(self):
        item = release_notes.classify(
            release_notes.Commit(subject="feat(api)!: 新エンドポイント", hash="abc1234"))
        self.assertEqual(item.category, "feat")
        self.assertEqual(item.scope, "api")
        self.assertTrue(item.breaking)

    def test_breaking_in_body(self):
        item = release_notes.classify(release_notes.Commit(
            subject="fix: 修正", body="BREAKING CHANGE: 仕様変更"))
        self.assertTrue(item.breaking)

    def test_generate(self):
        commits = release_notes.parse_commit_text(
            "feat: 機能追加\nfix(core): バグ修正\ndocs: README更新\n"
            "よくわからないコミット\nabc1234 chore: 整理\n")
        notes = release_notes.generate_notes(commits, version="v0.2.0", date="2026-12-24")
        self.assertIn("## v0.2.0（2026-12-24）", notes)
        self.assertIn("新機能", notes)
        self.assertIn("**core**: バグ修正", notes)
        self.assertIn("その他", notes)
        self.assertIn("（abc1234）", notes)


if __name__ == "__main__":
    unittest.main()
