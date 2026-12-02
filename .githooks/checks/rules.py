"""文章で書いていたルールを機械的に判定する（git フックと CI の共通部品）。

ルールの説明はエラーメッセージに持たせ、違反したときだけ読まれるようにする
（CLAUDE.md §1.1）。Python 標準ライブラリだけで動かす。

使い方:
  python3 rules.py commit-msg <メッセージのファイル>
  python3 rules.py commit-range <base> <head>     # 範囲内のコミットをまとめて判定
  python3 rules.py branch <ブランチ名>
  python3 rules.py pr                             # 環境変数 PR_TITLE / PR_BODY を判定
  python3 rules.py docs [<ファイル> ...]          # 省略時は git 管理下の *.md 全部
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

TYPES = ("feat", "fix", "refactor", "perf", "test", "docs", "build", "ci", "chore", "revert")
TYPES_RE = "|".join(TYPES)

# ひらがな・カタカナ・漢字のいずれかを含むか（要約が日本語かの目安）
JA_RE = re.compile(r"[぀-ヿ㐀-鿿]")

# 件名：<type>(<scope>)!: <要約>   scope と ! は任意
SUBJECT_RE = re.compile(rf"^(?:{TYPES_RE})(?:\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*$")

# 判定しないコミット（git が自動で作るもの）
EXEMPT_SUBJECT_RE = re.compile(r"^(Merge |Revert \"|fixup! |squash! |amend! )")

COMMIT_SECTIONS = ("目的:", "変更内容:", "影響・テスト:")
REFS_RE = re.compile(r"^Refs: #\d+", re.M)

BRANCH_RE = re.compile(rf"^(?:{TYPES_RE})/\d+-[a-z0-9][a-z0-9-]*$")
BRANCH_EXEMPT = {"main", "HEAD"}

PR_TITLE_RE = re.compile(rf"^(?:{TYPES_RE})(?:\([a-z0-9][a-z0-9._/-]*\))?!?: \S.* \(#\d+\)$")
PR_SECTIONS = ("## 目的", "## 変更内容", "## テスト結果")
PR_LINK_RE = re.compile(r"\b(?:Closes|Fixes|Resolves|Refs) #\d+", re.I)

# テキスト図の目印：箱の角・交差の罫線。ディレクトリのツリーで使う ├ └ │ ─ は対象外。
DIAGRAM_RE = re.compile(r"[┌┐┘┬┴┼┤╔╗╚╝╠╣╦╩╬═║]")

COMMIT_HELP = f"""\
コミットメッセージの書式（CLAUDE.md §7.4、詳細はスキル git-commit-pr）:

  <type>(<scope>): <日本語の要約。変更の種類と一致する動詞で終える>

  目的:
  - <なぜこの変更が必要か>

  変更内容:
  - <何を追加／変更／削除／リファクタしたか>

  影響・テスト:
  - <影響範囲、実行したテスト>

  Refs: #<issue番号>

- type は {", ".join(TYPES)} のどれか。scope は英小文字（省略可）。
- 1コミット＝1種類の変更（追加・変更・削除・リファクタを混ぜない。CLAUDE.md §7.3）。"""


def _clean_message(text: str) -> str:
    """git がコメントとして捨てる行（# で始まる）と、verbose の差分以降を取り除く。"""
    out = []
    for line in text.splitlines():
        if line.startswith("# ------------------------ >8 ------------------------"):
            break
        if line.startswith("#"):
            continue
        out.append(line)
    return "\n".join(out).strip()


