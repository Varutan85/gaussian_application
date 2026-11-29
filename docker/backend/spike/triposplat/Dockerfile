# T-001 技術スパイク用イメージ：TripoSplat 公式推論コード＋計測スクリプト
# 本番用 backend イメージ（T-006）とは別物。ここで動いた torch／CUDA の組み合わせを T-006 に引き継ぐ。
#
# ビルド（WSL の Ubuntu、リポジトリのルートで）：
#   docker build -t gs-spike-triposplat docker/backend/spike/triposplat
#
# 方針：
# - CUDA ランタイムは torch の wheel（cu128）に同梱されたものを使う。ホスト側はドライバだけでよい
#   （ドライバ 610.88／CUDA 13.3 は cu128 を後方互換で動かせる）。
# - モデル重みはイメージに焼き込まず、名前付きボリューム gs-models（/models）に置く（PROJECT.md §4.2）。
# - コードのフォルダは bind mount しない。入力画像・結果は docker cp で出し入れする。

FROM python:3.12-slim-bookworm

ARG TORCH_VERSION=2.9.1
ARG TORCHVISION_VERSION=0.24.1
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cu128
# TripoSplat の公式リポジトリのコミットを固定する（2026-08-13 時点の main）
ARG TRIPOSPLAT_COMMIT=d8db9e018b413dd9c4a9fe22463781bf98e8e68d

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/models/hf \
    TRIPOSPLAT_CKPTS=/models/triposplat \
    TRIPOSPLAT_COMMIT=${TRIPOSPLAT_COMMIT}

RUN pip install --index-url ${TORCH_INDEX_URL} \
        torch==${TORCH_VERSION} torchvision==${TORCHVISION_VERSION}

# 公式 README の依存（numpy safetensors pillow tqdm）＋ 重み取得（huggingface_hub）＋ 計測（psutil）
RUN pip install numpy safetensors pillow tqdm huggingface_hub psutil

# 公式コードを固定コミットで取得（git を入れずに済むよう tarball を使う）
ADD https://github.com/VAST-AI-Research/TripoSplat/archive/${TRIPOSPLAT_COMMIT}.tar.gz /tmp/triposplat.tar.gz
RUN mkdir -p /opt/triposplat \
 && tar -xzf /tmp/triposplat.tar.gz -C /opt/triposplat --strip-components=1 \
 && rm /tmp/triposplat.tar.gz

COPY download_weights.py bench.py /opt/spike/

WORKDIR /opt/triposplat
ENV PYTHONPATH=/opt/triposplat

# 既定は計測。重みの取得は `python /opt/spike/download_weights.py` を明示して実行する
ENTRYPOINT ["python", "/opt/spike/bench.py"]
