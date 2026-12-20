# tasks.md — Gaussian Application タスク一覧（v1）

> 作成：設計エンジニアAI（フェーズ2）／作成日：2026-11-15
> 前提：`CLAUDE.md`（汎用）、`PROJECT.md`（固有）、`design.md`。**1タスク＝1セッションで完結**する粒度にしてある。
> 各セッションは着手前に `CLAUDE.md` → `PROJECT.md` → `design.md` の該当節 → 本ファイルの該当タスクを読むこと。

## 運用ルール

- **担当**：`Env`＝環境構築AI、`A`＝シニアエンジニアA（UI/API）、`B`＝シニアエンジニアB（ロジック）、`QA`＝QAエンジニア、`Design`＝設計エンジニアAI、`Rev`＝レビュー担当、`Human`＝人間。
- **Issue**：着手時に GitHub Issue を起票し、下表の「Issue」列に番号を記入する（`CLAUDE.md` §7.1）。ブランチは `<type>/<issue番号>-<概要>`。
- **状態**：`[ ]` 未着手／`[~]` 作業中／`[x]` 完了／`[-]` 不要になった（理由を備考に書く）。状態と Issue 番号の更新は各タスクの担当が行う（この2列に限り全員が編集可。`CLAUDE.md` §4）。
- **共通の完了条件（全タスク）**：
  1. タスク固有の DoD をすべて満たす。
  2. CI（lint・型・ユニットテスト〔モック〕・フロントビルド）が通る。
  3. `CLAUDE.md` §7.3／§7.4 に従い、種類ごとに分けてコミットされている。PR はマージコミットでマージ。
  4. 新しい依存を追加した場合は `docs/licenses.md` に追記されている（商用利用可のみ）。
  5. 次の担当への引き継ぎ（完了／未完了／迷った点と暫定判断／注意点）を PR 本文に書いた。
  6. 担当範囲外の修正が必要になった場合は `docs/proposals/` に記録した（自分で直していない）。
- **セッションで終わらない場合**：着手時または作業中にタスクを分割してよい（例：T-106a／T-106b）。分割したら本ファイルに行を追加し、引き継ぎメモを PR か Issue に残す（2026-11-15 承認）。
- **GPU が必要なタスク**（🖥 印）は人間の PC で実行する。セッション内でコマンドを用意し、人間が実行して結果を貼る運用でよい。

## 依存関係の概要

```mermaid
flowchart TD
  subgraph P4["工程4：開発・CI 基盤構築"]
    T004["T-004 手順書"] --> HUM["Human：WSL2／Docker 導入"]
    HUM --> T001["T-001 TripoSplat 🖥"]
    HUM --> T003["T-003 ビューア／LAN"]
    T005["T-005 骨組み"] --> T006["T-006 compose"]
    T005 --> T007["T-007 CI"]
    T001 --> T008["T-008 licenses 台帳"]
    T003 --> T008
    T009["T-009 ペルソナ・スキル"]
    T001 --> T010a["T-010a 暫定値確定（T-001 分）"]
    T010a --> T010b["T-010b 暫定値確定（T-003 分）"]
    T003 --> T010b
    T010b --> APR["人間承認"]
  end
  subgraph P5B["工程5：B（ロジック）"]
    T101["T-101"] --> T102["T-102"]
    T102 --> T103["T-103"] & T104["T-104"]
    T103 & T104 --> T105["T-105"]
    T105 --> T106["T-106"] --> T107["T-107"] --> T108["T-108 🖥"] --> T109["T-109"]
  end
  subgraph P5A["工程5：A（UI/API）"]
    T201["T-201"] --> T202["T-202"] & T203["T-203"] & T204["T-204"]
    T211["T-211"] --> T212["T-212"] & T213["T-213"] & T214["T-214"] & T215["T-215"]
    T212 & T213 & T214 & T215 --> T216["T-216"] --> T217["T-217"]
  end
  T106 -.->|依存| T202 & T203
  QA5["QA：T-301〜T-307（対象タスク完了後）"]
  APR --> P5B & P5A
  P5B & P5A --> QA5
  QA5 --> R6["工程6：T-401〜T-403（並列・読み取り専用）"]
  R6 --> R7["工程7：T-501〜T-503"] --> R8["工程8：T-601〜T-603"] --> R9["工程9：T-701〜T-702"]
```