def check_commit_message(text: str) -> list[str]:
    msg = _clean_message(text)
    if not msg:
        return []  # 空のメッセージは git 自身が止める
    subject = msg.splitlines()[0]
    if EXEMPT_SUBJECT_RE.match(subject):
        return []
    errors = []
    if not SUBJECT_RE.match(subject):
        errors.append(f"件名が `<type>(<scope>): <要約>` の形ではありません：{subject}")
    elif not JA_RE.search(subject.split(":", 1)[1]):
        errors.append(f"件名の要約を日本語で書いてください：{subject}")
    missing = [s for s in COMMIT_SECTIONS if not re.search(rf"^{re.escape(s)}", msg, re.M)]
    if missing:
        errors.append("本文に次の節がありません：" + "、".join(missing))
    if not REFS_RE.search(msg):
        errors.append("フッターに `Refs: #<issue番号>` がありません")
    return errors


def check_branch(name: str) -> list[str]:
    if name in BRANCH_EXEMPT or BRANCH_RE.match(name):
        return []
    return [
        f"ブランチ名が `<type>/<issue番号>-<概要>` の形ではありません：{name}\n"
        f"  例：feat/12-upload-api（type は {', '.join(TYPES)}。概要は英小文字・数字・ハイフン。"
        "CLAUDE.md §7.1）\n"
        "  直し方：git branch -m <新しい名前>"
    ]


def check_pr(title: str, body: str) -> list[str]:
    errors = []
    if not PR_TITLE_RE.match(title.strip()):
        errors.append(
            f"PR タイトルが `<type>(<scope>): <日本語の要約> (#<issue番号>)` の形ではありません：{title}"
        )
    elif not JA_RE.search(title):
        errors.append(f"PR タイトルの要約を日本語で書いてください：{title}")
    missing = [s for s in PR_SECTIONS if not re.search(rf"^{re.escape(s)}\s*$", body, re.M)]
    if missing:
        errors.append("PR 本文に次の見出しがありません：" + "、".join(missing))
    if not PR_LINK_RE.search(body):
        errors.append("PR 本文に `Closes #<issue番号>` がありません（Issue は全変更に必須。CLAUDE.md §7.6）")
    if errors:
        errors.append("PR の書式は CLAUDE.md §7.5 とスキル git-commit-pr §4。直したら PR を編集すれば再判定される。")
    return errors


def check_docs(paths: list[str]) -> list[str]:
    errors = []
    for p in paths:
        path = Path(p)
        if not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(lines, 1):
            if DIAGRAM_RE.search(line):
                errors.append(f"{p}:{i}: 罫線で描いた図があります：{line.strip()[:60]}")
    if errors:
        errors.append(
            "図は Mermaid（```mermaid のコードブロック）で書いてください（CLAUDE.md §5.4）。"
            "ディレクトリのツリーは ├ └ │ ─ だけで書けば対象外です。"
        )
    return errors


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def check_commit_range(base: str, head: str) -> list[str]:
    errors = []
    shas = _git("rev-list", "--no-merges", "--reverse", f"{base}..{head}").split()
    for sha in shas:
        msg = _git("log", "-1", "--format=%B", sha)
        errs = check_commit_message(msg)
        if errs:
            subject = msg.splitlines()[0] if msg else ""
            errors.append(f"コミット {sha[:7]}「{subject}」:")
            errors.extend("  - " + e for e in errs)
    if errors:
        errors.append(COMMIT_HELP)
        errors.append(
            "push 済みのコミットは書き換えず（force push 禁止。CLAUDE.md §7.1）、"
            "人間に相談してください。"
        )
    return errors


def main(argv: list[str]) -> int:
    import os

    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    if cmd == "commit-msg":
        errors = check_commit_message(Path(args[0]).read_text(encoding="utf-8"))
        if errors:
            errors.append(COMMIT_HELP)
    elif cmd == "commit-range":
        errors = check_commit_range(args[0], args[1])
    elif cmd == "branch":
        errors = check_branch(args[0])
    elif cmd == "pr":
        errors = check_pr(os.environ.get("PR_TITLE", ""), os.environ.get("PR_BODY", ""))
    elif cmd == "docs":
        files = args or [f for f in _git("ls-files", "*.md").splitlines() if f]
        errors = check_docs(files)
    else:
        print(f"不明なコマンド：{cmd}\n{__doc__}")
        return 2
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
