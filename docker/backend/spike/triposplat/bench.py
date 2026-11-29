"""T-001：TripoSplat の動作検証と計測（design.md §10.2 P1〜P4・P8、§5.1 の形で呼べるか）。

公式の TripoSplatPipeline.run() と同じ処理を、段階（preprocess / encode / sampling / decode / export）
ごとに分けて呼び、各段階の時間・VRAM・RAM を記録する。

モード：
    env    実行環境（torch・CUDA・GPU）を表示して終わる
    load   重みのロード時間だけを計測して終わる（P2）
    bench  ロード → ウォームアップ1回 → 計測（P1・P3・P4・P8）

主な引数：
    --counts 262144,131072,65536   Gaussian 数の水準
    --repeats 3                    各条件の繰り返し回数
    --offload none|stage           stage：全モデルを CPU に置き、段階ごとに必要なものだけ GPU へ移す
    --inputs /inputs               入力画像のフォルダ（無ければ公式の例 4 枚を使う）

結果は /results（--out）に CSV と JSON で出す。docker cp で取り出す。
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import psutil
import torch

# 公式コード（/opt/triposplat、PYTHONPATH で解決）
import triposplat as ts  # noqa: E402

CKPTS = Path(os.environ.get("TRIPOSPLAT_CKPTS", "/models/triposplat"))
EXAMPLES = Path("/opt/triposplat/static/example_inputs")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

# 公式 TripoSplatPipeline.__init__ と同じ dtype・同じ順序
COMPONENTS: list[tuple[str, Callable[..., Any], str, torch.dtype]] = [
    ("dinov3", ts.load_dinov3, "clip_vision/dino_v3_vit_h.safetensors", torch.bfloat16),
    ("vae_encoder", ts.load_vae_encoder, "vae/flux2-vae.safetensors", torch.bfloat16),
    ("rmbg", ts.load_rmbg, "background_removal/birefnet.safetensors", torch.float16),
    ("flow_model", ts.load_flow_model, "diffusion_models/triposplat_fp16.safetensors", torch.float16),
    ("decoder", ts.load_decoder, "vae/triposplat_vae_decoder_fp16.safetensors", torch.float16),
]

# 段階ごとに GPU に必要なモデル（offload=stage のとき）
STAGE_MODELS = {
    "preprocess": ["rmbg"],
    "encode": ["dinov3", "vae_encoder"],
    "sampling": ["flow_model"],
    "decode": ["decoder"],
}

MB = 1024 * 1024


# ---------------------------------------------------------------------------
# 外部計測（nvidia-smi と RAM）を別スレッドで記録する
# ---------------------------------------------------------------------------


class Sampler:
    """nvidia-smi（100ms）と RAM（200ms）を時系列で記録し、区間のピークを返す。"""

    def __init__(self) -> None:
        self.gpu: list[tuple[float, int]] = []  # (時刻, 使用 MiB。ドライバ・他プロセス込み)
        self.ram: list[tuple[float, int, int, int]] = []  # (時刻, 自プロセス RSS MiB, MemAvailable MiB, SwapUsed MiB)
        self._stop = threading.Event()
        self._proc: subprocess.Popen[str] | None = None
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        try:
            self._proc = subprocess.Popen(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits", "-lms", "100"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            self._threads.append(threading.Thread(target=self._read_gpu, daemon=True))
        except FileNotFoundError:
            print("[sampler] nvidia-smi が見つからない。外側からの VRAM 計測は行わない", file=sys.stderr)
        self._threads.append(threading.Thread(target=self._read_ram, daemon=True))
        for t in self._threads:
            t.start()

    def _read_gpu(self) -> None:
        assert self._proc is not None and self._proc.stdout is not None
        for line in self._proc.stdout:
            if self._stop.is_set():
                break
            line = line.strip()
            if line.isdigit():
                self.gpu.append((time.perf_counter(), int(line)))

    def _read_ram(self) -> None:
        me = psutil.Process()
        while not self._stop.is_set():
            vm = psutil.virtual_memory()
            sw = psutil.swap_memory()
            self.ram.append((time.perf_counter(), me.memory_info().rss // MB, vm.available // MB, sw.used // MB))
            time.sleep(0.2)

    def stop(self) -> None:
        self._stop.set()
        if self._proc is not None:
            self._proc.terminate()

    def gpu_peak(self, t0: float, t1: float) -> int | None:
        vals = [v for t, v in self.gpu if t0 <= t <= t1]
        return max(vals) if vals else None

    def ram_peak(self, t0: float, t1: float) -> dict[str, int | None]:
        rows = [r for r in self.ram if t0 <= r[0] <= t1]
        if not rows:
            return {"rss_peak_mb": None, "mem_available_min_mb": None, "swap_used_max_mb": None}
        return {
            "rss_peak_mb": max(r[1] for r in rows),
            "mem_available_min_mb": min(r[2] for r in rows),
            "swap_used_max_mb": max(r[3] for r in rows),
        }


def swap_io() -> tuple[int, int]:
    """/proc/vmstat の pswpin / pswpout（ページ数の累積）。"""
    vals = {"pswpin": 0, "pswpout": 0}
    try:
        for line in Path("/proc/vmstat").read_text().splitlines():
            k, v = line.split()
            if k in vals:
                vals[k] = int(v)
    except OSError:
        pass
    return vals["pswpin"], vals["pswpout"]


# ---------------------------------------------------------------------------
# 統計（design.md §10.1：nearest-rank、ジッター＝連続差の絶対値の平均）
# ---------------------------------------------------------------------------


def nearest_rank(sorted_vals: list[float], p: float) -> float:
    k = max(1, math.ceil(p / 100 * len(sorted_vals)))
    return sorted_vals[k - 1]


def stats(vals: list[float]) -> dict[str, float | int | None]:
    n = len(vals)
    if n == 0:
        return {"n": 0}
    s = sorted(vals)
    mean = sum(vals) / n
    std = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1)) if n > 1 else 0.0
    jitter = sum(abs(vals[i] - vals[i - 1]) for i in range(1, n)) / (n - 1) if n > 1 else 0.0
    p50, p95, p99 = nearest_rank(s, 50), nearest_rank(s, 95), nearest_rank(s, 99)
    return {
        "n": n,
        "mean": round(mean, 1),
        "p50": round(p50, 1),
        "p95": round(p95, 1),
        "p99": round(p99, 1),
        "p99_note": "n<100 のため参考値" if n < 100 else "",
        "max": round(s[-1], 1),
        "std": round(std, 1),
        "jitter": round(jitter, 1),
        "p99_minus_p50": round(p99 - p50, 1),
    }


# ---------------------------------------------------------------------------
# ロード・段階実行
# ---------------------------------------------------------------------------


def sync() -> None:
    if torch.cuda.is_available():
        torch.cuda.synchronize()


def load_models(offload: str, sampler: Sampler) -> tuple[dict[str, torch.nn.Module], dict[str, Any]]:
    device = torch.device("cuda") if offload == "none" else None
    models: dict[str, torch.nn.Module] = {}
    timings: dict[str, Any] = {}
    sw0 = swap_io()
    t_all = time.perf_counter()
    for name, loader, rel, dtype in COMPONENTS:
        t0 = time.perf_counter()
        models[name] = loader(str(CKPTS / rel), device=device, dtype=dtype)
        sync()
        timings[f"load_{name}_ms"] = round((time.perf_counter() - t0) * 1000)
    t_end = time.perf_counter()
    sw1 = swap_io()
    timings["load_total_ms"] = round((t_end - t_all) * 1000)
    timings["vram_allocated_after_load_mb"] = torch.cuda.memory_allocated() // MB
    timings["vram_reserved_after_load_mb"] = torch.cuda.memory_reserved() // MB
    timings["smi_peak_during_load_mb"] = sampler.gpu_peak(t_all, t_end)
    timings.update({f"load_{k}": v for k, v in sampler.ram_peak(t_all, t_end).items()})
    timings["load_swap_in_pages"] = sw1[0] - sw0[0]
    timings["load_swap_out_pages"] = sw1[1] - sw0[1]
    timings["params_mb"] = {
        n: sum(p.numel() * p.element_size() for p in m.parameters()) // MB for n, m in models.items()
    }
    return models, timings


def to_gpu(models: dict[str, torch.nn.Module], names: list[str], offload: str) -> None:
    if offload != "stage":
        return
    for n in names:
        models[n].to("cuda")


def to_cpu(models: dict[str, torch.nn.Module], names: list[str], offload: str) -> None:
    if offload != "stage":
        return
    for n in names:
        models[n].to("cpu")
    torch.cuda.empty_cache()


def is_oom(e: BaseException) -> bool:
    if isinstance(e, torch.cuda.OutOfMemoryError):
        return True
    msg = str(e)
    return isinstance(e, RuntimeError) and ("out of memory" in msg or "CUBLAS_STATUS_ALLOC_FAILED" in msg)


@dataclass
class RunResult:
    phase: str  # warmup | measure
    seq: int
    image: str
    num_gaussians: int
    repeat: int
    offload: str
    status: str = "ok"  # ok | oom | error
    error_type: str = ""
    error_message: str = ""
    total_ms: int = 0
    stage_ms: dict[str, int] = field(default_factory=dict)
    torch_peak_alloc_mb: dict[str, int] = field(default_factory=dict)
    torch_peak_reserved_mb: dict[str, int] = field(default_factory=dict)
    smi_peak_mb: int | None = None
    rss_peak_mb: int | None = None
    mem_available_min_mb: int | None = None
    swap_used_max_mb: int | None = None
    swap_in_pages: int = 0
    swap_out_pages: int = 0
    progress_calls: int = 0
    out_gaussians: int = 0
    ply_bytes: int = 0
    splat_bytes: int = 0
    ply_sha256: str = ""
    vram_allocated_after_release_mb: int = 0


def run_once(
    models: dict[str, torch.nn.Module],
    image_path: Path,
    num_gaussians: int,
    args: argparse.Namespace,
    sampler: Sampler,
    result: RunResult,
    save_dir: Path | None,
) -> None:
    """公式 TripoSplatPipeline.run() と同じ処理を段階ごとに分けて実行する。"""
    calls = 0

    def on_step(step: int, total: int) -> None:  # 公式の callback(step, total)
        nonlocal calls
        calls += 1

    sw0 = swap_io()
    t_run0 = time.perf_counter()
    stage = ""
    try:
        gen = torch.Generator(device="cuda").manual_seed(args.seed)
        n = int(round(num_gaussians / 32) * 32)

        def stage_run(name: str, fn: Callable[[], Any]) -> Any:
            nonlocal stage
            stage = name
            to_gpu(models, STAGE_MODELS.get(name, []), args.offload)
            torch.cuda.reset_peak_memory_stats()
            sync()
            t0 = time.perf_counter()
            out = fn()
            sync()
            result.stage_ms[name] = round((time.perf_counter() - t0) * 1000)
            result.torch_peak_alloc_mb[name] = torch.cuda.max_memory_allocated() // MB
            result.torch_peak_reserved_mb[name] = torch.cuda.max_memory_reserved() // MB
            to_cpu(models, STAGE_MODELS.get(name, []), args.offload)
            return out

        prepared = stage_run("preprocess", lambda: ts.preprocess_image(str(image_path), models["rmbg"]))
        cond = stage_run("encode", lambda: ts.encode_image(prepared, models["dinov3"], models["vae_encoder"], generator=gen))
        out = stage_run(
            "sampling",
            lambda: ts.sample_latent(
                models["flow_model"], cond, steps=args.steps, guidance_scale=args.guidance,
                shift=3.0, generator=gen, callback=on_step,
            ),
        )
        gaussian = stage_run("decode", lambda: models["decoder"].decode(out["latent"], num_gaussians=n))

        def export() -> tuple[bytes, bytes]:
            return gaussian.to_ply_bytes(), gaussian.to_splat_bytes()

        ply, splat = stage_run("export", export)
        result.out_gaussians = int(gaussian.get_xyz.shape[0])
        result.ply_bytes = len(ply)
        result.splat_bytes = len(splat)
        result.ply_sha256 = hashlib.sha256(ply).hexdigest()[:16]
        if save_dir is not None:
            save_dir.mkdir(parents=True, exist_ok=True)
            stem = f"{image_path.stem}_{n}"
            (save_dir / f"{stem}.ply").write_bytes(ply)
            (save_dir / f"{stem}.splat").write_bytes(splat)
            prepared.save(save_dir / f"{image_path.stem}_prepared.png")
        del prepared, cond, out, gaussian, ply, splat
    except BaseException as e:  # noqa: BLE001  計測のため全例外を記録して次へ進む
        if isinstance(e, KeyboardInterrupt):
            raise
        result.status = "oom" if is_oom(e) else "error"
        result.error_type = f"{type(e).__module__}.{type(e).__name__}"
        result.error_message = f"[{stage}] {str(e)[:300]}"
        traceback.print_exc()
        if args.offload == "stage":
            for m in models.values():
                m.to("cpu")
    t_run1 = time.perf_counter()
    sw1 = swap_io()

    result.total_ms = round((t_run1 - t_run0) * 1000)
    result.progress_calls = calls
    result.smi_peak_mb = sampler.gpu_peak(t_run0, t_run1)
    rp = sampler.ram_peak(t_run0, t_run1)
    result.rss_peak_mb = rp["rss_peak_mb"]
    result.mem_available_min_mb = rp["mem_available_min_mb"]
    result.swap_used_max_mb = rp["swap_used_max_mb"]
    result.swap_in_pages = sw1[0] - sw0[0]
    result.swap_out_pages = sw1[1] - sw0[1]

    # design.md §5.1 release_transient() 相当：中間テンソル破棄 → gc → empty_cache
    gc.collect()
    torch.cuda.empty_cache()
    result.vram_allocated_after_release_mb = torch.cuda.memory_allocated() // MB


# ---------------------------------------------------------------------------
# 出力
# ---------------------------------------------------------------------------

STAGES = ["preprocess", "encode", "sampling", "decode", "export"]


def flatten(r: RunResult) -> dict[str, Any]:
    d = asdict(r)
    for key in ("stage_ms", "torch_peak_alloc_mb", "torch_peak_reserved_mb"):
        sub = d.pop(key)
        for s in STAGES:
            d[f"{key}.{s}"] = sub.get(s, "")
    return d


def env_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "cuda_available": torch.cuda.is_available(),
        "triposplat_commit": os.environ.get("TRIPOSPLAT_COMMIT", ""),
        "cpu_count": os.cpu_count(),
        "mem_total_mb": psutil.virtual_memory().total // MB,
        "swap_total_mb": psutil.swap_memory().total // MB,
    }
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        info["gpu"] = p.name
        info["gpu_total_mb"] = p.total_memory // MB
        info["gpu_capability"] = f"{p.major}.{p.minor}"
        free, total = torch.cuda.mem_get_info()
        info["gpu_free_at_start_mb"] = free // MB
    try:
        info["nvidia_smi"] = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version,memory.used,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        info["nvidia_smi"] = ""
    rev = CKPTS / "_revision.json"
    if rev.exists():
        info["weights"] = json.loads(rev.read_text(encoding="utf-8"))
    return info


def list_images(inputs: Path, include_examples: bool) -> list[Path]:
    imgs: list[Path] = []
    if inputs.is_dir():
        imgs += sorted(p for p in inputs.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if include_examples or not imgs:
        imgs += sorted(p for p in EXAMPLES.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    return imgs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["env", "load", "bench"])
    ap.add_argument("--counts", default="262144,131072,65536")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--guidance", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--offload", choices=["none", "stage"], default="none")
    ap.add_argument("--inputs", type=Path, default=Path("/inputs"))
    ap.add_argument("--include-examples", action="store_true", help="/inputs に画像があっても公式の例を加える")
    ap.add_argument("--out", type=Path, default=Path("/results"))
    ap.add_argument("--label", default="", help="結果ファイル名に付ける識別子（例：cold、warm）")
    ap.add_argument("--no-save-outputs", action="store_true", help="1周目の PLY／splat を保存しない")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    tag = f"{args.mode}_{args.offload}" + (f"_{args.label}" if args.label else "")
    env = env_info()
    env["args"] = {k: str(v) for k, v in vars(args).items()}
    print(json.dumps(env, indent=2, ensure_ascii=False))
    (args.out / f"env_{tag}.json").write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.mode == "env":
        return
    if not torch.cuda.is_available():
        raise SystemExit("CUDA が使えない（--gpus all を付けたか確認）")

    torch.backends.cuda.matmul.allow_tf32 = True
    sampler = Sampler()
    sampler.start()
    time.sleep(0.5)  # nvidia-smi の起動待ち
    try:
        models, load_t = load_models(args.offload, sampler)
        load_t["label"] = args.label
        print("[load]", json.dumps(load_t, ensure_ascii=False))
        load_csv = args.out / "load.csv"
        new = not load_csv.exists()
        with load_csv.open("a", newline="", encoding="utf-8") as f:
            row = {k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in load_t.items()}
            row["offload"] = args.offload
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if new:
                w.writeheader()
            w.writerow(row)
        if args.mode == "load":
            return

        counts = [int(c) for c in args.counts.split(",") if c]
        images = list_images(args.inputs, args.include_examples)
        print(f"[bench] images={len(images)} counts={counts} repeats={args.repeats} offload={args.offload}")

        results: list[RunResult] = []
        seq = 0
        # ウォームアップ（集計から除外）
        w = RunResult("warmup", seq, images[0].name, counts[0], 0, args.offload)
        run_once(models, images[0], counts[0], args, sampler, w, None)
        results.append(w)
        print(f"[warmup] {w.status} {w.total_ms}ms")
        for rep in range(1, args.repeats + 1):
            for img in images:
                for c in counts:
                    seq += 1
                    r = RunResult("measure", seq, img.name, c, rep, args.offload)
                    save = None if (args.no_save_outputs or rep != 1) else args.out / "outputs"
                    run_once(models, img, c, args, sampler, r, save)
                    results.append(r)
                    print(
                        f"[{seq}] rep={rep} {img.name} n={c} {r.status} total={r.total_ms}ms "
                        f"stages={r.stage_ms} smi_peak={r.smi_peak_mb}MiB "
                        f"torch_peak={max(r.torch_peak_alloc_mb.values(), default=0)}MiB rss={r.rss_peak_mb}MiB"
                    )
    finally:
        sampler.stop()

    rows = [flatten(r) for r in results]
    with (args.out / f"runs_{tag}.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    with (args.out / f"gpu_timeline_{tag}.csv").open("w", newline="", encoding="utf-8") as f:
        wr2 = csv.writer(f)
        wr2.writerow(["t_sec", "smi_used_mib"])
        t0 = sampler.gpu[0][0] if sampler.gpu else 0.0
        wr2.writerows([(round(t - t0, 2), v) for t, v in sampler.gpu])

    # 集計：Gaussian 数ごと（測定順を保ったまま）
    summary: dict[str, Any] = {"load": load_t, "by_num_gaussians": {}}
    meas = [r for r in results if r.phase == "measure"]
    for c in counts:
        rs = [r for r in meas if r.num_gaussians == c]
        ok = [r for r in rs if r.status == "ok"]
        # 同じ画像・同じ seed で PLY が一致するか（決定性）
        hashes: dict[str, set[str]] = {}
        for r in ok:
            hashes.setdefault(r.image, set()).add(r.ply_sha256)
        summary["by_num_gaussians"][str(c)] = {
            "runs": len(rs),
            "ok": len(ok),
            "oom": sum(r.status == "oom" for r in rs),
            "error": sum(r.status == "error" for r in rs),
            "total_ms": stats([r.total_ms for r in ok]),
            "stage_ms": {s: stats([r.stage_ms.get(s, 0) for r in ok]) for s in STAGES},
            "torch_peak_alloc_mb_max": max((max(r.torch_peak_alloc_mb.values()) for r in ok), default=None),
            "torch_peak_reserved_mb_max": max((max(r.torch_peak_reserved_mb.values()) for r in ok), default=None),
            "smi_peak_mb": stats([float(r.smi_peak_mb) for r in ok if r.smi_peak_mb is not None]),
            "rss_peak_mb_max": max((r.rss_peak_mb or 0 for r in ok), default=None),
            "mem_available_min_mb": min((r.mem_available_min_mb or 0 for r in ok), default=None),
            "swap_out_pages_total": sum(r.swap_out_pages for r in rs),
            "ply_bytes_max": max((r.ply_bytes for r in ok), default=None),
            "splat_bytes_max": max((r.splat_bytes for r in ok), default=None),
            "out_gaussians": sorted({r.out_gaussians for r in ok}),
            "progress_calls": sorted({r.progress_calls for r in ok}),
            "deterministic_per_image": {k: len(v) == 1 for k, v in hashes.items()},
            "vram_allocated_after_release_mb": sorted({r.vram_allocated_after_release_mb for r in ok}),
            "error_types": sorted({r.error_type for r in rs if r.error_type}),
        }
    (args.out / f"summary_{tag}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