---

## 工程4：開発・CI 基盤構築

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-004 | [x] | #7 | Env | 人間向け手動セットアップ手順書（WSL2・Docker Desktop・NVIDIA Container Toolkit・`.wslconfig`） | — |
| T-001 | [x] | #11 | Env 🖥 | **【最優先】技術スパイク：TripoSplat の動作検証と計測** | T-004（人間の導入完了） |
| T-002 | [-] | | Env 🖥 | 技術スパイク：TRELLIS 軽量版（T-001 が不可の場合のみ） | T-001 |
| T-003 | [ ] | | Env | 技術スパイク：Spark ビューアのスマホ描画と LAN 到達性 | T-004 |
| T-005 | [x] | #13 | Env | リポジトリ骨組み・ツール設定 | — |
| T-005b | [ ] | | Env | T-009 から回された作業：レビュー担当の Write 制限フック、frontmatter `skills:` とペルソナ指定起動の動作確認（T-005 から分割、2026-11-29） | T-005、人間の承認（フックの内容） |
| T-006 | [ ] | | Env | docker compose（開発用・GPU 用 backend、mock 用） | T-005 |
| T-007 | [x] | #15 | Env | GitHub Actions CI とブランチ保護 | T-005 |
| T-008 | [ ] | | Env | `docs/licenses.md` 台帳の初版 | T-001, T-003 |
| T-009 | [~] | | PM／Design | ペルソナ定義（`.claude/agents/` 9本）と汎用スキル（`.claude/skills/` 13本）の整備 | — |
| T-010a | [x] | #34 | Design | スパイク結果を受けた `design.md` の暫定値確定（T-001 の分。2026-12-20 に T-010 から分割） | T-001 |
| T-010b | [ ] | #34 | Design | スパイク結果を受けた `design.md` の暫定値確定（T-003 の分）と、差分の再承認 | T-010a, T-003 |

### T-004 手動セットアップ手順書
- 内容：`docs/setup/01-windows-wsl2-docker.md`。管理者権限が必要な手順を人間が実施できるように書く。WSL2 有効化、Ubuntu 導入、Docker Desktop（WSL2 バックエンド）、NVIDIA ドライバ確認、GPU のコンテナ内確認（`docker run --rm --gpus all nvidia/cuda:<ver>-base nvidia-smi`）、`.wslconfig`（memory=10GB、swap=8GB）、Docker のデータ置き場（ドライブ容量の確認）。
- DoD：
  - 各手順に「確認コマンドと期待される出力」がある。
  - よくある失敗（仮想化無効、WSL のバージョン、ドライバ不一致）と対処がある。
  - 人間が手順通りに実施し、`nvidia-smi` がコンテナ内で動いたことを PR に記録した。

### T-001 技術スパイク：TripoSplat（`PROJECT.md` §11-1）
- 内容：GPU コンテナで公式推論コードを動かし、`design.md` §10.2 の P1〜P4・P8 を計測。`design.md` §5.1 の `EngineAdapter` 形で呼べるか（段階分割、進捗フック、`num_gaussians`、seed、OOM 例外の型）を確認。
- 計測：固定画像5〜10枚（自作または CC0）、ウォーム状態で各3回。`num_gaussians` を 262144／131072／65536 の3水準。VRAM ピーク（torch と nvidia-smi）、RAM ピーク、処理時間 P50/P95、段階別時間、初回ロード時間、出力 PLY のサイズと SH 次数。
- DoD：
  - `docs/spike/20261xxx-triposplat.md` に結果（条件・生データ・P50/P95/最大・ジッター）と「採用可／不可」の判断、根拠を記載。
  - 依存（torch・CUDA のバージョン、内部依存 BiRefNet・DINOv3 等）とライセンスを列挙。
  - 動作した Dockerfile の差分を `docker/backend/` にコミット（動かなかった場合も試行内容を記録）。
  - 人間に結果を報告した。

