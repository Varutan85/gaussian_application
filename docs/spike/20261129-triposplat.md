# 技術スパイク：TripoSplat（T-001）

- 日付：2026-11-29 着手（計測は人間の PC で実施。結果を受けて本書を更新する）
- 実施者：環境構築AI（コード読解・計測スクリプト・判定）／人間（PC での実行）
- Issue：#11、ブランチ：`docs/11-t001-triposplat-spike`
- 実行環境：Windows 11 Home 25H2／i7-14700F／RAM 16GB／RTX 4060 Ti 8GB（待機時 約1.6GB 使用）／NVIDIA ドライバ 610.88（CUDA 13.3）／WSL 3.0.5.0＋Ubuntu 26.04.1／Docker Desktop 4.100.1（`docs/setup/01-windows-wsl2-docker.md` §12）
- 対象：TripoSplat 公式推論コード [VAST-AI-Research/TripoSplat](https://github.com/VAST-AI-Research/TripoSplat) commit `d8db9e018b413dd9c4a9fe22463781bf98e8e68d`（2026-08-13）、重み Hugging Face `VAST-AI/TripoSplat`（リビジョンは取得時に `_revision.json` へ記録）

> 状態：**計測待ち**。§「実行手順」を人間が PC で実行し、結果を §「計測結果」に記入する。

## 問い

| # | 問い | 確定させる設計の値（`design.md` §11） |
|---|---|---|
| Q1 | RTX 4060 Ti（8GB、待機時 約1.6GB 使用）＋WSL2＋Docker で、公式推論コードが OOM なしに動くか | エンジン（TripoSplat／TRELLIS） |
| Q2 | VRAM ピークは何 MB か（torch の値と、nvidia-smi の値＝他プロセス込み） | VRAM 余裕、`MAX_NUM_GAUSSIANS` |
| Q3 | ロード時・変換時の RAM ピーク。WSL 割当 10GB でスワップが多発しないか | WSL のメモリ割当（`PROJECT.md` §11-2） |
| Q4 | 変換時間（ロード済み）の P50／P95／最大・ジッターと段階別時間 | `JOB_TIMEOUT_SEC`、進捗の段階重み |
| Q5 | 初回ロード時間（ファイルキャッシュあり／なし） | アイドルアンロード時間 |
| Q6 | 出力 PLY／`.splat` のサイズと SH 次数 | 配信形式、`MAX_NUM_GAUSSIANS` |
| Q7 | `design.md` §5.1 の `EngineAdapter` の形で呼べるか（段階分割、進捗フック、`num_gaussians`、seed、OOM 例外の型、`release_transient` で VRAM が戻るか） | §5.1・§5.3 |

## 判定基準

| 判定 | 条件（すべて `num_gaussians=262144`・`steps=20`・`guidance=3` で評価） |
|---|---|
| **採用可** | OOM 0件、nvidia-smi のピーク ≤ 7,500MiB（`design.md` §10.2 P3、待機分込み）、変換時間 P95 ≤ 90s（P1）、ロード時間 ≤ 180s（P2）、変換中のスワップアウトがほぼ 0 |
| **条件付き可** | 上の条件を、`--offload stage`（段階ごとに必要なモデルだけ GPU に載せる）または `num_gaussians ≤ 131072` でなら満たす。あるいは P95 が 90〜180s（基準の見直しを提案） |
| **不可** | `num_gaussians=65536`＋`--offload stage` でも OOM、動作しない、または P95 > 180s |

- **打ち切り条件**：ビルド・実行の失敗修正のための人間とのやり取りが 3 往復を超えても動かない場合は「不可」とし、T-002（TRELLIS 軽量版）に移る。
- **代替案**：T-002 TRELLIS（v1、MIT）軽量版。

## 結論

（計測後に記入：採用可／条件付き可（条件：…）／不可（理由：…））

## 実行前のコード読解で分かったこと（事実）

公式コード（`triposplat.py` 約 600 行、`model.py` 約 1,900 行）を読んで確認した。実機での確認は「計測結果」で行う。

| 項目 | 内容 | 根拠（ファイル：箇所） |
|---|---|---|
| 依存 | torch・torchvision・numpy・safetensors・pillow・tqdm のみ。`transformers`／`diffusers` 不要。attention は `F.scaled_dot_product_attention`（flash-attn 等の追加ビルド不要） | `README.md`、`model.py` |
| 構成モデル（5つ） | BiRefNet（背景除去、fp16）、DINOv3 ViT-H（bf16）、**FLUX.2 VAE エンコーダ（bf16）**、TripoSplat flow model（fp16）、TripoSplat VAE デコーダ（fp16） | `TripoSplatPipeline.__init__` |
| VRAM の載せ方 | 既定では 5 つすべてを起動時に GPU に載せ、常駐させる。段階ごとの GPU⇔CPU 移動は公式には無い（計測スクリプトに `--offload stage` として用意した） | 同上 |
| 段階分割 | `preprocess_image` → `encode_image` → `sample_latent` → `decoder.decode` が個別の関数として公開されている。`run()` はこれを順に呼ぶだけ | `TripoSplatPipeline.run` |
| 進捗フック | `sample_latent(..., callback=fn(step, total))` がサンプラーの 1 ステップごとに呼ばれる | `FlowEulerCfgSampler.sample` |
| `num_gaussians` | 32,768〜262,144。32 の倍数に丸める（範囲外は `assert`）。1 回のサンプリング結果から複数の数でデコードし直せる | `_validate_num_gaussians` |
| seed | `torch.Generator(device).manual_seed(seed)` を VAE エンコーダのサンプリングと初期ノイズに使う | `run` |
| 入力解像度 | 短辺を 1024 にリサイズ → 背景除去（BiRefNet 入力 1024×1024）→ 物体を中心に 1024×1024 へ切り出し、黒背景に合成。RGBA で実アルファがある画像は背景除去を省略 | `preprocess_image`、`BiRefNet.INPUT_SIZE` |
| 出力 | `Gaussian.to_ply_bytes()`／`to_splat_bytes()` を公式が提供。**SH 次数は 0（DC 成分のみ）**。`.splat` は 1 Gaussian 32 バイト（262,144 個で 8.0MiB）。PLY は 1 Gaussian 68 バイト（x,y,z,nx,ny,nz,f_dc×3,opacity,scale×3,rot×4 の float32 ＝ 17×4。262,144 個で約 17MiB） | `_build_gaussians`、`to_splat_bytes` |
| 座標系 | `.splat` 書き出し時に既定の回転（Y-up 変換）を掛けている。PLY も同じ `transform` 引数を持つ | `_DEFAULT_TRANSFORM` |

## 設計の想定との差分（コード読解の時点）

| 設計の想定（節） | 実際 | 設計への影響・推奨 |
|---|---|---|
| パイプラインは BiRefNet → DINOv3 → flow → VAE デコード（§5.3） | エンコード段階で **DINOv3 と FLUX.2 VAE エンコーダの両方**を使う | §5.3 の図に FLUX.2 VAE を追加。ライセンス台帳にも追加（下表） |
| 重みは `HF_HOME=/models/hf`（HF キャッシュ）に置く（§5.3） | 公式コードはファイルパスを直接受け取る。スパイクでは `snapshot_download(local_dir=/models/triposplat)` で公式と同じ `ckpts/` 構成に置いた | 本実装でも `local_dir` 方式が単純。§5.3・§8 の設定値（重みの置き場所）を見直す |
| 進捗は「フックが無ければ段階単位」（§5.3） | サンプラーにステップ単位のコールバックがある | `sampling` の fraction をステップ単位で出せる |
| 配信は `.splat`、SH 欠落の影響を T-003 で確認（§11、決定事項 A-2） | 出力の SH 次数が 0 なので、`.splat` に変換しても**色情報は失われない**（不透明度・色は 8bit、回転は 8bit に量子化される） | 配信形式 `.splat` の懸念はほぼ解消。T-003 では量子化の影響だけ目視確認すればよい |
| PLY→`.splat` 変換は `engine/formats.py` で自作（§5.1） | 公式に `to_splat_bytes()` がある | `formats.py` は公式実装を参考にするか、アダプタが両形式を書き出す形にするかを設計で判断（座標変換の一致に注意） |
| `ENGINE_INPUT_SIZE` 1024（§11） | 公式も 1024 固定 | 1024 で確定してよい |

（VRAM・時間・RAM に関する差分は計測後に追記する。）

## 依存とライセンス

| 名称 | バージョン | ライセンス | 用途 | 注意 |
|---|---|---|---|---|
| TripoSplat（コード） | commit `d8db9e0` | MIT | 推論コード | — |
| TripoSplat（重み：flow model・VAE デコーダ） | HF `VAST-AI/TripoSplat`（リビジョンは計測時に記録） | MIT（モデルカードのメタデータ） | 生成本体 | — |
| DINOv3 ViT-H（`dino_v3_vit_h.safetensors`） | 同上の同梱ファイル | Meta DINOv3 License（独自。商用可・軍事用途等の禁止あり） | 画像特徴 | `PROJECT.md` §5 で採用可と決定済み。TripoSplat の HF リポジトリは全体を MIT と表示しているが、同梱の DINOv3 重みには元のライセンスが適用されると扱う |
| FLUX.2 VAE（`flux2-vae.safetensors`） | 同上の同梱ファイル | Apache-2.0（BFL が VAE のみ Apache-2.0 で公開。FLUX.2 [dev] 本体は非商用だが VAE は別扱い） | 画像の潜在表現（エンコーダのみ使用） | **新規に判明した依存**。商用可のため採用可と判断。人間に報告する |
| BiRefNet（`birefnet.safetensors`） | 同上の同梱ファイル | MIT（[ZhengPeng7/BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet)） | 背景除去 | `docs/proposals/20261115-design-process-review.md` の未確認事項を解消 |
| PyTorch／torchvision | 2.9.1／0.24.1（cu128 wheel） | BSD-3-Clause | 推論 | CUDA ランタイムは wheel 同梱（NVIDIA の再配布条件に従う） |
| numpy／safetensors／pillow／tqdm | 計測時に `pip freeze` で記録 | BSD-3／Apache-2.0／MIT-CMU（HPND）／MPL-2.0＋MIT | 公式の依存 | — |
| huggingface_hub／psutil | 同上 | Apache-2.0／BSD-3-Clause | 重み取得／計測（スパイクのみ） | — |
| python:3.12-slim-bookworm（ベースイメージ） | — | PSF ほか（Debian のパッケージ群） | 実行環境 | — |

正式な台帳は T-008 で `docs/licenses.md` に記載する（`license-ledger` スキル）。

## 計測結果

（計測後に記入。`docs/spike/raw/20261129-triposplat/` の CSV／JSON から集計する。）

### 実行環境（`env_*.json`）

### P2 ロード時間（`load.csv`）

| 条件 | n | P50 | P95 | 最大 | ジッター | RAM ピーク（RSS） | スワップ | 備考 |
|---|---|---|---|---|---|---|---|---|
| キャッシュあり（warm） | | | | | | | | |
| キャッシュなし（cold、`wsl --shutdown` 直後） | | | | | | | | |

### P1 変換時間・P3 VRAM・P4 RAM（`summary_bench_*.json`、ロード済み、ウォームアップ1回を除外）

| num_gaussians | offload | n | OOM | P50 | P95 | 最大 | ジッター | torch ピーク | smi ピーク | RSS ピーク | スワップアウト |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 262144 | none | | | | | | | | | | |
| 131072 | none | | | | | | | | | | |
| 65536 | none | | | | | | | | | | |

### 段階別時間（262144、P50）

| preprocess | encode | sampling | decode | export |
|---|---|---|---|---|
| | | | | |

### P8 出力サイズ

| num_gaussians | PLY | `.splat` | 出力 Gaussian 数 |
|---|---|---|---|
| 262144 | | | |
| 131072 | | | |
| 65536 | | | |

### Q7 インターフェース確認

| 確認項目 | 結果 |
|---|---|
| 進捗コールバックの回数（= steps） | |
| 同じ画像・同じ seed で PLY が一致するか（決定性） | |
| `release_transient` 相当（gc＋`empty_cache`）後の `memory_allocated` が重みの分に戻るか | |
| OOM 時の例外の型 | |

## 試行の記録（失敗を含む）

| 日時 | 試したこと | 結果 | 原因と対処 |
|---|---|---|---|
| 2026-11-29 | 公式コードを読み、段階別に計測するスクリプトを作成（`docker/backend/spike/triposplat/`） | — | — |

## 再現手順（人間が PC で実行する）

すべて **WSL の Ubuntu** で実行する（PowerShell の指示がある手順を除く）。所要時間の目安：ビルド 10〜15 分、重み取得 5〜15 分、計測 30〜60 分。

### 0. 事前確認

```bash
cd /mnt/d/共有/claude_dev/gaussian_application
git fetch origin && git switch docs/11-t001-triposplat-spike && git pull
docker system df          # 使用量の記録（実施前）
df -h /mnt/c              # C: の空き。イメージ約 8GB＋重み約 4GB が入ること
nvidia-smi --query-gpu=memory.used,memory.total --format=csv   # 待機時の VRAM 使用量
```

- 期待：`Switched to branch 'docs/11-t001-triposplat-spike'`、C: の空きが 20GB 以上。
- 計測中は、ブラウザ（GPU を使う）・ゲーム等を**できるだけ閉じる**。閉じられないものは結果と一緒に教えてほしい（計測条件として記録する）。

### 1. イメージのビルド

```bash
docker build -t gs-spike-triposplat docker/backend/spike/triposplat
```

- 期待：最後に `naming to docker.io/library/gs-spike-triposplat` が出る。
- よくある失敗：`ADD https://github.com/...` で失敗 → ネットワークを確認して再実行。

### 2. 実行環境の確認

```bash
docker run --rm --gpus all gs-spike-triposplat env
```

- 期待：`"torch": "2.9.1+cu128"`、`"cuda_available": true`、`"gpu": "NVIDIA GeForce RTX 4060 Ti"`。
- `cuda_available` が false の場合：`--gpus all` を付けたか、T-004 の §12 の `nvidia-smi` が今も通るかを確認。

### 3. 重みの取得（名前付きボリューム `gs-models`）

```bash
docker run --rm -v gs-models:/models --entrypoint python gs-spike-triposplat /opt/spike/download_weights.py
```

- 期待：最後に `"missing": []` と `"revision": "<40桁の commit>"`、`"total_bytes"` が表示される。

### 4. ロード時間（P2）

キャッシュあり（続けて 5 回）：

```bash
for i in 1 2 3 4 5; do
  docker run --rm --gpus all -v gs-models:/models -v gs-spike-results:/results gs-spike-triposplat load --label warm
done
```

キャッシュなし（3 回。毎回 WSL を止めてファイルキャッシュを消す）：

1. PowerShell で `wsl --shutdown`
2. Docker Desktop を起動し直す（T-004 の教訓：`docker.sock` が無いと言われたら Docker Desktop を再起動）
3. Ubuntu を**開き直して**次を実行：

```bash
docker run --rm --gpus all -v gs-models:/models -v gs-spike-results:/results gs-spike-triposplat load --label cold
```

- 期待：各回 `[load] {"load_dinov3_ms": ..., "load_total_ms": ..., ...}` が表示される。

### 5. 変換の計測（P1・P3・P4・P8）

```bash
docker run --rm --gpus all -v gs-models:/models -v gs-spike-results:/results gs-spike-triposplat bench
```

- 内容：公式の例画像 4 枚 × Gaussian 数 3 水準（262144／131072／65536）× 3 周＝36 回（＋ウォームアップ 1 回）。
- 期待：1 回ごとに `[n] rep=... n=262144 ok total=...ms stages={...} smi_peak=...MiB` が表示され、最後に集計 JSON が出る。
- **`oom` が出た、または `smi_peak` が 7500MiB を超えた場合**は、続けて次も実行する：

```bash
docker run --rm --gpus all -v gs-models:/models -v gs-spike-results:/results gs-spike-triposplat bench --offload stage
```

- （任意）自分で撮った物体の写真も試したい場合は、写真をリポジトリの**外**のフォルダ（例：`~/t001-inputs/`）に置き、次で入力用ボリュームに入れてから `bench --include-examples` を `-v gs-spike-inputs:/inputs` 付きで実行する。写真はリポジトリにコミットしない。

```bash
docker run --rm -v gs-spike-inputs:/inputs -v ~/t001-inputs:/src:ro --entrypoint sh gs-spike-triposplat -c 'cp /src/* /inputs/'
docker run --rm --gpus all -v gs-models:/models -v gs-spike-inputs:/inputs -v gs-spike-results:/results gs-spike-triposplat bench --include-examples --label own
```

### 6. 結果の取り出し

CSV／JSON だけをリポジトリの `docs/spike/raw/` にコピーする（生成物の PLY／splat はコピーしない）：

```bash
mkdir -p docs/spike/raw/20261129-triposplat
docker run --rm -v gs-spike-results:/results -v "$PWD/docs/spike/raw/20261129-triposplat":/out \
  --entrypoint sh gs-spike-triposplat -c 'cp /results/*.csv /results/*.json /out/ && ls -la /out'
docker run --rm --entrypoint pip gs-spike-triposplat freeze > docs/spike/raw/20261129-triposplat/pip-freeze.txt
docker system df          # 使用量の記録（実施後）
```

- 生成された PLY／splat は `gs-spike-results` ボリュームの `outputs/` に残る（T-003 のビューア検証で使う）。
- 終わったら会話で「結果をコピーした」と伝えてほしい。こちらで `docs/spike/raw/` を読み、本書を完成させる（コミットもこちらで行うので、PC 側でコミットしなくてよい）。

### 後片付け（T-003 が終わってから）

```bash
docker volume rm gs-spike-results gs-spike-inputs   # gs-models は本実装でも使うので残す
docker image rm gs-spike-triposplat
```

## 未確認事項

- 変換中に PC でビューアを開いたときの VRAM 競合（`design.md` §10.2 P3 の追加ケース）：ビューアが必要なため T-003 で実施する。
- 本実装のワーカー（別プロセス）構成での VRAM・RAM（スパイクは 1 プロセスで計測）。
