# design.md — Gaussian Application 設計書（v1）

> 作成：設計エンジニアAI（フェーズ2）／作成日：2026-11-15
> 前提：`CLAUDE.md`（フェーズ1確定版）。本書と `CLAUDE.md` が矛盾する場合は `CLAUDE.md` が優先する。
> ステータス：**仮承認済み（2026-11-15、スパイク前の仮承認）**。T-010 で暫定値を確定した後、差分のみ人間が再承認する。技術スパイク（T-001〜T-003）の結果を受けて §11 の「スパイク後に確定する値」を更新する（T-010）。
> 記法：【暫定】＝スパイク結果または人間の判断で変わりうる値。【提案】＝`docs/proposals/` に改善提案として記録済みの事項。

---

## 0. 設計の要点（1分で読める版）

| 論点 | 決定 |
|---|---|
| プロセス構成 | `backend` コンテナ内で **API プロセス（uvicorn）** と **GPU ワーカープロセス（1つ）** を分離。ワーカーが落ちても API は生き残り、ワーカーを殺せば VRAM は確実に解放される |
| VRAM 運用 | モデル重みはワーカーに**常駐**（ロード済み状態で P95 90秒を狙う）。ジョブ終了ごとに中間テンソルを解放（`empty_cache`）。**アイドル10分でワーカーごとアンロード**【暫定】。OOM 時はワーカーを再起動 |
| 状態保存 | SQLite（WAL）をジョブ・アセットの唯一の正とする。ファイル実体は Docker ボリューム `/data` |
| 配信形式 | 生成元 `.ply`（保存・ダウンロード用）→ サーバーで **`.splat`（32B/Gaussian）に変換して配信**。262,144個で約8.4MB、§8.1 の30MB以下を満たす |
| ビューア | **Spark（@sparkjsdev/spark、MIT）** v2.x ＋ three.js。WebGL2。バージョンは固定（pin） |
| 進捗取得 | 2秒間隔のポーリング（SSE は v1 では採用しない） |
| LAN 公開 | 本番相当は `web`（nginx：静的配信＋`/api` リバースプロキシ）だけをポート公開。同一オリジンになるため CORS は原則不要だが、開発用に許可リストを設定可能にする |
| サムネイル | 背景除去後の入力画像（エンジンの前処理結果）を 256px WebP に縮小して使う。3D からのレンダリングはしない |

---

## 1. コンポーネント構成

### 1.1 全体図

```
[スマホ/PC ブラウザ]
   │  HTTP (LAN, 例: http://192.168.x.x:8080)
   ▼
┌──────────────── docker compose ───────────────────────────────────┐
│ web (nginx)                     backend (GPU, NVIDIA runtime)       │
│  ├ / → frontend 静的ファイル      ┌───────────────────────────────┐ │
│  └ /api → backend:8000  ───────▶│ API プロセス (uvicorn/FastAPI) │ │
│                                  │  ├ api/ ルーティング・スキーマ  │ │
│                                  │  ├ jobs/ JobService・Dispatcher │ │
│                                  │  └ storage/ Repository          │ │
│                                  │        │ multiprocessing(spawn) │ │
│                                  │        ▼ cmd/event キュー        │ │
│                                  │ GPU ワーカープロセス（1つ）      │ │
│                                  │  └ engine/ EngineAdapter         │ │
│                                  │     (TripoSplat / TRELLIS / Mock)│ │
│                                  └───────────────────────────────┘ │
│  volumes: gs-data:/data（SQLite・画像・生成物）                      │
│           gs-models:/models（HF キャッシュ・重み）                   │
└────────────────────────────────────────────────────────────────────┘
```

### 1.2 プロセスの責務

| プロセス | 責務 | 持たないもの |
|---|---|---|
| API プロセス | HTTP 受付、入力検証、DB 読み書き、ジョブ投入、ワーカー監視（死活・再起動）、ワーカーからのイベントを DB に反映 | GPU・torch（import しない。API の応答時間と起動時間を守るため） |
| GPU ワーカー | モデルのロード／アンロード、推論、出力ファイル書き出し（`.ply`、`.splat`、サムネイル）、進捗イベント送信 | DB 接続（**DB は API プロセスだけが書く**。SQLite の多重書き込みを避ける） |

- ワーカーは `multiprocessing.get_context("spawn")` で起動する（CUDA と fork の相性問題を避ける）。
- 通信：`cmd_queue`（API→ワーカー：`RunJob`、`Unload`、`Shutdown`）、`event_queue`（ワーカー→API：`Loading`、`Loaded`、`Progress`、`Completed`、`Failed`、`Unloaded`）。イベントは dataclass を pickle で渡す。
- **ディスパッチャ**（API プロセス内の asyncio タスク）が「DB 上で最も古い `queued` ジョブ」を1件ずつワーカーに渡す。同時実行は常に1件（§5.3）。
- **ウォッチドッグ**：ワーカーの `is_alive()` を1秒ごとに確認。実行中に死んだら当該ジョブを `failed`（`ENGINE_CRASHED` または直前に OOM 兆候があれば `GPU_OUT_OF_MEMORY`）にしてワーカーを再生成する。ジョブごとのタイムアウト（既定 600秒【暫定】）を超えたらワーカーを強制終了し `JOB_TIMEOUT` にする。

### 1.3 なぜこの構成か（検討した代替案）

| 案 | 不採用理由 |
|---|---|
| API プロセス内のスレッドで推論 | OOM・CUDA エラー・セグフォで API ごと落ちる。VRAM を確実に解放する手段が無い |
| Celery / Redis | 同時実行1件・単一マシンには過剰。コンテナと依存が増える |
| API とワーカーを別コンテナ | 推奨構成だが、SQLite をコンテナ間で共有するとロックとファイル監視が難しくなる。v1 は同一コンテナ・別プロセスで十分。アダプタ境界を保つので将来分離は可能 |

---

## 2. ディレクトリ構成

`CLAUDE.md` §9 の担当範囲に合わせる。（）内は担当。

