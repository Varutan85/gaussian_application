"""rules.py のテスト（CI の rules ジョブで実行する。標準ライブラリの unittest のみ）。"""

import tempfile
import unittest
from pathlib import Path

import rules

GOOD_MSG = """feat(api): アップロードの受付を追加する

目的:
- 画像を受け付けるため

変更内容:
- POST /api/v1/jobs を追加した

影響・テスト:
- pytest で確認した

Refs: #12
"""


class CommitMessageTest(unittest.TestCase):
    def test_good(self) -> None:
        self.assertEqual(rules.check_commit_message(GOOD_MSG), [])

    def test_scope_optional_and_comments_ignored(self) -> None:
        msg = GOOD_MSG.replace("feat(api)", "docs") + "# git のコメント行\n"
        self.assertEqual(rules.check_commit_message(msg), [])

    def test_english_subject(self) -> None:
        msg = GOOD_MSG.replace("アップロードの受付を追加する", "Add upload endpoint")
        self.assertTrue(any("日本語" in e for e in rules.check_commit_message(msg)))

    def test_bad_type(self) -> None:
        msg = GOOD_MSG.replace("feat(api)", "feature(api)")
        self.assertTrue(rules.check_commit_message(msg))

    def test_missing_refs_and_sections(self) -> None:
        errors = rules.check_commit_message("fix: 不具合を修正する\n\n本文だけ\n")
        self.assertEqual(len(errors), 2)

    def test_merge_is_exempt(self) -> None:
        self.assertEqual(rules.check_commit_message("Merge branch 'main' into x\n"), [])


class BranchTest(unittest.TestCase):
    def test_names(self) -> None:
        for ok in ("feat/12-upload-api", "docs/43-reduce-subagent-load", "main"):
            self.assertEqual(rules.check_branch(ok), [], ok)
        for ng in ("feature/12-x", "docs/token-saving", "fix/12_Upload", "feat/x-12"):
            self.assertTrue(rules.check_branch(ng), ng)


class PullRequestTest(unittest.TestCase):
    BODY = "## 目的\nx\n## 変更内容\ny\n## テスト結果\nz\n\nCloses #45\n"

    def test_good(self) -> None:
        self.assertEqual(rules.check_pr("ci: ルールを機械で止める (#45)", self.BODY), [])

    def test_title_without_issue(self) -> None:
        self.assertTrue(rules.check_pr("ci: ルールを機械で止める", self.BODY))

    def test_body_missing(self) -> None:
        errors = rules.check_pr("ci: ルールを機械で止める (#45)", "## 目的\nx\n")
        self.assertTrue(any("テスト結果" in e for e in errors))
        self.assertTrue(any("Closes" in e for e in errors))


class DocsTest(unittest.TestCase):
    def _check(self, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.md"
            p.write_text(text, encoding="utf-8")
            return rules.check_docs([str(p)])

    def test_tree_is_allowed(self) -> None:
        self.assertEqual(self._check("```\nsrc/\n├── a\n│   └── b\n└── c\n```\n"), [])

    def test_ui_arrow_is_allowed(self) -> None:
        self.assertEqual(self._check("マージボタン右の ▼ を押す\n"), [])

    def test_box_diagram(self) -> None:
        self.assertTrue(self._check("```\n┌──┐\n│A │\n└──┘\n```\n"))


if __name__ == "__main__":
    unittest.main()