### T-002 技術スパイク：TRELLIS 軽量版
- 前提：T-001 で「不可」と判断された場合のみ。可なら `[-]` にする。
- DoD：T-001 と同じ計測・同じ形式の報告書 `docs/spike/20261xxx-trellis.md`。

### T-003 技術スパイク：ビューアと LAN
- 内容：
  1. 最小 HTML（Vite）で Spark ＋ three.js を動かし、サンプル `.splat`／`.ply` を PC Chrome とスマホ（人間の手持ち機種）で表示。FPS・フレーム時間（`design.md` §10.2 P6 の簡易版）を計測。Gaussian 数 65k／131k／262k で比較。`.splat` と `.ply` の画質差を目視比較（スクリーンショット）。
  2. スマホから WSL2 上のコンテナに到達する方法を検証（WSL の mirrored モード、または NAT＋`netsh portproxy`）。Windows ファイアウォールの受信規則（プライベートのみ）。
  3. CSP（`design.md` §9.4）で Spark が動くか確認。
- DoD：`docs/spike/20261xxx-viewer-lan.md` に結果と推奨値（Gaussian 数上限、`devicePixelRatio` 上限、ネットワーク方式）。LAN 手順は `docs/setup/02-lan-access.md` に記載。

### T-005 リポジトリ骨組み・ツール設定
- 内容：`design.md` §2 のディレクトリ（空の `__init__.py`、`.gitkeep`）、`backend/pyproject.toml`（ruff、mypy strict、pytest、マーカー `gpu`）、`frontend/`（Vite＋React＋TS strict、ESLint、Prettier、Vitest）、`.gitignore`（`/data`、`*.ply`、`*.splat`、`.env`）、`.env.example`、`.editorconfig`。
- DoD：`ruff check`、`mypy`、`pytest`（0件でも成功）、`npm run lint`、`npm run build`、`npm test` がローカルで通る。

### T-006 docker compose
- 内容：`docker-compose.dev.yml`（backend：GPU、`ENGINE` 切替可、ソースは bind mount／データは名前付きボリューム `gs-data`・`gs-models`、Vite dev server）。`docker/backend/Dockerfile`（CUDA、T-001 の結果を反映）、`Dockerfile.ci`（CPU、torch なし）。
- DoD：
  - `ENGINE=mock` で backend が起動し、`/api/v1/health` が 200（中身はスタブで可）。
  - データとモデルが bind mount ではなく名前付きボリュームに置かれていることを `docker volume inspect` で確認。
  - 日本語パス配下からビルド・起動できる。

### T-007 CI とブランチ保護
- 内容：`.github/workflows/ci.yml`（backend：ruff・mypy・pytest `-m "not gpu"`、frontend：lint・型・Vitest・build。後で Playwright を追加できる形）。リポジトリ設定（`main` 保護、Squash／Rebase 無効、CI 必須、force push 禁止）の手順を `docs/setup/03-github.md` に書く（設定は人間が行う）。
- 追加内容（承認済み提案 `docs/proposals/20261115-design-git-flow-rules.md`）：`CLAUDE.md` §7（Git／GitHub運用ルール）に「7.6 Issue と PR のフロー」を追記する原案を作り人間の承認を得る。ブランチ保護に「CI 全通過＋人間の承認1件」を設定する手順、Issue テンプレート（`.github/ISSUE_TEMPLATE/task.md`）を用意する。
- DoD：ダミー PR で CI が走り、失敗時にマージできないことを確認した。7.6 が `CLAUDE.md` に反映され、以後の変更が Issue＋PR 経由になっている。

### T-008 ライセンス台帳
- DoD：`docs/licenses.md` に、T-001／T-003 時点の全依存（Python・npm・モデル重み）を「名称／バージョン／ライセンス／用途／注意事項」で記載。判断に迷うものは人間に報告済み。