```
gaussian_application/
├─ CLAUDE.md                     （人間承認でのみ変更）
├─ design.md / tasks.md          （設計）
├─ README.md                     （環境構築：工程8で最新化）
├─ docker-compose.yml            （環境構築）本番相当：web + backend
├─ docker-compose.dev.yml        （環境構築）開発：backend + vite dev server
├─ .env.example                  （環境構築）設定値の雛形（秘密情報は入れない）
├─ docker/
│  ├─ backend/Dockerfile         （環境構築）CUDA ベース、GPU 用
│  ├─ backend/Dockerfile.ci      （環境構築）CPU のみ・モックエンジン
│  └─ web/Dockerfile, nginx.conf （環境構築）
├─ .github/workflows/ci.yml      （環境構築）
├─ backend/
│  ├─ pyproject.toml             （環境構築：ツール設定／依存追加は各担当が提案）
│  ├─ app/
│  │  ├─ main.py                 （A）app factory、ルーター登録、lifespan
│  │  ├─ api/                    （A）
│  │  │  ├─ routes_jobs.py, routes_assets.py, routes_health.py
│  │  │  ├─ schemas.py           Pydantic レスポンス／リクエスト
│  │  │  ├─ errors.py            例外 → エラーレスポンス変換
│  │  │  └─ deps.py              依存注入（サービス取得）
│  │  ├─ core/                   （B）
│  │  │  ├─ config.py            Settings（pydantic-settings、環境変数）
│  │  │  ├─ errors.py            ドメイン例外 + ErrorCode 列挙
│  │  │  ├─ image_validation.py  マジックバイト・サイズ・解像度・EXIF除去
│  │  │  ├─ ids.py, clock.py     UUID 生成、時刻（テストで差し替え）
│  │  │  └─ logging.py
│  │  ├─ storage/                （B）
│  │  │  ├─ db.py                SQLite 接続、マイグレーション
│  │  │  ├─ migrations/0001_init.sql
│  │  │  ├─ repositories.py      JobRepository, AssetRepository
│  │  │  └─ files.py             FileStore（UUID パス、安全な結合、空き容量確認）
│  │  ├─ jobs/                   （B）
│  │  │  ├─ service.py           JobService（作成・照会・冪等性・キュー上限）
│  │  │  ├─ dispatcher.py        Dispatcher + Watchdog（API プロセス側）
│  │  │  ├─ worker.py            ワーカープロセスのメインループ
│  │  │  ├─ messages.py          cmd/event の dataclass
│  │  │  └─ recovery.py          起動時のゾンビ回収
│  │  └─ engine/                 （B）
│  │     ├─ base.py              EngineAdapter（Protocol）、データ型
│  │     ├─ registry.py          設定値 → アダプタ生成
│  │     ├─ mock.py              MockEngine（CI 用）
│  │     ├─ triposplat.py        TripoSplatEngine
│  │     ├─ trellis.py           TrellisEngine（スパイク結果次第）
│  │     └─ formats.py           PLY 読込、.splat 書き出し、サムネイル
│  └─ tests/                     （QA。A/B は自モジュールの正常系ユニットテスト可）
│     ├─ unit/ integration/ gpu/ perf/
│     └─ fixtures/images/        テスト画像（自作・ライセンス明確なもののみ）
├─ frontend/                     （A）
│  ├─ package.json, vite.config.ts, tsconfig.json
│  ├─ src/
│  │  ├─ main.tsx, App.tsx, routes.tsx
│  │  ├─ api/                    client.ts（fetch ラッパ）、types.ts、errors.ts
│  │  ├─ features/upload/  job/  viewer/  gallery/
│  │  ├─ components/             共通 UI（ErrorBanner, ConfirmDialog, Spinner …）
│  │  ├─ hooks/                  useJobPolling, useServerStatus
│  │  └─ perf/                   フレーム時間計測（?perf=1）
│  └─ tests/                     （QA）Vitest
├─ e2e/                          （QA）Playwright、perf 計測スクリプト
├─ docs/
│  ├─ licenses.md                依存ライセンス台帳（§7）
│  ├─ proposals/                 改善提案
│  ├─ spike/                     技術スパイク結果
│  ├─ setup/                     手動セットアップ手順書（環境構築）
│  └─ perf/                      計測結果
└─ .claude/agents/               ペルソナ定義（人間承認でのみ変更）
```

- `backend/app/main.py` と `backend/app/api/deps.py` は **A の担当**（CLAUDE.md 第9章、2026-11-15 承認済み）。
- テスト用ダミー実装（`MockEngine`）はプロダクトコードとして `engine/mock.py` に置き、B が担当する。

---

## 3. API 仕様

### 3.1 共通事項

- ベースパス：`/api/v1`。JSON は UTF-8、キーは `snake_case`、時刻は ISO 8601（UTC、`Z` 付き）。
- ID：UUID v4 の文字列。パスパラメータが UUID 形式でなければ `404 NOT_FOUND`（存在の有無を区別させない）。
- すべてのレスポンスに `X-Request-Id` ヘッダ（サーバー生成、ログと突合）。
- **エラー形式（全エンドポイント共通）**：

```json
{
  "error": {
    "code": "FILE_TOO_LARGE",
    "message": "ファイルサイズが上限（20MB）を超えています。",
    "details": { "max_bytes": 20971520, "actual_bytes": 25000000 },
    "request_id": "6f1c…"
  }
}
```

- `message` はそのまま画面表示できる日本語。フロントは `code` で分岐し、`message` は補助として使う。
- FastAPI 既定の 422 も上記形式に変換する（`code: VALIDATION_ERROR`）。

### 3.2 エンドポイント一覧

| メソッド | パス | 概要 | 成功 |
|---|---|---|---|
| POST | `/jobs` | 画像アップロード → ジョブ作成 | 202 |
| GET | `/jobs/{job_id}` | ジョブの状態・進捗 | 200 |
| GET | `/jobs?status=active` | 未完了ジョブの一覧（画面復帰用） | 200 |
| GET | `/assets` | 生成結果一覧（新しい順） | 200 |
| GET | `/assets/{asset_id}` | アセットのメタ情報 | 200 |
| GET | `/assets/{asset_id}/file` | 配信用 3DGS データ（`.splat`） | 200 |
| GET | `/assets/{asset_id}/thumbnail` | サムネイル（WebP） | 200 |
| GET | `/assets/{asset_id}/download?format=ply\|splat` | ダウンロード（Should） | 200 |
| DELETE | `/assets/{asset_id}` | アセット削除 | 204 |
| GET | `/health` | サーバー・エンジン・キューの状態 | 200 |

> `GET /jobs?status=active` とサムネイル用エンドポイントは CLAUDE.md §4 の「目安」に無い追加。前者はスマホでタブを閉じた後の進捗復帰、後者は一覧表示に必要なため追加した。

### 3.3 `POST /api/v1/jobs`

- リクエスト：`multipart/form-data`
  - `image`（必須、ファイル 1 個）
  - `options`（任意、JSON 文字列）：`{"num_gaussians": 262144, "seed": 0}`。`num_gaussians` は 32768〜262144 の 32 の倍数【暫定：スパイク後に上限確定】。
- ヘッダ：`Idempotency-Key`（任意、フロントは送信ごとに UUID を生成して付ける）。
  - 同じキーで24時間以内に再送 → **新規ジョブを作らず既存ジョブを 202 で返す**（連打・再送対策）。
- 処理順（失敗した時点で返す）：
  1. `Content-Length` が 20MB＋マルチパート余白（64KB）超 → `413 FILE_TOO_LARGE`（ボディを読む前に判定）。ストリーム受信中も累計バイト数で打ち切る。
  2. 0バイト → `400 EMPTY_FILE`
  3. マジックバイト判定（§9.1）→ 不一致 `415 UNSUPPORTED_FORMAT`
  4. デコード・解像度検査 → 壊れている `400 INVALID_IMAGE`、上限超 `400 IMAGE_DIMENSIONS_EXCEEDED`
  5. キュー上限（`queued`＋実行中 ≥ 5【暫定】）→ `429 QUEUE_FULL`（`Retry-After` 付き）
  6. ディスク空き容量 < 2GB → `507 INSUFFICIENT_STORAGE`
  7. EXIF 除去・正規化した画像を保存 → DB にジョブ作成（`queued`）→ ディスパッチャに通知
