# .claude/ — ペルソナ定義とスキル（汎用）

> 種別：**汎用**。どのプロジェクトにもそのまま持ち込めるよう、プロジェクト固有の値は書かない（`CLAUDE.md` §8）。
> 固有の値・パス・基準は `PROJECT.md` の節を参照する。
> 経緯：`docs/proposals/20261115-pm-persona-skills.md`（2026-11-15 人間承認）

## 文書の関係

```mermaid
flowchart LR
  C["CLAUDE.md<br/>汎用：プロセス・原則・役割"] -- "@PROJECT.md で読み込み" --> P["PROJECT.md<br/>固有：目的・要件・具体値・担当範囲マップ"]
  A[".claude/agents/*.md<br/>汎用：ペルソナ"] -- "節番号で参照" --> P
  A -- "従う" --> C
  S[".claude/skills/*/SKILL.md<br/>汎用：手順・書式"] -- "従う" --> C
  A -- "使う" --> S
```

## ペルソナ一覧（agents/）

| ファイル | ペルソナ | 主な工程 | ツール | 起動のしかた |
|---|---|---|---|---|
| `project-manager.md` | マネージャーAI（PM） | 1、各工程の境目、6の統合 | Read/Grep/Glob/Write/Edit/Web（承認を得ればソース以外すべて編集可） | 人間が新規セッションで起動 |
| `design-engineer.md` | 設計エンジニアAI | 2、設計の再入、受け入れ項目書 | Read/Grep/Glob/Write/Edit/Web/Bash（git・gh のみ） | 同上 |
| `env-engineer.md` | 環境構築AI | 4、8 | Read/Grep/Glob/Write/Edit/Bash/Web | 同上 |
| `senior-engineer-a.md` | シニアエンジニアA（UI/API） | 5、7 | Read/Grep/Glob/Write/Edit/Bash/Web | 1タスク1セッション |
| `senior-engineer-b.md` | シニアエンジニアB（ロジック） | 5、7 | Read/Grep/Glob/Write/Edit/Bash/Web | 1タスク1セッション |
| `qa-engineer.md` | QAエンジニア | 5、7 | Read/Grep/Glob/Write/Edit/Bash | 1タスク1セッション |
| `refactor-reviewer.md` | リファクタレビュー | 6 | **Read/Grep/Glob＋Write（自分のレポートのみ）** | PM セッションからサブエージェントとして3本並列 |
| `performance-reviewer.md` | 性能レビュー | 6 | **Read/Grep/Glob＋Write（自分のレポートのみ）** | 同上 |
| `security-reviewer.md` | セキュリティレビュー | 6 | **Read/Grep/Glob＋Write（自分のレポートのみ）** | 同上 |

## スキル一覧（skills/）

| スキル | 用途 | 使うペルソナ |
|---|---|---|
| `session-kickoff` | セッション開始手順（読む順番・範囲確認・Issue/ブランチ） | 実装系・設計・環境・PM |
| `session-handoff` | 終了時の引き継ぎ（完了／未完了／迷った点／注意点） | 実装系・設計・環境・PM |
| `improvement-proposal` | `docs/proposals/` の改善提案テンプレート | 全員（レビュー担当を除く） |
| `persona-prompt-review` | 自分の定義と CLAUDE.md・PROJECT.md の照合 | 全員（レビュー担当を除く） |
| `proposal-triage` | 提案の精査と人間への報告 | PM |
| `task-breakdown` | tasks.md の分解・DoD の書き方 | 設計 |
| `git-commit-pr` | コミット分割・日本語のメッセージ・PR／Issue のタイトルと本文 | 実装系・設計・環境 |
| `tech-spike` | 技術スパイクの計画・実施・報告 | 環境 |
| `perf-measurement` | P50/P95/P99・ジッターの計測と報告 | 環境・B・QA・性能レビュー |
| `abnormal-case-testing` | 異常系の観点表と対応表 | QA |
| `code-review-report` | 読み取り専用レビューの出力形式 | レビュー3本 |
| `license-ledger` | 依存ライセンスの確認と台帳 | 環境・A・B・セキュリティレビュー |
| `manual-setup-guide` | 環境を変更する作業の手順書（事前確認→バックアップ→実施→事後確認、`CLAUDE.md` §2.5） | 環境 |

## 起動のしかた（人間向け）

### 工程1〜5・7・8（人間リレー）
新しいセッションを開き、最初のメッセージで次のように指示する。

```
あなたは .claude/agents/senior-engineer-b.md のペルソナです。
定義と CLAUDE.md・PROJECT.md を読み、tasks.md の T-xxx を担当してください。
```

- Claude Code の `--agent` オプション等でペルソナを直接指定できる場合はそれでもよい（使っているバージョンで要確認）。
- 定義の frontmatter の `skills:` は、起動時にスキルの**本文ごと**読み込む指定。毎回必ず使うもの（`session-kickoff`、レビュー担当の `code-review-report`）だけを書く。その他のスキルは各定義の「使う場面で読むスキル」に一覧し、その場面になってから読む（`CLAUDE.md` §1.1）。
- サブエージェントとして起動するときは、指示にタスク ID と読む節を書く（例：「T-xxx を担当。`design.md` は §3・§6 だけ読む」）。定義の点検が必要なときだけ「最初に `persona-prompt-review` を実施」と添える。

### 工程6（並列レビュー）
PM セッションで「refactor-reviewer、performance-reviewer、security-reviewer を並列に起動し、対象 <範囲／コミット> をレビューさせて」と指示する。各レビュー担当は自分のレポートを `docs/review/YYYYMMDD-<種別>.md` に書く（ソースと設計書は編集しない）。PM が3本を `review_report.md` に統合する。

## 別のプロジェクトで使うとき
1. `bootstrap/README.md`（工程0）に従って、Claude の設定・GitHub の最小準備・作業場所のルールを整える。アカウント単位の設定は初回のみ。
2. `CLAUDE.md` と `.claude/` をそのままコピーする。
3. `PROJECT.md` を `bootstrap/PROJECT.template.md` から同じ節構成（`CLAUDE.md` §8）で書く。特に §7（担当範囲マップ：各ペルソナのパスと「ソースコード」の範囲）は必須。
4. 各ペルソナを初めて使うときは、呼び出し側が `persona-prompt-review` での自己点検を指示する。プロジェクトに合わない点は `PROJECT.md` 側で吸収し、汎用文書は書き換えない（どうしても必要なら PM が改訂案を出す）。

## 変更のルール
- 定義を初めて使うときと更新したときは、呼び出し側（人間または PM）が `persona-prompt-review` での自己点検を指示し、ペルソナは結果を提案として出す。**自分の定義は書き換えない。**
- 改訂は PM が案を作り、人間が承認したものだけを反映する。汎用文書なので、他プロジェクトでも通用する内容かを必ず確認する。
