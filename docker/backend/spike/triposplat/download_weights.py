"""T-001：TripoSplat の重みを名前付きボリューム（/models）に取得し、リビジョンとサイズを記録する。

使い方（コンテナ内）：
    python /opt/spike/download_weights.py [--revision <commit>]

出力：/models/triposplat/_revision.json（リポジトリの commit とファイルごとのサイズ）
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download

REPO_ID = "VAST-AI/TripoSplat"

# 公式 run_example.py が読むファイル（ckpts/ からの相対パス）
REQUIRED_FILES = [
    "background_removal/birefnet.safetensors",
    "diffusion_models/triposplat_fp16.safetensors",
    "clip_vision/dino_v3_vit_h.safetensors",
    "vae/flux2-vae.safetensors",
    "vae/triposplat_vae_decoder_fp16.safetensors",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default=None, help="固定したい commit（省略時は main の最新）")
    args = parser.parse_args()

    dest = Path(os.environ.get("TRIPOSPLAT_CKPTS", "/models/triposplat"))
    dest.mkdir(parents=True, exist_ok=True)

    info = HfApi().model_info(REPO_ID, revision=args.revision)
    sha = info.sha
    print(f"[download] repo={REPO_ID} revision={sha}")

    snapshot_download(repo_id=REPO_ID, revision=sha, local_dir=str(dest))

    files: dict[str, int] = {}
    missing: list[str] = []
    for rel in REQUIRED_FILES:
        p = dest / rel
        if p.exists():
            files[rel] = p.stat().st_size
        else:
            missing.append(rel)

    record = {
        "repo_id": REPO_ID,
        "revision": sha,
        "files_bytes": files,
        "total_bytes": sum(files.values()),
        "missing": missing,
    }
    (dest / "_revision.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
    if missing:
        raise SystemExit(f"[download] 必要なファイルが見つからない: {missing}")


if __name__ == "__main__":
    main()