- レスポンス `202 Accepted`、`Location: /api/v1/jobs/{job_id}`：

```json
{
  "job_id": "0b6e…",
  "status": "queued",
  "queue_position": 1,
  "created_at": "2026-11-15T06:00:00Z",
  "poll_interval_ms": 2000
}
```

### 3.4 `GET /api/v1/jobs/{job_id}`

```json
{
  "job_id": "0b6e…",
  "status": "processing",
  "stage": "sampling",
  "progress": 0.45,
  "queue_position": null,
  "message": "3Dデータを生成しています（9/20）",
  "asset_id": null,
  "error": null,
  "created_at": "…", "started_at": "…", "finished_at": null,
  "elapsed_ms": 31200
}
```

- `status`：`queued` / `preparing` / `processing` / `succeeded` / `failed`（§4）。
- `stage`（`processing` 中の細分）：`preprocess`（背景除去）→ `encode`（特徴抽出）→ `sampling`（拡散サンプリング）→ `decode`（Gaussian 復元）→ `export`（ファイル書き出し）。
- `progress`：0.0〜1.0。段階ごとの重みで合成する（preprocess 0.10 / encode 0.05 / sampling 0.70 / decode 0.10 / export 0.05【暫定：スパイクの実測比率で調整】）。単調増加を保証する。
- `succeeded` 時は `asset_id` が入る。`failed` 時は `error` に §3.9 形式の `{code, message}` が入る。
- 完了・失敗したジョブ記録は 7日保持【暫定】。

### 3.5 `GET /api/v1/assets`

- クエリ：`limit`（1〜100、既定 50）、`cursor`（前ページ最後の `created_at|id`、不透明文字列）。
- レスポンス：

```json
{
  "items": [
    {
      "asset_id": "…", "created_at": "…",
      "thumbnail_url": "/api/v1/assets/…/thumbnail",
      "file_url": "/api/v1/assets/…/file",
      "num_gaussians": 262144, "file_size_bytes": 8388608,
      "engine": "triposplat"
    }
  ],
  "next_cursor": null
}
```

### 3.6 `GET /api/v1/assets/{asset_id}`

一覧の要素に以下を加えたもの：`source_image_width`、`source_image_height`、`engine_version`、`params`（`num_gaussians`、`seed`、`steps`、`guidance_scale`）、`processing_ms`（段階別内訳 `stage_timings_ms`）、`bbox`（`min`／`max` の xyz。ビューアの初期カメラ配置に使う）、`downloads`（利用可能形式）。

### 3.7 ファイル系

| パス | Content-Type | キャッシュ | 備考 |
|---|---|---|---|
| `/assets/{id}/file` | `application/octet-stream` | `Cache-Control: private, max-age=31536000, immutable`、`ETag` | 中身は不変（再生成しない）なので長期キャッシュ。`Range` 対応（スマホの中断再開） |
| `/assets/{id}/thumbnail` | `image/webp` | 同上 | 256×256 以内 |
| `/assets/{id}/download` | `application/octet-stream` | `no-store` | `Content-Disposition: attachment; filename="gaussian-<日付>-<id先頭8桁>.ply"`。ファイル名は利用者入力を使わない |

- nginx で gzip を `.splat` に掛けない（効果が小さく CPU を使うため）。

### 3.8 `DELETE /api/v1/assets/{asset_id}`

- 204。DB 行を論理削除（`deleted_at`）→ ファイルを削除。ファイル削除に失敗しても 204 を返し、起動時のクリーンアップで再試行する（§6.3）。
- 削除済み・存在しない → `404 NOT_FOUND`。二重削除も 404。
- 削除済みアセットの `/file` 等 → 404。

### 3.9 `GET /api/v1/health`

```json
{
  "status": "ok",
  "version": "0.1.0",
  "engine": {
    "name": "triposplat",
    "state": "ready",
    "loaded_at": "…",
    "last_error": null
  },
  "queue": { "queued": 0, "running": 0, "max": 5 },
  "gpu": { "available": true, "name": "NVIDIA GeForce RTX 4060 Ti", "vram_total_mb": 8188, "vram_used_mb": 6200 },
  "storage": { "free_bytes": 1200000000000 }
}
```

- `engine.state`：`not_loaded` / `loading` / `ready` / `unloading` / `error`。
- `status`：エンジンが `error`、またはストレージ不足で `degraded`。API 自体が応答できない＝サーバー停止はフロント側で判定（§7.4）。
- GPU 情報は API プロセスから NVML（`nvidia-ml-py`）で取得し、取得できない（CI 等）場合は `available: false`。この呼び出しは 5秒キャッシュし、P99 300ms を守る。

### 3.10 エラーコード一覧

| code | HTTP | 発生場所 | 画面メッセージ（例） | 利用者の次の行動 |
|---|---|---|---|---|
| `VALIDATION_ERROR` | 400 | 共通 | 入力内容に誤りがあります | 入力を見直す |
| `EMPTY_FILE` | 400 | POST /jobs | ファイルが空です | 別の画像を選ぶ |
| `INVALID_IMAGE` | 400 | POST /jobs | 画像を読み込めませんでした（壊れている可能性） | 別の画像を選ぶ |
| `IMAGE_DIMENSIONS_EXCEEDED` | 400 | POST /jobs | 画像の解像度が大きすぎます（上限 8192px） | 縮小して再送 |
| `INVALID_OPTIONS` | 400 | POST /jobs | 生成オプションが不正です | — |
| `NOT_FOUND` | 404 | 共通 | 対象が見つかりません（削除された可能性） | 一覧に戻る |
| `FILE_TOO_LARGE` | 413 | POST /jobs | ファイルサイズが上限（20MB）を超えています | 縮小して再送 |
| `UNSUPPORTED_FORMAT` | 415 | POST /jobs | 対応していない形式です（JPEG/PNG/WebP のみ） | 形式を変える。HEIC の場合は専用文言（§7.4） |
| `QUEUE_FULL` | 429 | POST /jobs | 処理待ちが混み合っています | 少し待って再送 |
| `INTERNAL_ERROR` | 500 | 共通 | サーバー内部でエラーが発生しました | 再試行。続く場合はログ確認 |
| `ENGINE_UNAVAILABLE` | 503 | POST /jobs | 変換エンジンを起動できません | 管理者がログ確認 |
| `INSUFFICIENT_STORAGE` | 507 | POST /jobs | サーバーの保存容量が不足しています | 古いアセットを削除 |
| **ジョブ失敗理由**（`job.error.code`、HTTP は 200 で返る） | | | | |
| `GPU_OUT_OF_MEMORY` | — | ワーカー | GPU メモリ（VRAM）が不足しました。PC でビューアや他のアプリを閉じてから再実行してください | 他アプリを閉じて再実行、Gaussian 数を下げる |
| `ENGINE_LOAD_FAILED` | — | ワーカー | 変換モデルの読み込みに失敗しました | 管理者がログ確認 |
| `ENGINE_FAILED` | — | ワーカー | 3D 生成中にエラーが発生しました | 別の画像で試す |
| `ENGINE_CRASHED` | — | ウォッチドッグ | 変換処理が異常終了しました | 再実行 |
| `JOB_TIMEOUT` | — | ウォッチドッグ | 処理が制限時間を超えました | 再実行 |
| `SERVER_RESTARTED` | — | 起動時回収 | サーバーが再起動したため処理が中断されました | 再実行 |
| **フロント側のみ** | | | | |
| `NETWORK_ERROR` | — | フロント | サーバーに接続できません。同じ Wi-Fi に接続しているか確認してください | 再接続を待つ |
| `REQUEST_TIMEOUT` | — | フロント | 応答がありません | 再試行 |
| `SERVER_UNAVAILABLE` | — | フロント | サーバーが停止しています | PC 側で起動を確認 |