### T-009 ペルソナ定義・スキルの整備（PM／Design）
- 状況：`.claude/` に配置済み。PM・レビュー担当の権限は人間が確定し、`CLAUDE.md` §3・§4 と `PROJECT.md` §7・§10 に反映済み。その後、人間の指示で `CLAUDE.md`・ペルソナ・スキルを汎用化し、固有の内容を `PROJECT.md` に分離した（2026-11-15）。経緯は `docs/proposals/20261115-pm-persona-skills.md`。
- DoD：
  - ~~人間が提案（P-1〜P-5）を判定し、承認された内容が CLAUDE.md §3・§9 に反映された。~~ ✅ 2026-11-15
  - ~~人間が `_claude_draft` を `.claude` にリネームした。~~ ✅ 2026-11-15
  - 環境構築AI が T-005 で、レビュー担当の Write を `docs/review/` 配下に限定するフック（PreToolUse）を用意した（人間の承認後）。
  - 環境構築AI が T-005 で、frontmatter の `skills:` の自動読み込みと、ペルソナを指定した起動方法が使っている Claude Code で動くか確認し、結果を記録した。
  - 各ペルソナが初回起動時に `persona-prompt-review` を実施する（T-001 の環境構築AIのセッションから開始）。

### T-010 設計の暫定値確定（Design）
- 2026-12-20 に、T-001 の結果で決まる分（T-010a）と T-003 の結果で決まる分（T-010b）に分割した（Issue #34）。
- T-010a（完了）：提案 `docs/proposals/20261129-env-triposplat-spike-design-impact.md` D-1〜D-13（決定 D-026）を `design.md` §0・§1・§3.3・§3.4・§3.9・§4.4・§5.1・§5.3・§5.4・§6.2・§6.3・§8・§10.2・§11 に反映した。T-111 を不要にし、T-105／T-106／T-108 の DoD を更新した。
- T-010b の DoD：
  - T-003 の結果で `design.md` §11 の残りの【暫定】（`DEFAULT/MAX_NUM_GAUSSIANS`、`ENGINE_OFFLOAD` の既定、`devicePixelRatio` の上限、WSL2 ネットワークモード、`.splat` の量子化の見え方）を確定し、【暫定】印を外す（または変更理由を記載）。
  - 性能基準を変える場合は根拠を記載して人間の承認を得た。影響するタスクの DoD を更新した。
  - T-010a と T-010b の差分を Varutan85 が再承認した（`design.md` 冒頭のステータスを更新）。

---

## 工程5：実装・テスト開発

### B（ロジック）

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-101 | [ ] | | B | core：設定・ドメイン例外・ErrorCode・ログ・ID/時刻 | T-005 |
| T-102 | [ ] | | B | storage：SQLite 接続・マイグレーション・Repository | T-101 |
| T-103 | [ ] | | B | storage：FileStore（UUID パス・安全な結合・空き容量） | T-101 |
| T-104 | [ ] | | B | core：画像検証・正規化・EXIF 除去 | T-101 |
| T-105 | [ ] | | B | engine：EngineAdapter 定義・MockEngine・formats（PLY→splat、サムネイル） | T-101, T-103 |
| T-106 | [ ] | | B | jobs：JobService・ワーカープロセス・Dispatcher・状態遷移 | T-102, T-104, T-105 |
| T-107 | [ ] | | B | jobs：ウォッチドッグ（クラッシュ・タイムアウト・OOM 後の再生成）・起動時回収・アイドルアンロード | T-106 |
| T-108 | [ ] | | B 🖥 | engine：TripoSplatEngine | T-105, T-010a |
| T-109 | [ ] | | B | アセットサービス：一覧・取得・削除・孤立ファイル掃除 | T-102, T-103 |
| T-111 | [-] | | B 🖥 | engine：TrellisEngine（T-002 で採用した場合のみ）。T-001 で TripoSplat が採用可になったため不要（決定 D-025） | T-002, T-105 |

