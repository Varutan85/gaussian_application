# 技術スパイク：TripoSplat（T-001）

- 日付：2026-11-29 着手（計測は人間の PC で実施。結果を受けて本書を更新する）
- 実施者：環境構築AI（コード読解・計測スクリプト・判定）／人間（PC での実行）
- Issue：#11、ブランチ：`docs/11-t001-triposplat-spike`
- 実行環境：Windows 11 Home 25H2／i7-14700F／RAM 16GB／RTX 4060 Ti 8GB（待機時 約1.6GB 使用）／NVIDIA ドライバ 610.88（CUDA 13.3）／WSL 3.0.5.0＋Ubuntu 26.04.1／Docker Desktop 4.100.1（`docs/setup/01-windows-wsl2-docker.md` §12）
- 対象：TripoSplat 公式推論コード [VAST-AI-Research/TripoSplat](https://github.com/VAST-AI-Research/TripoSplat) commit `d8db9e018b413dd9c4a9fe22463781bf98e8e68d`（2026-08-13）、重み Hugging Face `VAST-AI/TripoSplat`（リビジョンは取得時に `_revision.json` へ記録）

> 状態：**計測完了（2026-11-29）**。生データは `docs/spike/raw/20261129-triposplat/`。重みのリビジョン：`56a96e603204ec410c4da60c13ea4fa09a2169a9`。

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

**採用可**（公式どおり全モデル常駐、`num_gaussians=262144`、`steps=20`、`guidance=3`）。T-002（TRELLIS）は不要。

| 判定基準 | 基準 | 実測（262144、offload なし） | 判定 |
|---|---|---|---|
| OOM | 0 件 | 0 件（36 回＋ウォームアップ、全条件で 0） | ✅ |
| VRAM（nvidia-smi、待機分込み） | ≤ 7,500MiB | 最大 7,265MiB（全条件の最大 7,277MiB。待機分 約1,700MiB を含む） | ✅（余裕は約 220MiB と小さい） |
| 変換時間 P95（ロード済み） | ≤ 90s | 37.5s | ✅ |
| ロード時間 | ≤ 180s | キャッシュなしで最大 11.9s | ✅ |
| スワップアウト | ほぼ 0 | 12 回で計 78 ページ（約 0.3MB） | ✅ |

注意点（採用の条件ではないが、設計で扱う必要がある）：

1. **VRAM の余裕が小さい**：基準の 7,500MiB までは約 220MiB、物理の 8,188MiB までは約 900MiB しかない。変換中に PC でビューア（ブラウザ）を開くなど、待機時の使用量が増えると OOM になりうる（T-003 で確認）。対策の候補として、`--offload stage` 方式（段階ごとに必要なモデルだけ GPU へ）なら、nvidia-smi のピークが 4,984MiB まで下がる。代わりに時間が +1.5s、RAM（RSS）が +2.1GB になる（下表）。
2. **同じ seed でも出力が一致しない**：公式のデコーダは Octree のサンプリングで、seed を渡していない `torch.rand` を使っている（`model.py` 1212 行、1399 行）。再現性が必要なら、アダプタ側でデコード前に `torch.manual_seed(seed)` を設定する必要がある（本実装で確認）。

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

計測で分かった差分：

| 設計の想定（節） | 実際 | 設計への影響・推奨 |
|---|---|---|
| VRAM ピーク ≤ 7.5GB【暫定】（§10.2 P3、§11） | nvidia-smi で最大 7,277MiB（待機分 約1.7GB 込み）。torch は allocated 4,702MiB／reserved 5,416MiB。ピークは encode 段階 | 基準は満たすが余裕は約 220MiB。待機分が増えると危ない。offload stage を設定で選べるようにしておくと安全（`ENGINE_OFFLOAD=none|stage` 等） |
| 変換時間 P95 ≤ 90s（§10.2 P1） | P95 37.5s。sampling が約 95% | 基準に十分な余裕。`JOB_TIMEOUT_SEC` は最大値 × 3 程度の目安で 120s、余裕を見ても 180s で足りる（現行の 600s は長すぎる） |
| 初回ロード ≤ 180s（§10.2 P2） | 8〜13s（キャッシュの有無で大差なし） | アイドルアンロード（600s）後の再ロードの負担は小さい。アンロードを短くしてもよい |
| 進捗の段階重み（§3.4） | preprocess 0.2%／encode 1.5%／sampling 95%／decode 1.8%／export 1.8%（262144） | sampling の重みを約 95% にする |
| `MAX_NUM_GAUSSIANS` 262144（§11） | 数を下げても時間・VRAM はほぼ同じ | 上限はビューアの FPS（T-003）と配信サイズで決める。エンジン側の制約にはならない |
| seed による再現性（§5.1 `supports_seed`） | 同じ seed でも出力が一致しない | アダプタでデコード前に全体の RNG にも seed を設定する。設定しない場合は `supports_seed=False` とする |
| 空き VRAM の確認 | WSL2 では `torch.cuda.mem_get_info()` が正しくない | 事前チェックや `/health` の表示には NVML（nvidia-smi）の値を使う |
| RAM（WSL 10GB、§11-2） | 最大 RSS：offload なし 5.5GB（ロード時）、stage 6.6GB。スワップはほぼ 0 | 10GB 割当で足りる。API プロセス分を足しても余裕あり。stage を使う場合は余裕が 2.7GB に下がる |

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

計測条件（共通）：2026-11-29、ブランチ `docs/11-t001-triposplat-spike`（計測スクリプトは commit `d2daec6`）、TripoSplat コード `d8db9e0`、重み `56a96e6`、ドライバ 610.88、torch 2.9.1+cu128（cuDNN 9.10.2）、Python 3.12.16、コンテナ内の RAM 9,942MB＋スワップ 8,192MB（`.wslconfig`）、入力は公式の例画像 4 枚（`building_stone_house`／`creature_butterfly`／`plant_water_lily`／`vehicle_pirate_ship`、webp）。計測開始時の nvidia-smi の使用量（他プロセス分）：offload なし 1,733MiB、offload stage 1,043MiB。PC で同時に開いていたアプリは未記録。集計は `bench.py`（`design.md` §10.1 と同じ定義：nearest-rank、ジッター＝連続差の絶対値の平均）。n < 100 のため P99 は参考値（＝最大値）。

### 実行環境（`env_*.json`）

| 項目 | 値 |
|---|---|
| GPU | NVIDIA GeForce RTX 4060 Ti（8,187MiB、compute capability 8.9） |
| torch／CUDA／cuDNN | 2.9.1+cu128／12.8／9.10.2 |
| カーネル | 6.18.58.1-microsoft-standard-WSL2 |
| 主な Python パッケージ | numpy 2.5.4、safetensors 0.8.0、pillow 13.0.0、tqdm 4.70.1、huggingface_hub 2.5.0、psutil 7.2.2（全体は `pip-freeze.txt`） |
| 重み（合計 3,779MB） | DINOv3 1,681MB、flow model 741MB、VAE デコーダ 576MB、BiRefNet 444MB、FLUX.2 VAE 336MB |

### P2 ロード時間（`load.csv`、コンテナ起動後のモデルロードのみ。Python と torch の import は含まない）

| 条件 | n | P50 | P95 | 最大 | ジッター | RAM ピーク（RSS） | スワップアウト | 備考 |
|---|---|---|---|---|---|---|---|---|
| キャッシュあり（warm） | 5 | 9.2s | 12.9s | 12.9s | 1.4s | 5,471MB | 最大 20 ページ | 1・2 回目が遅く（12.2s／12.9s）、3 回目以降は 8.3s 前後 |
| キャッシュなし（cold、`wsl --shutdown` 直後） | 3 | 11.8s | 11.9s | 11.9s | 1.0s | 5,364MB | 最大 13 ページ | warm との差は小さい |

- 内訳は DINOv3 が最大（4.3〜7.2s）。ロード後の VRAM は allocated 3,363MiB／reserved 3,508MiB。ロード中の nvidia-smi のピークは 5,152MiB。
- 基準 180s に対して十分小さい（約 15 倍の余裕）。

### P1 変換時間・P3 VRAM・P4 RAM（`summary_bench_*.json`、ロード済み、ウォームアップ 1 回を除外）

| num_gaussians | offload | n | OOM | P50 | P95 | 最大 | ジッター | torch ピーク（alloc／reserved） | smi ピーク（最大） | RSS ピーク | MemAvailable 最小 | スワップアウト |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 262144 | none | 12 | 0 | 37.2s | 37.5s | 37.5s | 0.20s | 4,702／5,414MiB | 7,265MiB | 4,470MB | 4,876MB | 78 ページ |
| 131072 | none | 12 | 0 | 36.5s | 37.0s | 37.0s | 0.18s | 4,702／5,416MiB | 7,273MiB | 4,297MB | 5,047MB | 0 |
| 65536 | none | 12 | 0 | 36.0s | 36.4s | 36.4s | 0.10s | 4,702／5,416MiB | 7,277MiB | 4,296MB | 5,045MB | 0 |
| 262144 | stage | 12 | 0 | 38.7s | 39.5s | 39.5s | 0.29s | 3,008／3,760MiB | 4,984MiB | 6,614MB | 2,726MB | 4 ページ |
| 131072 | stage | 12 | 0 | 38.0s | 38.2s | 38.2s | 0.14s | 3,008／3,760MiB | 4,980MiB | 6,615MB | 2,782MB | 0 |
| 65536 | stage | 12 | 0 | 37.7s | 38.1s | 38.1s | 0.20s | 3,008／3,760MiB | 4,983MiB | 6,615MB | 2,781MB | 0 |

- 揺らぎは小さい（標準偏差 0.13〜0.34s、P99−P50 は最大 0.84s）。
- **VRAM のピークは encode 段階**（DINOv3＋FLUX.2 VAE で 1024×1024 を処理）：allocated 4,702MiB。sampling は 3,766MiB、decode は 3,603MiB。Gaussian 数による違いはほぼ無い。
- `num_gaussians` を下げても、時間・VRAM はほとんど減らない（減るのは decode と export だけ）。上限はビューアの描画性能（T-003）と配信サイズで決めればよい。
- offload stage は VRAM（smi）を約 2.3GB 減らす代わりに、変換が約 1.5s 遅く、RSS が約 2.1GB 増える（MemAvailable が 2.7GB まで下がる）。

### 段階別時間（P50／P95）

| num_gaussians | offload | preprocess | encode | sampling（20 steps） | decode | export（PLY＋splat をメモリ上で生成） |
|---|---|---|---|---|---|---|
| 262144 | none | 0.06／0.06s | 0.55／0.55s | 35.2／35.6s | 0.68／0.70s | 0.65／0.74s |
| 131072 | none | 0.06／0.06s | 0.55／0.55s | 35.1／35.7s | 0.35／0.38s | 0.31／0.37s |
| 65536 | none | 0.06／0.06s | 0.54／0.55s | 35.0／35.4s | 0.22／0.25s | 0.16／0.18s |

- **sampling が全体の約 95%**（1 ステップ約 1.75s）。進捗表示の段階重みは sampling に寄せる必要がある。
- `steps` を減らせば時間はほぼ比例して減る（公式の推奨は 10〜20）。

### P8 出力サイズ

| num_gaussians | PLY | `.splat` | 出力 Gaussian 数 |
|---|---|---|---|
| 262144 | 17.0MiB（17,826,208 バイト） | 8.0MiB（8,388,608 バイト） | 262,144 |
| 131072 | 8.5MiB | 4.0MiB | 131,072 |
| 65536 | 4.3MiB | 2.0MiB | 65,536 |

- 配信 30MB 以下の基準は、`.splat`・PLY とも全水準で満たす。

### Q7 インターフェース確認

| 確認項目 | 結果 |
|---|---|
| 段階を分けて呼べるか | 呼べる（`preprocess_image`／`encode_image`／`sample_latent`／`decoder.decode`／`to_ply_bytes`・`to_splat_bytes`）。分けて呼んでも時間は公式の `run()` と同じ処理 |
| 進捗コールバックの回数 | 全回 20 回（= steps）。ステップ単位の進捗を出せる |
| 同じ画像・同じ seed で PLY が一致するか | **一致しない**（全画像・全水準）。デコーダが seed を渡していない `torch.rand` を使うため（`model.py` 1212・1399 行）。アダプタでデコード前に `torch.manual_seed(seed)` を設定すれば揃う見込み（未検証） |
| `release_transient` 相当（gc＋`empty_cache`）後の VRAM | offload なし：allocated が 3,372MiB（ロード直後 3,363MiB とほぼ同じ）に戻る。中間テンソルは残らない。offload stage：9MiB |
| OOM 時の例外の型 | 未確認（OOM が起きなかった）。設計どおり `torch.cuda.OutOfMemoryError` と `RuntimeError` の両方を変換しておく |
| `torch.cuda.mem_get_info()` の空き容量 | WSL2 では、他プロセスの使用量に関係なく常に 7,063MiB を返した（nvidia-smi では 1,043〜1,733MiB 使用中）。**空き容量の事前チェックには使えない**。nvidia-smi（NVML）の値を使う |

## 試行の記録（失敗を含む）

| 日時 | 試したこと | 結果 | 原因と対処 |
|---|---|---|---|
| 2026-11-29 | 公式コードを読み、段階別に計測するスクリプトを作成（`docker/backend/spike/triposplat/`） | — | — |
| 2026-11-29 | WSL の Ubuntu から `git fetch` | `Authentication failed` | Ubuntu に GitHub の認証情報が無い。git 操作は Windows の PowerShell で実施して回避。恒久対策（Git Credential Manager の共有）は手順書に追記予定 |
| 2026-11-29 | イメージのビルド、重みの取得（4 分 37 秒、未認証の HF の警告のみ） | 成功 | — |
| 2026-11-29 | `load` warm 5 回／cold 3 回、`bench`（offload なし・stage） | すべて成功。OOM・エラー 0 件 | — |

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
- **入力画像の扱い（リポジトリは公開。`PROJECT.md` §4）**：
  - 入力画像は、自作で個人情報（顔・住所や表札・車のナンバー・書類の文字など）が写っていないもの、または CC0 のものを使う。
  - リポジトリに画像を置く必要がある場合は、EXIF（位置情報・撮影機器など）を除去してから置く（例：`exiftool -all= <file>`。除去後に `exiftool <file>` で GPS 等の項目が残っていないことを確認する）。
  - 個人の写真は `docs/spike/raw/` に入れない（`docs/spike/raw/` に置くのは計測の CSV／JSON だけ）。
  - 計測結果の CSV（`runs_bench_*.csv` の `image` 列）には入力のファイル名がそのまま残る。ファイル名にも個人情報（氏名・地名など）を含めない（例：`own_01.jpg`）。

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
- OOM 発生時の例外の型と、OOM 後に同じプロセスで続行できるか（今回 OOM が起きなかったため）。
- seed を全体の RNG にも設定したときに出力が一致するか（本実装 T-106／T-108 で確認）。
- 自分で撮った写真（実際の利用に近い入力）での画質と時間。今回は公式の例画像 4 枚のみ。Varutan85 が実施するときは、「再現手順」の 5. にある「入力画像の扱い」に従う。
- `steps` を 20 より減らした場合の画質と時間のトレードオフ。