- エラーコードは `backend/app/core/errors.py` の `ErrorCode`（StrEnum）と `frontend/src/api/errors.ts` に**同じ値で**定義する。一致は QA の契約テスト（T-301）で検証する。

---

## 4. ジョブの状態遷移

### 4.1 状態

| status | 意味（画面表示） | 開始条件 |
|---|---|---|
| `queued` | 待機中（n番目） | ジョブ作成時 |
| `preparing` | 準備中（モデル読み込み中） | ディスパッチ時にエンジンが `ready` でない |
| `processing` | 処理中（stage・progress 付き） | エンジン `ready` で推論開始 |
| `succeeded` | 完了 | 出力ファイル書き出し・アセット登録が完了 |
| `failed` | 失敗（理由付き） | いずれかの段階での失敗、タイムアウト、再起動 |

### 4.2 遷移図

```
          create
            │
            ▼
        ┌────────┐  dispatch & engine not ready   ┌───────────┐
        │ queued │ ──────────────────────────────▶│ preparing │
        └────────┘                                 └───────────┘
            │ dispatch & engine ready                 │ loaded      │ load失敗/OOM/crash/timeout
            ▼                                         ▼             ▼
        ┌────────────┐ ◀──────────────────────────────┘        ┌────────┐
        │ processing │ ─────────────────────────────────────▶ │ failed │
        └────────────┘  OOM / 例外 / crash / timeout            └────────┘
            │ completed                                           ▲
            ▼                                                     │ 起動時回収
        ┌───────────┐                                             │（preparing/processing のまま
        │ succeeded │                                             │  残っていたもの）
        └───────────┘
```

- 許可される遷移のみ `JobRepository.transition(job_id, from_, to)` で実行する（`UPDATE … WHERE status = :from_` で楽観的に更新、更新件数0なら不正遷移として例外）。
- 終端状態（`succeeded`／`failed`）からの遷移は無い。「再実行」は**新規ジョブ**として作る（同じ入力画像を参照し、`retry_of` に元ジョブ ID を記録）。

### 4.3 サーバー再起動時の扱い（`jobs/recovery.py`）

起動時（lifespan の最初、ディスパッチャ開始前）に以下を1トランザクションで行う：

1. `preparing`／`processing` のジョブ → `failed`（`SERVER_RESTARTED`）。途中の出力ファイルは削除。
2. `queued` のジョブ → **そのまま残し、作成順に再投入**する（入力画像は保存済みのため）。
   - ただし入力画像ファイルが無いものは `failed`（`SERVER_RESTARTED`）。
3. `deleted_at` 付きでファイルが残っているアセット → ファイル削除を再試行。
4. DB に無い孤立ファイル（`/data/assets/*` で対応レコードが無いもの、作成から1時間以上経過）→ 削除。

### 4.4 エンジン（ワーカー）の状態とアイドルアンロード

```
not_loaded ──RunJob──▶ loading ──ok──▶ ready ──idle 10分──▶ unloading ──▶ not_loaded
                         │                │ OOM/crash
                         └──失敗──▶ error ◀┘   （ワーカー再生成で not_loaded に戻る）
```

- 起動時プリロード：`ENGINE_PRELOAD=true`（既定 false【暫定】）ならサーバー起動直後にロードする。デモ前にウォームアップしたい場合に使う。
- アイドルアンロードは「PC 側でビューアを開くと VRAM が競合する」（§5.4）への対策。`ENGINE_IDLE_UNLOAD_SEC`（既定 600）で調整。
- OOM 発生時：ジョブを `GPU_OUT_OF_MEMORY` で失敗させ、**ワーカーを終了→再生成**する（断片化した VRAM を確実に戻すため）。次のジョブは `preparing` から始まる。

---

## 5. エンジンアダプタのインターフェース

### 5.1 型定義（`engine/base.py`）

```python
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal, Protocol

Stage = Literal["preprocess", "encode", "sampling", "decode", "export"]

@dataclass(frozen=True)
class EngineInfo:
    name: str            # "triposplat" | "trellis" | "mock"
    version: str         # モデル重みのリビジョン（HF の commit 等）
    max_gaussians: int
    supports_seed: bool

@dataclass(frozen=True)
class GenerateParams:
    num_gaussians: int = 262_144
    seed: int = 0
    steps: int = 20
    guidance_scale: float = 3.0

@dataclass(frozen=True)
class GenerateRequest:
    job_id: str
    input_image: Path    # 正規化済み PNG（EXIF 除去済み）
    output_dir: Path     # このジョブ専用の一時ディレクトリ
    params: GenerateParams

@dataclass(frozen=True)
class ProgressEvent:
    stage: Stage
    fraction: float      # その stage 内の進捗 0.0〜1.0
    message: str = ""

@dataclass(frozen=True)
class GenerateResult:
    ply_path: Path                  # 標準 3DGS PLY（位置・スケール・回転・不透明度・SH）
    preprocessed_image: Path | None # 背景除去済み画像（サムネイル元）
    num_gaussians: int
    stage_timings_ms: dict[Stage, int] = field(default_factory=dict)
    peak_vram_mb: int | None = None

ProgressCallback = Callable[[ProgressEvent], None]

class EngineAdapter(Protocol):
    def info(self) -> EngineInfo: ...
    def load(self) -> None:
        """重みを GPU に載せる。冪等。失敗時は EngineLoadError。"""
    def is_loaded(self) -> bool: ...
    def generate(self, req: GenerateRequest, on_progress: ProgressCallback) -> GenerateResult:
        """推論して PLY を output_dir に書く。OOM は EngineOutOfMemoryError に変換して送出。"""
    def release_transient(self) -> None:
        """ジョブ後の後始末：中間テンソル破棄、gc、torch.cuda.empty_cache()。"""
    def unload(self) -> None:
        """重みを解放する。冪等。"""
```