#### T-101 core
- 参照：`design.md` §3.10、§8。
- DoD：`Settings` が環境変数から読める（既定値は §8 の表通り。`ENGINE_OFFLOAD`・`TRIPOSPLAT_REVISION` を含む）。`ErrorCode` に §3.10 の全コード。ユニットテスト（正常系）。`pyproject.toml` に実行時の依存を追加した場合は、`.github/workflows/ci.yml` のインストール手順の変更を環境構築AIに依頼した（Issue #30、`docs/lessons-learned.md` L-5）。

#### T-102 storage：DB
- 参照：`design.md` §6.1、§4.2。
- DoD：起動時にマイグレーションが冪等に適用される。`JobRepository.transition()` が不正遷移で例外を出す。`idempotency_key` で既存ジョブを引ける。カバレッジ 80%以上。

#### T-103 storage：FileStore
- 参照：`design.md` §6.2、§9.2。
- DoD：ID が UUID 以外なら例外。結合後のパスがベース外なら例外。空き容量取得。ファイル名はホワイトリストのみ。

#### T-104 画像検証
- 参照：`design.md` §9.1。
- DoD：JPEG/PNG/WebP を受理、HEIC を識別、その他を拒否。解凍爆弾・解像度上限を検出。保存物に EXIF/XMP が無い。向き（EXIF Orientation）が反映される。正常系ユニットテスト（異常系は QA の T-302）。

#### T-105 engine 基盤
- 参照：`design.md` §5.1、§5.2、§6.3。
- DoD：`EngineAdapter` Protocol と型。`MockEngine` が §5.2 の全 `MOCK_FAIL_MODE` を実装。`formats.py` が 3DGS PLY を読み、`.splat` を書き、bbox を返す。座標変換（Y-up）を公式の `to_splat_bytes()` と同じにする（`design.md` §6.3。実物の突き合わせは T-108）。サムネイル（256px WebP）生成。torch を import しない。生成した `.splat` を Spark で読めることを T-003 のページで1回確認した。

#### T-106 ジョブ実行
- 参照：`design.md` §1.2、§3.3、§3.4、§4。
- DoD：MockEngine で「作成→queued→preparing→processing→succeeded」が実ワーカープロセスで通る結合テスト（正常系）。キュー上限で `QUEUE_FULL`。同時実行が常に1件。進捗が単調増加。API プロセスが torch を import していない（テストで確認）。同じ入力・同じ `seed` の MockEngine の出力が、ワーカー経由でも一致する（`design.md` §5.1 `supports_seed`）。

#### T-107 信頼性
- 参照：`design.md` §1.2 ウォッチドッグ、§4.3、§4.4。
- DoD：`crash`／`hang`／`oom` の各モードでジョブが正しいコードで `failed` になり、次のジョブが成功する。起動時回収（§4.3 の1〜4）。アイドルアンロード後に次のジョブが `preparing` を経由する。

#### T-108 TripoSplatEngine 🖥
- 参照：`design.md` §5.3、T-001 の報告書。
- DoD：`@pytest.mark.gpu` のテストで実画像から PLY が出る。段階進捗が出る。OOM（`num_gaussians` を過大にする等で誘発）が `EngineOutOfMemoryError` になり、ワーカー再生成後に次のジョブが成功する。ロード済み処理時間を3回計測して PR に記載。重みのリビジョンが固定されている（`TRIPOSPLAT_REVISION`、`/models/triposplat`）。sampling の進捗がステップ単位で出る。デコード前に `torch.manual_seed(seed)` を設定し、同じ画像・同じ seed で PLY が一致することを確認した（一致しなければ `supports_seed=False` にして PR に記載）。`ENGINE_OFFLOAD=stage` でも生成でき、VRAM ピークが下がることを記録した。`formats.py` の `.splat` が公式の `to_splat_bytes()` と一致する。本実装のワーカー（別プロセス）での VRAM・RAM を記録した（Issue #35）。

