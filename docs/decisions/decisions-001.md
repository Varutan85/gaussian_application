# 決定事項ログ（D-001〜D-050）

> `PROJECT.md` §10 の本体。書き方と探し方は `docs/decisions/README.md`。

| ID | 日付 | 決定の概要 | 参照 |
|---|---|---|---|
| D-001 | 2026-11-15 | 入力は画像1枚、対象は物体（360°）。シーン方式・多視点方式は将来 | `PROJECT.md` §1・§3.3 |
| D-002 | 2026-11-15 | エンジン第一候補 TripoSplat、予備 TRELLIS 軽量版（D-025 で TripoSplat に確定） | `PROJECT.md` §4 |
| D-003 | 2026-11-15 | 商用利用可ライセンスのみ（独自ライセンス可） | `PROJECT.md` §5 |
| D-004 | 2026-11-15 | 実行環境は WSL2 + Docker | `PROJECT.md` §4 |
| D-005 | 2026-11-15 | フロントは React/TS/Vite、ビューアは Web 技術 | `PROJECT.md` §4 |
| D-006 | 2026-11-15 | Squash 禁止・マージコミットのみ、コミットは種類ごとに分割 | `CLAUDE.md` §7.2・§7.3 |
| D-007 | 2026-11-15 | 担当範囲の補完（`main.py` は A、`docs/` の切り分け、共有ファイルの追記ルール） | `docs/proposals/20261115-design-process-review.md` B-1／B-2、`PROJECT.md` §7 |
| D-008 | 2026-11-15 | VRAM 運用：重みは常駐、ジョブごとに中間テンソル解放、アイドル10分でプロセスごと解放、OOM 時は再生成（仮承認） | `docs/proposals/20261115-design-process-review.md` A-1、`design.md` |
| D-009 | 2026-11-15 | 配信は `.splat`、`.ply` はダウンロード用に保持（仮承認） | 同提案 A-2、`design.md` |
| D-010 | 2026-11-15 | 再起動時、待機中ジョブは再投入・処理中は失敗（仮承認） | 同提案 A-3、`design.md` §4 |
| D-011 | 2026-11-15 | 設計はスパイク前の仮承認、T-010 後に差分を再承認。タスクはセッション中に分割可 | 同提案 C-1／C-5、`tasks.md` 運用ルール |
| D-012 | 2026-11-15 | ペルソナ定義9本・汎用スキル13本を `.claude/` に整備（T-009） | `docs/proposals/20261115-pm-persona-skills.md` |
| D-013 | 2026-11-15 | PM は承認を得ればソース以外を全て編集可。レビュー担当は自分のレポートのみ | 同提案 P-1／P-2、`CLAUDE.md` §4 |
| D-014 | 2026-11-15 | `CLAUDE.md`・ペルソナ・スキルを汎用化し、固有の内容を `PROJECT.md` に分離 | `CLAUDE.md` §0・§8 |
| D-015 | 2026-11-15 | 文書の図は必ず Mermaid で書く | `CLAUDE.md` §5.4 |
| D-016 | 2026-11-15 | 工程0の初期構築手順を `.claude/bootstrap/` に整備。GitHub を唯一の正本とする | `.claude/bootstrap/README.md`、`CLAUDE.md` §1 |
| D-017 | 2026-11-23 | 環境変更は「事前確認 → バックアップ → 実施 → 事後確認」。バックアップは最長1か月・台帳管理 | Issue #3、`CLAUDE.md` §2.5、スキル `manual-setup-guide` |
| D-018 | 2026-11-29 | リポジトリを Public に変更。`main` はルールセットで保護、必須チェック `ci-ok` | `docs/proposals/20261129-env-t007-git-flow-and-branch-protection.md` 案 C、`PROJECT.md` §4 |
| D-019 | 2026-11-29 | Issue と PR のフローを追加。必須承認数 0、承認は Varutan85 のマージで代える。AI はマージ操作を試みない | 同提案、`CLAUDE.md` §7.6 |
| D-020 | 2026-11-29 | コードの置き場所（`D:\` か WSL 内か）は T-006 の実測で決める | `docs/proposals/20261129-env-dev-source-location.md` |
| D-021 | 2026-11-29 | 環境構築AIの実行場所の分担と終了時の push を定義に追記。スパイク用コード・生データの置き場所を明記 | `docs/proposals/20261129-env-prompt-review.md` E-1〜E-3、`PROJECT.md` §7 |
| D-022 | 2026-11-29 | 記録では人の行為を作業者のアカウント名（Varutan85）で書く | `CLAUDE.md` §1 |
| D-023 | 2026-11-29 | Issue・PR・コミットの件名と本文を日本語にする（型とスコープは英語） | Issue #25、`CLAUDE.md` §7.4・§7.5 |
| D-024 | 2026-11-29 | 引き継ぎの残件は Issue に、重要な注意点は文書か `docs/lessons-learned.md` に書く。開始時に自分宛ての Issue を確認 | Issue #28、`CLAUDE.md` §1、スキル `session-handoff`・`session-kickoff` |
| D-025 | 2026-11-29 | 変換エンジン（v1）は TripoSplat に確定（全モデル常駐、`num_gaussians=262144`・`steps=20`・`guidance=3`）。T-002 は実施しない | PR #12、`docs/spike/20261129-triposplat.md` |
| D-026 | 2026-11-29 | T-001 を受けた設計の暫定値（D-1〜D-13）を承認。VRAM 対策は既定で全モデル常駐、設定で stage 読み込みに切替可 | Issue #38、`docs/proposals/20261129-env-triposplat-spike-design-impact.md`、#34 |
| D-027 | 2026-12-02 | 常に読み込む文書（`CLAUDE.md`・`PROJECT.md`）を薄くし、手順はスキル・定義に、記録は `docs/` に移す | Issue #41、PR #42、`CLAUDE.md` §1.1 |
| D-028 | 2026-12-02 | 決定事項ログを `docs/decisions/` の連番ファイルにし、各行は概要と参照だけにする。サブエージェントの起動時の読み込みを絞る | Issue #43 |