- 例外：`EngineLoadError`、`EngineOutOfMemoryError`、`EngineError`（`core/errors.py`）。アダプタは `torch.cuda.OutOfMemoryError` と、メッセージに `CUDA out of memory`／`CUBLAS_STATUS_ALLOC_FAILED` を含む `RuntimeError` を `EngineOutOfMemoryError` に変換する責任を持つ。
- **形式変換（PLY→`.splat`）とサムネイル生成はアダプタの外**（`engine/formats.py`）で行い、ワーカーが `generate()` の後に呼ぶ。アダプタを差し替えても配信形式が変わらないようにするため。
- エンジン選択：環境変数 `ENGINE=triposplat|trellis|mock`。`registry.py` が生成する。torch を import するアダプタは**遅延 import**（`mock` 選択時に torch 不要にし、CI イメージを軽くする）。

### 5.2 MockEngine（`engine/mock.py`）

CI と UI 開発で使う。GPU・torch 不要。

| 設定（環境変数） | 既定 | 動作 |
|---|---|---|
| `MOCK_LOAD_SEC` | 1.0 | `load()` の所要時間（準備中表示の確認用） |
| `MOCK_STAGE_SEC` | 0.5 | 各 stage の所要時間。sampling は `steps` 回に分けて進捗を出す |
| `MOCK_FAIL_MODE` | `none` | `none` / `oom` / `error` / `crash`（`os._exit(1)`）/ `hang`（タイムアウト検証）/ `load_error` |
| `MOCK_FAIL_ON` | — | 入力画像の SHA-256 先頭8桁を列挙。該当画像のときだけ失敗させる（E2E で特定画像だけ失敗させる） |

- 出力：入力画像の平均色を使った、決定的（`seed` 依存）な球状の Gaussian 群を正しい 3DGS PLY 形式で書く（`num_gaussians` 個）。`preprocessed_image` は入力画像をそのままコピー。
- これにより CI で「アップロード→進捗→完了→`.splat` 配信→ビューア表示」まで通しで検証できる。

### 5.3 TripoSplatEngine（`engine/triposplat.py`）

公開情報から想定するパイプライン（スパイク T-001 で確認・修正する）：

```
入力画像 → 背景除去(BiRefNet) → DINOv3 特徴 → flow-matching サンプリング(steps=20, guidance=3)
       → VAE デコード(num_gaussians, 32の倍数) → Gaussian(PLY)
```

- 重み：Hugging Face `VAST-AI/TripoSplat`（拡散モデル fp16、VAE デコーダ fp16）＋ DINOv3 ＋ BiRefNet。`HF_HOME=/models/hf` に置く。**重みのリビジョンを固定**し `EngineInfo.version` に記録する。
- 進捗：サンプラーのステップごとのコールバックで `sampling` の fraction を出す。公式実装にフックが無い場合はラッパで各段階を分けて呼び、段階単位の進捗にする（スパイクで判断）。
- VRAM 節約の選択肢（スパイクで効果を測る）：fp16、段階ごとにモデルを GPU⇔CPU 移動（BiRefNet → DINOv3 → 本体の順に必要なものだけ GPU へ）、`num_gaussians` 上限の引き下げ。
- 背景除去モデル（BiRefNet）のライセンスはスパイクで確認して `docs/licenses.md` に記録する。

### 5.4 TrellisEngine（予備）

- T-001 で TripoSplat が 8GB で動かない場合のみ実装（T-111）。TRELLIS の Gaussian 出力を同じ `GenerateResult`（PLY）に揃える。

---

## 6. データモデルと保存場所

### 6.1 SQLite スキーマ（`storage/migrations/0001_init.sql`）

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE schema_version (version INTEGER NOT NULL);

CREATE TABLE jobs (
  id               TEXT PRIMARY KEY,           -- UUID
  status           TEXT NOT NULL CHECK (status IN ('queued','preparing','processing','succeeded','failed')),
  stage            TEXT,                        -- preprocess|encode|sampling|decode|export
  progress         REAL NOT NULL DEFAULT 0,     -- 0.0〜1.0
  input_image_id   TEXT NOT NULL,               -- uploads/ のファイル ID
  params_json      TEXT NOT NULL,               -- GenerateParams
  engine           TEXT NOT NULL,
  idempotency_key  TEXT UNIQUE,
  retry_of         TEXT REFERENCES jobs(id),
  asset_id         TEXT REFERENCES assets(id),
  error_code       TEXT,
  error_message    TEXT,
  error_detail     TEXT,                        -- スタックトレース等（API では返さない）
  created_at       TEXT NOT NULL,
  started_at       TEXT,
  finished_at      TEXT
);
CREATE INDEX idx_jobs_status_created ON jobs(status, created_at);

CREATE TABLE assets (
  id                TEXT PRIMARY KEY,           -- UUID
  job_id            TEXT NOT NULL,
  engine            TEXT NOT NULL,
  engine_version    TEXT NOT NULL,
  params_json       TEXT NOT NULL,
  num_gaussians     INTEGER NOT NULL,
  splat_size_bytes  INTEGER NOT NULL,
  ply_size_bytes    INTEGER NOT NULL,
  bbox_json         TEXT NOT NULL,              -- {"min":[x,y,z],"max":[x,y,z]}
  source_width      INTEGER NOT NULL,
  source_height     INTEGER NOT NULL,
  stage_timings_json TEXT NOT NULL,
  processing_ms     INTEGER NOT NULL,
  peak_vram_mb      INTEGER,
  created_at        TEXT NOT NULL,
  deleted_at        TEXT
);
CREATE INDEX idx_assets_created ON assets(created_at DESC) WHERE deleted_at IS NULL;
```

- マイグレーションは `schema_version` を見て番号順に SQL を適用する自前の最小実装（Alembic は v1 では過剰）。
- DB 書き込みは API プロセスのみ。接続はリクエストごとに短く開閉（`check_same_thread=False` 不要の設計）。DB 操作は `run_in_threadpool` で行いイベントループを塞がない。

### 6.2 ファイル配置（Docker ボリューム `gs-data` → `/data`）

```
/data/
├─ db/app.sqlite3 (+ -wal, -shm)
├─ uploads/{input_image_id}.png        正規化済み入力（EXIF 除去済み）
├─ work/{job_id}/                       ジョブ中の一時領域（完了・失敗時に削除）
└─ assets/{asset_id}/
   ├─ model.ply                         エンジン出力（ダウンロード用）
   ├─ model.splat                       配信用
   ├─ thumb.webp                        256px
   └─ preprocessed.png                  背景除去結果（Should のプレビュー用）
