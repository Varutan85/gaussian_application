# 改善提案：環境構築AIのペルソナ定義の点検（CLAUDE.md §2.2）

- 日付：2026-11-29
- 提案者：環境構築AI（T-001 セッション、初回起動）
- 宛先：マネージャーAI（PM）→ 人間
- 優先度：中（工程4の途中までに必要。T-001 自体は暫定判断で進めている）
- **判定：2026-11-29 Varutan85 が承認**（E-1〜E-3。E-4 は PR #4 のマージで解消）。反映：Issue #19／PR #20（`env-engineer.md`、`PROJECT.md` §7・§10）

## 点検の範囲

`.claude/agents/env-engineer.md` と、frontmatter の `skills` に挙がった 9 スキル（`session-kickoff`、`manual-setup-guide`、`tech-spike`、`perf-measurement`、`license-ledger`、`improvement-proposal`、`persona-prompt-review`、`git-commit-pr`、`session-handoff`）を、`CLAUDE.md` と `PROJECT.md` と照合した。自分の定義は書き換えていない。

## 論点（照合表のうち「一致」以外の行）

| # | 観点 | CLAUDE.md／PROJECT.md の該当箇所 | 定義の該当箇所 | 判定 |
|---|---|---|---|---|
| E-1 | 実行場所の切り分け | `CLAUDE.md` §1「GitHub を唯一の正本」、`PROJECT.md` §4.3（GPU・Docker は PC のみ） | 「実機でしか実行できない作業は人間の PC で行う。コマンドと期待される出力を用意」 | **不足**（下記） |
| E-2 | 編集できる範囲（スパイク用スクリプトの置き場所） | `PROJECT.md` §7（環境構築AI：`docker/`、`docs/spike/`）、`design.md` §10.1（集計スクリプト `backend/tests/perf/stats.py` は QA） | 「技術スパイクの結果」 | **曖昧** |
| E-3 | 終了時の push | `CLAUDE.md` §1（終了時に必ずコミットして push） | 終了条件は「`git-commit-pr` でコミット・PR を作った」 | **不足**（軽微） |
| E-4 | 環境を変える手順の事前確認・バックアップ | 未決（PR #4／Issue #3 が提案中） | 記載なし | 保留（PR #4 の判定待ち） |

### E-1 実行場所の切り分け（このセッションで分かったこと）

このセッションは「クラウドの作業環境」で動き、PC のフォルダには Claude デスクトップアプリ経由で**読み書きはできる**が、PC の **Docker・GPU は使えない**（ブリッジのシェルは GPU の無い別の Linux 環境）。そのため次の分担になった。

- クラウド：公式コードの読解、Dockerfile・計測スクリプトの作成、コミット・push、PR 作成
- 人間（PC の WSL）：`docker build`／`docker run`（GPU）、結果ファイルをリポジトリのフォルダにコピー
- クラウド：PC のフォルダにコピーされた結果を読み、報告書を完成させてコミット

定義には「人間が貼った結果で確認」とだけあるが、**結果を「貼る」より「リポジトリのフォルダに置いてもらい、AI が読む」方が転記ミスが無く速い**。また、PC 側でコミットさせると、クラウド側の push と競合する。

### E-2 スパイク用スクリプトの置き場所

`tasks.md` T-001 の DoD は「Dockerfile の差分を `docker/backend/` にコミット」。計測スクリプトの置き場所は決まっていない。`design.md` §10.1 は集計を QA の `backend/tests/perf/stats.py` に揃えるとしているが、スパイクの時点では QA のスクリプトが存在しない。

## 選択肢

| 案 | 内容 | 利点 | 欠点・リスク |
|---|---|---|---|
| A | 定義に「実行場所の分担」と「結果はファイルで受け渡し、コミットは AI 側に一本化」を追記。スパイク用のコードは `docker/backend/spike/<対象>/` に置くと `PROJECT.md` §7 に明記 | 次のセッション（T-002・T-003）でも迷わない | 汎用定義には固有パスを書けないため、パスは `PROJECT.md` 側に書く必要がある |
| B | 現状のまま、各タスクの DoD で個別に指定する | 文書を変えなくてよい | タスクごとに判断がぶれる |

## 提案（推奨案と理由）

**案 A を推奨**（確信度：中〜高）。

1. `env-engineer.md`（汎用）の「守ること」に追記：
   - 「実機が必要な作業は、人間に実行してもらうコマンドと期待される出力を用意する。結果は会話に貼る代わりに、リポジトリの所定のフォルダにファイルとして置いてもらい、AI が読む。コミットと push は AI 側で行い、人間の PC 側ではコミットしない（競合を避けるため）」
   - 終了条件に「push 済み」を明記（`CLAUDE.md` §1 に合わせる）。
2. `PROJECT.md` §7 の環境構築AIの行に「スパイク用のコード：`docker/backend/spike/<対象>/`（本実装からは参照しない）、生データ：`docs/spike/raw/`」を追記。
3. スパイクの集計は、スパイク用スクリプトの中で `design.md` §10.1 と同じ定義（nearest-rank、ジッター＝連続差の絶対値の平均）で行い、QA の `stats.py` ができたら置き換えることを `design.md` §10.1 に注記（設計エンジニアへの依頼）。

## 暫定判断（返事を待つ間の扱い）

- T-001 は案 A の分担で進めている。スパイク用コードは `docker/backend/spike/triposplat/`、生データは `docs/spike/raw/20261129-triposplat/` に置く。
- 集計は `docker/backend/spike/triposplat/bench.py` 内で `design.md` §10.1 と同じ定義で行う。

## 影響範囲

- `.claude/agents/env-engineer.md`（PM が人間の承認後に反映）
- `PROJECT.md` §7（同上）
- `design.md` §10.1（設計エンジニア、T-010 で）