#### T-109 アセット管理
- 参照：`design.md` §3.5〜§3.8、§4.3-3/4。
- DoD：カーソルページング。論理削除→ファイル削除。削除失敗分の再試行。参照されていない入力画像の削除。

### A（UI/API）

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-201 | [ ] | | A | API 基盤：app factory・lifespan・共通エラー形式・X-Request-Id・CORS | T-101 |
| T-202 | [ ] | | A | `GET /health` | T-201, T-106 |
| T-203 | [ ] | | A | `POST /jobs`・`GET /jobs/{id}`・`GET /jobs?status=active` | T-201, T-104, T-106 |
| T-204 | [ ] | | A | `/assets` 系（一覧・メタ・file・thumbnail・download・DELETE） | T-201, T-109 |
| T-211 | [ ] | | A | フロント基盤：ルーティング・API クライアント・エラー辞書・レイアウト | T-005 |
| T-212 | [ ] | | A | S1 アップロード画面 | T-211 |
| T-213 | [ ] | | A | S2 進捗画面（ポーリング・バックオフ・復帰） | T-211 |
| T-214 | [ ] | | A | S3 ビューア（Spark）＋ perf 計測モード | T-211, T-010b |
| T-215 | [ ] | | A | S4 一覧画面（サムネイル・削除） | T-211 |
| T-216 | [ ] | | A | 共通：サーバー状態バナー（通信断・停止・準備中）・ヘッダ進捗 | T-213 |
| T-217 | [ ] | | A | スマホ最適化（タッチ操作・レイアウト・実機確認） | T-212〜T-216 |

#### T-201 API 基盤
- 参照：`design.md` §3.1、§9.3。
- DoD：例外ハンドラが全例外を §3.1 形式に変換（422 も）。スタックトレースを返さない。CORS は設定値のオリジンのみ。lifespan で起動時回収（T-107）→ディスパッチャ開始の順。`pyproject.toml` に実行時の依存（FastAPI 等）を追加した場合は、`.github/workflows/ci.yml` のインストール手順の変更を環境構築AIに依頼した（Issue #30）。

#### T-202〜T-204 各エンドポイント
- 参照：`design.md` §3.2〜§3.9。
- DoD（共通）：レスポンスが `schemas.py` の Pydantic モデルで定義され OpenAPI に出る。正常系ユニットテスト。
- T-202 追加：GPU 情報（空き VRAM を含む）は NVML から取り、`torch.cuda.mem_get_info()` を使わない（`design.md` §3.9）。
- T-203 追加：受信中に 20MB を超えたら読み込みを打ち切る。`Idempotency-Key` で重複作成しない。`Location` ヘッダ。
- T-204 追加：`/file` が `ETag`・`Range`・長期キャッシュヘッダを返す。download のファイル名が §3.7 の形式。

#### T-211 フロント基盤
- 参照：`design.md` §3.10、§7.4、§13。
- DoD：`api/client.ts`（タイムアウト、`NETWORK_ERROR`／`REQUEST_TIMEOUT` への変換、`VITE_API_BASE_URL`）。`api/errors.ts` に全コードの文言・対処。OpenAPI から型を生成する仕組み（`openapi-typescript` 等、ライセンス確認）または手書き型＋契約テスト用のエクスポート。

#### T-212 S1 アップロード
- 参照：`design.md` §7.1、§7.5、§7.4（HEIC 案内）。
- DoD：プレビュー、クライアント検査（形式・サイズ・0バイト）、送信中のボタン無効化、`Idempotency-Key`、アップロード進捗。PC はドラッグ＆ドロップ可。

#### T-213 S2 進捗
- 参照：`design.md` §4、§7.2、§7.4。
- DoD：5状態と stage 表示、待ち順位、経過時間、失敗時の再実行・別画像。リロードで復帰。通信断時に指数バックオフし、復帰後に自動再開。完了で S3 へ自動遷移。