```

- `/models`（ボリューム `gs-models`）：`HF_HOME` ほか重みキャッシュ。初回ダウンロード後は再取得しない。
- パスは常に `FileStore` 経由で組み立てる。ID は UUID 正規表現で検証してから `Path` に結合し、`resolve()` 後にベースディレクトリ配下であることを `is_relative_to` で確認する（§9.3）。
- 入力画像はアセット完成後も保持する（再実行に使う）。アセット削除時に、他のジョブから参照されていなければ一緒に削除する。
- 容量目安：1件あたり PLY 約16〜65MB（SH 次数による）＋ splat 8.4MB。2.79TB に対して問題は無いが、空き 2GB 未満で受付停止（`507`）。

### 6.3 `.splat` 形式（配信用）

- 1 Gaussian = 32 バイト：位置 float32×3、スケール float32×3（exp 適用済み）、色 RGBA uint8×4（SH の DC 成分＋sigmoid(opacity)）、回転 uint8×4（正規化クォータニオンを 128 中心で量子化）。
- 視点依存色（SH 高次）は失われる。1枚画像生成ではデモ上の影響は小さいと判断した【暫定】。画質差は T-003 で目視確認し、問題なら SPZ（Spark が対応）への切替を検討する。
- 不透明度が極小（< 1/255）の Gaussian は除外し、サイズを削る。

---

## 7. フロントエンド：画面と主要 UX 動線

### 7.1 画面一覧

| ID | パス | 画面 | 主な要素 |
|---|---|---|---|
| S1 | `/` | アップロード（ホーム） | ファイル選択／カメラ起動（`accept="image/jpeg,image/png,image/webp"`、スマホは `capture` を付けない＝撮影とライブラリ両方を選べる）、ドラッグ＆ドロップ（PC）、プレビュー、ファイル情報（形式・サイズ・解像度）、「3D化する」ボタン、撮影のコツ（単一物体・無地背景・全体が写る） |
| S2 | `/jobs/:jobId` | 進捗 | 状態ステップ表示（待機中→準備中→処理中→完了）、進捗バー、stage 名、経過時間、待ち順位、失敗時はエラー内容と「再実行」「別の画像を選ぶ」 |
| S3 | `/assets/:assetId` | ビューア | Spark ビューア全画面、操作ヒント、リセットボタン、（Should）ダウンロード、削除、一覧へ |
| S4 | `/assets` | 一覧（履歴） | サムネイルのグリッド（スマホ2列／PC 4〜6列）、作成日時、Gaussian 数、削除（確認ダイアログ）、無限スクロールではなく「さらに表示」ボタン |
| 共通 | — | ヘッダ／状態バナー | ナビ（新規・一覧）、サーバー状態バナー（接続断・停止・エンジン準備中）、実行中ジョブがあればヘッダに小さく進捗表示 |

### 7.2 主要動線

```
S1 アップロード ──選択──▶ プレビュー＋クライアント側検査
   │  (形式/サイズ NG ならその場でエラー。送信しない)
   │ 「3D化する」(押下でボタン無効化、Idempotency-Key 付き POST)
   ▼
S2 進捗 ──2秒ポーリング──▶ succeeded ──自動遷移──▶ S3 ビューア
   │                                                 │「一覧へ」
   │ failed → エラー表示（再実行／別画像）             ▼
   │                                               S4 一覧 ──タップ──▶ S3
   └ 画面を離れても、ヘッダの進捗表示と GET /jobs?status=active で復帰可能
```

- ジョブ ID は URL に入るので、リロード・タブ再訪問でも進捗画面に戻れる。最後のジョブ ID を `sessionStorage` にも保存する（try/catch で囲む）。
- 完了時に画面が裏にある場合は `document.title` を「✓ 完了 - Gaussian App」に変える（通知 API は使わない）。

### 7.3 ビューア（`features/viewer/`）

- 構成：three.js `WebGLRenderer({ antialias: false })` ＋ Spark `SparkRenderer` ＋ `SplatMesh({ url })`。操作は three.js の `OrbitControls`（回転：1本指ドラッグ／左ドラッグ、ズーム：ピンチ／ホイール、パン：2本指ドラッグ／右ドラッグ）。
- 初期カメラ：`bbox` から中心と半径を求め、対象全体が画面に収まる距離に置く。
- 描画は**オンデマンド**（操作中・慣性中・読み込み中のみ描画）。静止時の GPU 消費を抑え、スマホの発熱と PC での VRAM 競合を減らす。計測モード（`?perf=1`）では連続描画＋自動回転にする。
- `devicePixelRatio` はスマホで最大 2 に制限【暫定：T-003 で決定】。
- 読み込み中はプログレス（`fetch` のバイト数）を表示。WebGL2 非対応端末では「このブラウザは3D表示に対応していません」を表示。
- 画面を離れるとき `SplatMesh.dispose()`、`renderer.dispose()` を呼ぶ（スマホでの GPU メモリリーク防止。QA が一覧⇔ビューアを20往復して確認）。
- Spark と three.js のバージョンは `package.json` で固定する（Spark 2.x は three.js 0.179 以上が必要）。

### 7.4 エラー表示の方針

| 状況 | 検知 | 表示 |
|---|---|---|
| 非対応形式 | クライアント：`File.type` とマジックバイト先頭12バイト／サーバー：415 | 「JPEG / PNG / WebP のみ対応」。HEIC（`ftypheic` 等）を検知した場合は「iPhone の写真は 設定 > カメラ > フォーマット >『互換性優先』で JPEG になります」と案内 |
| サイズ超過 | クライアント：`File.size`／サーバー：413 | 上限と実サイズを表示 |
| OOM | ジョブ `GPU_OUT_OF_MEMORY` | 対処（PC 側のビューア・他アプリを閉じる、Gaussian 数を下げて再実行）を表示 |
| 通信断 | `fetch` の TypeError／タイムアウト（API 10秒、アップロード 120秒） | 画面上部に赤バナー。ポーリングは指数バックオフ（2→4→8→…最大30秒）で継続し、復帰したら自動で消す |
| サーバー停止 | 連続3回の接続失敗、または nginx からの 502/503/504 | 「サーバーが停止しています」バナー＋「再接続」ボタン |
| 準備中 | `/health` の `engine.state=loading` | 黄バナー「変換エンジンを準備中です（初回は数分かかります）」 |

- エラーメッセージの文言は `frontend/src/api/errors.ts` に集約（コード→文言・対処の辞書）。

### 7.5 クライアント側で事前に行う検査

- 形式（MIME とマジックバイト）、サイズ（20MB）、0バイト。解像度は `createImageBitmap` で取得し表示のみ（判定はサーバー）。
- **画像の縮小・再エンコードはしない**（サーバー側の検証を一本化するため）。

---

## 8. 設定値一覧（`core/config.py`）

| 環境変数 | 既定 | 説明 |
|---|---|---|
| `ENGINE` | `mock`（CI）／`triposplat`（本番） | エンジン選択 |
| `DATA_DIR` | `/data` | データ保存先 |
| `MODELS_DIR` | `/models` | 重みキャッシュ |
| `MAX_UPLOAD_BYTES` | 20971520 | 20MB |
| `MAX_IMAGE_PIXELS` | 40000000 | 4,000万画素（Pillow の解凍爆弾対策も同値） |
| `MAX_IMAGE_SIDE` | 8192 | 長辺上限 |
| `ENGINE_INPUT_SIDE` | 1024【暫定】 | エンジンに渡す前に長辺をこのサイズに縮小 |
| `QUEUE_MAX` | 5 | 待機＋実行の上限 |
| `JOB_TIMEOUT_SEC` | 600 | 1ジョブの上限時間 |
| `ENGINE_PRELOAD` | false | 起動時ロード |
| `ENGINE_IDLE_UNLOAD_SEC` | 600 | アイドルアンロード（0で無効） |
| `DEFAULT_NUM_GAUSSIANS` | 262144【暫定】 | |
| `MAX_NUM_GAUSSIANS` | 262144【暫定】 | |
| `CORS_ALLOW_ORIGINS` | 空 | カンマ区切り。開発時のみ `http://<PCのLAN IP>:5173` 等を入れる |
| `MIN_FREE_BYTES` | 2147483648 | 受付停止する空き容量 |
| `LOG_LEVEL` | `INFO` | |

