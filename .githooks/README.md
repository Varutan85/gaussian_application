# .githooks — ルールの機械的な判定

`CLAUDE.md` に文章で書いていたルールのうち、機械で判定できるものをここで止める。説明はエラーメッセージに書いてあり、違反したときだけ読めばよい（`CLAUDE.md` §1.1）。

| フック | 判定すること |
|---|---|
| `commit-msg` | コミットメッセージの書式（§7.4） |
| `pre-commit` | main への直接コミット、Markdown のテキスト図（§5.4）、秘密情報（gitleaks が入っていれば。§2.4） |
| `pre-push` | ブランチ名（§7.1）、main への直接 push |

同じ判定を CI（`.github/workflows/ci.yml` の `rules`・`secrets`）でも行う。CI では加えて PR のタイトルと本文（§7.5）、PR の全コミットを判定する。判定の本体は `checks/rules.py`（Python 標準ライブラリのみ）。

## 有効にする

クローンごとに1回：

```sh
git config core.hooksPath .githooks
```

Claude Code のセッションでは、`.claude/settings.json` の SessionStart フックが自動で設定する。Python 3.9 以上が無い環境ではフックは判定を飛ばす（CI で止まる）。