#### T-214 S3 ビューア
- 参照：`design.md` §7.3、§10.2 P6・P7。
- DoD：回転・ズーム・パン（マウスとタッチ）、初期カメラを bbox から決定、オンデマンド描画、読み込み進捗、WebGL2 非対応表示、離脱時の dispose。`?perf=1` でフレーム時間統計（P50/P95/P99・ジッター・閾値超え率）を表示し JSON を保存できる。PC Chrome で 60fps 前後を確認。

#### T-215 S4 一覧
- DoD：グリッド、さらに表示、削除確認ダイアログ、削除後に一覧から消える、0件時の案内。

#### T-216 状態バナー
- DoD：`design.md` §7.4 の通信断・停止・準備中の3種。`/health` を 10秒間隔で確認（画面が非表示の間は停止）。

#### T-217 スマホ最適化
- DoD：Pixel 7／iPhone 14 のビューポートで崩れない。ピンチ・2本指パンがページスクロールと競合しない（`touch-action`）。人間の実機で S1→S4 を一通り操作し、結果を PR に記載。

### QA

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-301 | [ ] | | QA | API 結合テスト（正常系）＋契約テスト（エラーコード一致・OpenAPI） | T-202〜T-204, T-211 |
| T-302 | [ ] | | QA | 異常系テスト一式（`PROJECT.md` §7 必須観点＋design.md §12 追加観点） | T-301 |
| T-303 | [ ] | | QA | 信頼性テスト（再起動・クラッシュ・ハング・OOM〔mock〕・アイドルアンロード） | T-107, T-301 |
| T-304 | [ ] | | QA | E2E（Playwright：Desktop・Pixel 7・iPhone 14、MockEngine）＋ CI 組み込みの依頼 | T-212〜T-216 |
| T-305 | [ ] | | QA 🖥 | GPU テスト（実エンジンでの生成・OOM・ロード/アンロード） | T-108 |
| T-306 | [ ] | | QA | 性能計測スクリプト（`backend/tests/perf/`・`e2e/perf/`・stats.py） | T-106, T-214 |
| T-307 | [ ] | | QA | 実機確認手順書（スマホ・PC）とテスト報告書テンプレート | T-217 |

#### T-301 結合・契約
- DoD：全エンドポイントの正常系。`ErrorCode`（Python）と `errors.ts` の値が一致することを検証するテスト。OpenAPI スナップショットとフロント型の差分検出。

#### T-302 異常系
- 必須観点（全件）：連打（重複送信：同一キー／別キーの両方）、空ファイル・0バイト、拡張子偽装（`.jpg` の PNG、`.png` の実行ファイル、HEIC を `.jpg` に改名）、巨大ファイル（20MB ちょうど／20MB＋1バイト／`Content-Length` 偽装）、非対応形式（GIF・BMP・HEIC・SVG）、通信断・タイムアウト（フロント：Playwright のネットワーク遮断）、サーバー再起動（T-303 と分担）、OOM（mock）、存在しない ID、削除済みアセットへのアクセス。
- 追加観点：解凍爆弾、解像度上限、EXIF（GPS）除去の検証、パストラバーサル文字列、キュー満杯（429）、ディスク不足（507）、二重削除、不正な `options`。
- DoD：観点ごとに最低1件のテストがあり、観点→テスト名の対応表を `backend/tests/README.md` に記載。

#### T-303 信頼性
- DoD：処理中にサーバープロセスを kill → 再起動後に `SERVER_RESTARTED`、`queued` は再投入されて完了。`crash`／`hang`／`oom` の後に次のジョブが成功。

#### T-304 E2E
- DoD：S1→S2→S3→S4→削除 の通しシナリオが3ビューポートで通る。エラー表示（415・413・OOM・通信断）のシナリオ。CI への組み込みは Env への依頼として `docs/proposals/` に記載（または T-007 の拡張として Env が実施）。依頼には「追加した E2E のジョブを `ci-ok` の `needs` に入れる」ことを含める（入れ忘れると失敗してもマージできてしまう。Issue #30）。