---

## 9. セキュリティ対策の具体化（CLAUDE.md §8.2）

### 9.1 アップロード検証（`core/image_validation.py`）

1. **サイズ**：nginx `client_max_body_size 21m`、FastAPI 側でもストリーム受信しながら累計を数え、20MB 超で即中断（`SpooledTemporaryFile` に貯めすぎない）。
2. **マジックバイト**（拡張子・`Content-Type` は信用しない）：
   - JPEG：`FF D8 FF`
   - PNG：`89 50 4E 47 0D 0A 1A 0A`
   - WebP：`52 49 46 46 ?? ?? ?? ?? 57 45 42 50`（`RIFF....WEBP`）
   - 上記以外は 415。`ftyp heic/heix/mif1` は HEIC として識別し、専用文言のために `details.detected="heic"` を返す。
3. **デコード検証**：Pillow で `Image.open` → `verify()` → 再オープンして `load()`。`Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS` を設定し `DecompressionBombWarning` をエラー扱い。マジックバイトの判定結果と Pillow の `format` が一致しなければ 415。
4. **解像度**：長辺 8192px 超、または画素数 4,000 万超で 400。
5. **正規化と EXIF 除去**：`ImageOps.exif_transpose()` で向きを反映 → RGB(A) に変換 → 長辺 `ENGINE_INPUT_SIDE` に縮小 → **メタデータを一切付けずに PNG で保存**（EXIF・XMP・ICC 以外のチャンクを持ち越さない。ICC は sRGB 変換後に破棄）。元ファイルは保存しない。
6. アニメーション WebP/PNG は先頭フレームのみ使う。

### 9.2 ファイル名・パス

- 利用者のファイル名は**保存にもログにも使わない**（ログにはサイズと判定形式のみ）。
- 保存名は UUID。パス結合は `FileStore._safe_path(base, id, name)` のみで行い、`id` は `^[0-9a-f-]{36}$` を検証、`name` は固定のホワイトリスト（`model.ply` 等）。結合後に `resolve()` して `base` 配下かを確認。
- FastAPI のパスパラメータは `UUID` 型で受ける（`../` は型変換で弾かれる）。

### 9.3 ネットワーク

- 公開ポートは `web` の `8080`（変更可）のみ。`backend:8000` は compose 内部ネットワークに閉じる（`ports` を書かない）。開発時のみ Vite（5173）を LAN に開ける。
- WSL2 のネットワークモード（mirrored／NAT＋portproxy）、Windows ファイアウォールの受信規則は**「プライベート」プロファイルのみ・該当ポートのみ**を許可する。手順は環境構築AIが `docs/setup/` に記載（T-004、T-003 で検証）。
- CORS：本番相当は同一オリジン（nginx 経由）なので `CORS_ALLOW_ORIGINS` は空。開発時のみ明示したオリジンを許可。`*` は禁止。`allow_credentials=False`。
- 認証が無い前提（§5.3）なので、**LAN 外への公開（ルーターのポート開放、ngrok 等）は禁止**と README に明記する。

### 9.4 HTTP ヘッダ（nginx で付与）

`X-Content-Type-Options: nosniff`、`Referrer-Policy: no-referrer`、`X-Frame-Options: DENY`、`Content-Security-Policy: default-src 'self'; img-src 'self' blob: data:; worker-src 'self' blob:; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self'`（Spark が Worker／WASM を使うため `blob:` と `wasm-unsafe-eval` を許可。T-003 で必要最小限を確認）。

### 9.5 その他

- 例外のスタックトレースは API で返さない（`error_detail` に保存しログに出す）。
- ログに画像データ・EXIF を出さない。
- 依存の脆弱性：CI で `pip-audit` と `npm audit --omit=dev`（警告のみ、v1 ではマージを止めない【暫定】）。
- テスト用画像は自作または CC0 のもののみ。個人の写真をリポジトリに入れない（`.gitignore` に `/data`、`*.ply`、`*.splat` を追加）。

---

## 10. 性能計測計画（CLAUDE.md §8.1）

### 10.1 共通ルール

- すべての指標で **n、平均、P50、P95、P99、最大、標準偏差、ジッター** を記録する。平均だけの報告は不可。
- **ジッターの定義**：連続するサンプル間の差の絶対値の平均（`mean(|x[i] - x[i-1]|)`、RFC 3550 の考え方）。あわせて `P99 − P50` を「裾の広がり」として併記する。
- パーセンタイルは補間なしの nearest-rank 法で計算し、n < 100 のときは P99 を「参考値（=最大値に近い）」と注記する。
- 計測条件（コミット ID、エンジンと重みのリビジョン、ドライバ版、`num_gaussians`、ウォーム／コールド、同時に動いていたアプリ）を結果ファイルの先頭に必ず書く。
- 集計スクリプトは1つに揃える：`backend/tests/perf/stats.py`（QA 担当。テストコード扱い）。
- 結果は `docs/perf/YYYYMMDD-<対象>.md` と生データ `docs/perf/raw/*.csv`（小さいもののみ）に保存。

### 10.2 計測項目と方法

| # | 指標 | 基準 | ツール／方法 | サンプル |
|---|---|---|---|---|
| P1 | 変換時間（ロード済み） | P95 ≤ 90s | ジョブの `stage_timings_ms` と `processing_ms` を DB から集計。`backend/tests/perf/bench_conversion.py`（`@pytest.mark.gpu`）が固定画像セット10枚 × 3周を連続投入 | 30 |
| P2 | 初回ロード時間 | ≤ 180s | ワーカー生成〜`Loaded` イベントまで。コールド（コンテナ再起動直後、OS のファイルキャッシュあり／なし両方） | 各5 |
| P3 | VRAM ピーク | ≤ 7.5GB【暫定】（8GB − 余裕） | ワーカー内で `torch.cuda.max_memory_allocated()`（段階別にリセット）＋ 外側から `nvidia-smi --query-gpu=memory.used --format=csv -lms 100` を並走。両方記録（後者はドライバ・他プロセス込み） | P1 と同時 |
| P4 | RAM ピーク（WSL2） | WSL 割当 10GB 内でスワップ多発なし | `psutil` でワーカー・API の RSS を 200ms 間隔記録＋ `free -m`、`vmstat 1`（si/so 列） | P1 と同時 |
| P5 | API 応答（ジョブ以外） | P99 ≤ 300ms | `backend/tests/perf/bench_api.py`：httpx で `/health`、`/jobs/{id}`、`/assets`（50件）、`/assets/{id}` を各 1,000 回。**変換ジョブ実行中と非実行中の2条件**で計測（GIL・I/O 競合の影響を見る）。LAN 経由（スマホ相当）は別途 `e2e/perf/` から 200 回 | 各1,000 |
| P6 | ビューア FPS／フレーム時間 | PC 60fps、スマホ 30fps 以上 | `frontend/src/perf/frameStats.ts`：`?perf=1` で自動回転30秒、`requestAnimationFrame` の間隔を記録し、P50/P95/P99、ジッター、33.3ms 超フレーム率、16.7ms 超フレーム率を画面表示＋JSON ダウンロード。PC は Playwright（`e2e/perf/viewer.spec.ts`）で自動化、スマホは手動で JSON を取得 | 30秒×3回 |
| P7 | 初回表示までの時間 | 参考値（基準なし） | ビューア：`fetch` 開始〜最初の描画完了（`performance.mark`）。スマホ Wi-Fi で計測 | 10 |
| P8 | 配信データサイズ | ≤ 30MB | アセットの `splat_size_bytes` を集計 | 全件 |

- P6 の補足：ブラウザは描画が速すぎると rAF が 60Hz（または 120Hz）に張り付くため、**FPS 平均より「33ms／16.7ms を超えたフレームの割合」と P99 フレーム時間を重視**する。スマホは充電中・画面輝度固定・計測前に1分ウォームアップの条件を揃える。
- 変換中に PC でビューアを開いた場合の VRAM 競合（§5.4）を「異常系計測」として1回実施し、OOM になるかを記録する（P3 の追加ケース）。

### 10.3 計測のタイミング

| 時期 | 計測 |
|---|---|
| 工程4 技術スパイク | P1〜P4（n は少なくてよい：各5〜10）、P6（スマホ1機種・PC）、P8 |
| 工程7 レビュー反映 | P1〜P8 すべて（上記サンプル数） |
| 工程9 受け入れ | P1、P5、P6 を再測し、工程7 からの劣化が無いことを確認 |

---

## 11. スパイク後に確定する値

| 項目 | 現在の暫定値 | 決める根拠 |
|---|---|---|
| エンジン | TripoSplat | T-001（不可なら T-002 TRELLIS） |
| `DEFAULT/MAX_NUM_GAUSSIANS` | 262144 | VRAM ピーク（P3）とスマホ FPS（P6） |
| `ENGINE_INPUT_SIDE` | 1024 | エンジンの想定入力解像度 |
| 配信形式 | `.splat` | 画質（SH 欠落の影響）とサイズ |
| 進捗の段階重み | §3.4 の値 | 段階別実測時間の比率 |
| アイドルアンロード時間 | 600秒 | ロード時間（P2）とのトレードオフ |
| `JOB_TIMEOUT_SEC` | 600 | P1 の最大値 × 3 程度 |
| VRAM 余裕 | 7.5GB | 待機時 1.5GB との合計 |
| WSL2 ネットワークモード | 未定 | T-003 |
| §8.1 の性能基準そのもの | CLAUDE.md の値 | 実測が基準を大きく外れる場合、根拠を本書に記録して人間に再調整を提案 |

---

## 12. テスト方針の具体化

| レイヤ | 対象 | 担当 | 実行場所 |
|---|---|---|---|
| ユニット（正常系） | 各モジュール | A／B | CI |
| ユニット（異常系・境界値） | 画像検証、状態遷移、パス結合、formats | QA | CI |
| 結合（API＋DB＋MockEngine＋実ワーカープロセス） | 全エンドポイント、状態遷移、再起動回収 | QA | CI |
| 契約 | エラーコードの前後一致、OpenAPI と `api/types.ts` の差分 | QA | CI |
| E2E | Playwright（Desktop Chrome、Pixel 7、iPhone 14 のビューポート）＋ MockEngine | QA | CI（WebGL は SwiftShader。描画の可否のみ確認） |
| GPU | 実エンジンでの生成、OOM、ロード／アンロード、P1〜P4 | QA（実行は人間の PC） | ローカルのみ（`-m gpu`） |
| 実機 | スマホ実機でのビューア操作・P6 | 人間＋QA の手順書 | 手動 |

- QA の必須異常系観点（CLAUDE.md §9）と本書の対応：連打→`Idempotency-Key`＋ボタン無効化／0バイト→`EMPTY_FILE`／拡張子偽装→マジックバイト／巨大ファイル→413（ボディ読み込み前と途中の両方）／非対応形式→415・HEIC 文言／通信断・タイムアウト→フロントのバックオフ／サーバー再起動→§4.3／OOM→`MOCK_FAIL_MODE=oom` と GPU テスト／存在しない ID→404／削除済みアセット→404。
- 追加観点：ワーカーのクラッシュ（`crash`）とハング（`hang`）、キュー満杯（429）、ディスク不足（507、`MIN_FREE_BYTES` を巨大にして再現）、解凍爆弾画像、EXIF 除去の確認（GPS 付き JPEG を上げて保存物に EXIF が無いこと）、パストラバーサル文字列を ID に入れたリクエスト、二重削除。

---

## 13. 将来拡張への配慮（v1 では作らない）

- **アプリ化（Capacitor）**：フロントの API ベース URL を `VITE_API_BASE_URL` で切り替え可能にしておく（既定は同一オリジンの `/api/v1`）。アプリ化時は CORS 許可リストに `capacitor://localhost` 等を追加するだけで済むようにする。
- **シーン方式・多視点方式**：`EngineAdapter` の入力を `GenerateRequest.input_image` の単数から複数に拡張する余地を残す（v1 は単数のまま。型を先回りして複雑にしない）。
- **SSE**：`GET /jobs/{id}/events` を追加しても既存のポーリングと共存できるよう、進捗は DB を正とする設計にしてある。

---

## 14. 引き継ぎ（次工程：人間の最終チェック → 環境構築AI）

- **完了**：本書、`tasks.md`、改善提案（`docs/proposals/20261115-design-*.md`）。
- **未完了**：§11 の値の確定（スパイク後 T-010）、UI モック（必要なら工程3で人間が指示）。
- **判断に迷った点と暫定判断**（以下4点とも 2026-11-15 人間が仮承認）：
  1. 「ジョブ終了ごとに VRAM 解放」と「ロード済み P95 90秒」の両立 → 重みは常駐、中間テンソルのみ毎回解放、アイドル時にワーカーごと解放（§4.4）。
  2. 再起動時の `queued` ジョブ → 失敗にせず再投入（§4.3）。
  3. 配信形式 → `.splat`（§6.3）。
  4. `main.py` の担当 → A（§2）。
- **環境構築AIへの注意**：
  - スパイクでは**本書の `EngineAdapter` の形（load／generate／progress／release）で呼べるか**も確認してほしい（進捗フックの有無、段階ごとの GPU 移動の可否）。
  - CI 用イメージに torch を入れない（`ENGINE=mock`）。
  - `gs-data`／`gs-models` は名前付きボリュームとし、コードのフォルダ（日本語パス）に bind mount しない。