#### T-305 GPU テスト 🖥
- DoD：`pytest -m gpu` が人間の PC で通り、結果（ログ・VRAM ピーク）を PR に記載。

#### T-306 性能計測スクリプト
- 参照：`design.md` §10。
- DoD：P1〜P8 を計測できるスクリプトと実行手順。`stats.py` が n・平均・P50/P95/P99・最大・標準偏差・ジッター・P99−P50 を出す（ユニットテスト付き）。モックで一度動かし、出力形式のサンプルを `docs/perf/` に置いた。

#### T-307 実機手順書
- DoD：`docs/perf/manual-device-check.md`（実機での操作確認と P6 計測の手順、記録表）。

---

## 工程6：多角的コードレビュー（並列・読み取り専用）

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-400 | [x] | | Human／PM | レビュー用エージェント定義 3本の準備（T-009 で作成。`.claude/agents/*-reviewer.md`、ツールは Read/Grep/Glob＋自分のレポート用 Write） | — |
| T-401 | [ ] | | Rev | refactor-reviewer | T-400 |
| T-402 | [ ] | | Rev | performance-reviewer（平均だけでなく P99・ジッターを監査。必要なら計測ツール作成依頼書を添付） | T-400 |
| T-403 | [ ] | | Rev | security-reviewer（design.md §9 の各項目を照合） | T-400 |

- DoD（共通）：`docs/review/YYYYMMDD-<種別>.md` に、指摘ごとに「重要度／該当箇所／根拠／推奨対応」を記載（書式は `code-review-report` スキル）。ソースコード・設計書は一切編集していない。3本そろったら PM が `review_report.md` に統合する。

## 工程7：レビュー反映・計測実施

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-500 | [ ] | | Human | `review_report.md` の指摘の採否判断 | T-401〜T-403 |
| T-501 | [ ] | | A／B | 採用された指摘の修正（指摘1件または関連する数件ごとに1セッション） | T-500 |
| T-502 | [ ] | | QA＋Human 🖥 | 性能計測（design.md §10.2 P1〜P8、工程7のサンプル数）と報告 | T-501, T-306 |
| T-503 | [ ] | | QA | 回帰テスト（全テスト＋E2E＋GPU） | T-501 |

- T-502 DoD：`docs/perf/` に結果。基準未達の項目は原因仮説と対策案を `docs/proposals/` に記録し人間に報告。

## 工程8：CD 構築・ドキュメント整備

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-601 | [ ] | | Env | 本番相当の `docker-compose.yml`（web=nginx＋backend、公開ポート1つ、セキュリティヘッダ、`restart: unless-stopped`） | T-503 |
| T-602 | [ ] | | Env | ローカルデプロイ手順・起動/停止/更新/バックアップ（`gs-data` ボリューム）手順 | T-601 |
| T-603 | [ ] | | Env | `README.md` 最新化（概要・使い方・LAN 外公開禁止の注意・トラブルシュート）、CI/CD 全実行 | T-602 |

## 工程9：受け入れテスト

| ID | 状態 | Issue | 担当 | タスク | 依存 |
|---|---|---|---|---|---|
| T-701 | [ ] | | Design | 受け入れテスト項目書（`docs/acceptance.md`：Must 6項目・エラー5種・性能基準・§5.4 の前提） | T-010b（工程5と並行して作成可） |
| T-702 | [ ] | | Human | 受け入れテストの実施と判定 | T-603, T-701 |

---

## 引き継ぎ（設計エンジニアAI → 人間）

- 工程4の最初に人間の作業（T-004 の手順に沿った WSL2／Docker／NVIDIA Container Toolkit の導入）が必要。T-005〜T-007 は導入前でも並行して進められる。
- T-108（実エンジン）は T-010a（T-001 の反映。2026-12-20 完了）の後、T-214（ビューア）は T-010b（T-003 の反映）の後に着手する。
- 担当範囲・運用に関する提案は `docs/proposals/20261115-design-process-review.md` を参照。
