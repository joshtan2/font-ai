"""
Evaluate FontDiffuser checkpoints by generating samples and comparing
against ground truth test font images using SSIM and L1 metrics.

Produces a score table across all available checkpoints so you can
pick the best one for Phase 2 training.

Usage:
    cd <font-ai>/model
    python evaluate_checkpoints.py
    python evaluate_checkpoints.py --max-fonts 10    # Fewer fonts = faster
    python evaluate_checkpoints.py --steps 10000 20000 30000  # Specific checkpoints only

Configuration (paths, device, run name) is loaded from ../.env — copy
.env.example to .env and edit before running.
"""

import os
import sys
import argparse
import time
import csv
from pathlib import Path
from PIL import Image
import numpy as np

# Load repo-level config (reads ../.env if present)
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import FONTDIFFUSER_DIR, FONT_CATEGORY, CKPT_BASE as _CKPT_BASE_DEFAULT, CUDA_DEVICE

# Add FontDiffuser to path
sys.path.insert(0, str(FONTDIFFUSER_DIR))

import torch
import torchvision.transforms as transforms
from accelerate.utils import set_seed

from src import (FontDiffuserDPMPipeline,
                 FontDiffuserModelDPM,
                 build_ddpm_scheduler,
                 build_unet,
                 build_content_encoder,
                 build_style_encoder)

# === Configuration ===
TEST_DATA_DIR = Path(__file__).parent / "test_data" / FONT_CATEGORY
CKPT_BASE = _CKPT_BASE_DEFAULT
RESULTS_DIR = Path(__file__).parent / "eval_results"

# Characters to evaluate
EVAL_CHARS = [
    "N", "O", "R", "S", "T", "W", "Z",
    "n", "r", "s", "t", "w",
    "1", "5", "8",
]

STYLE_CHAR = "A"


# === Metrics ===

def compute_ssim(img1: np.ndarray, img2: np.ndarray) -> float:
    """Compute Structural Similarity Index (SSIM) between two grayscale images.
    Returns value between -1 and 1 (higher = more similar)."""
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2

    img1 = img1.astype(np.float64)
    img2 = img2.astype(np.float64)

    mu1 = img1.mean()
    mu2 = img2.mean()
    sigma1_sq = img1.var()
    sigma2_sq = img2.var()
    sigma12 = ((img1 - mu1) * (img2 - mu2)).mean()

    numerator = (2 * mu1 * mu2 + C1) * (2 * sigma12 + C2)
    denominator = (mu1 ** 2 + mu2 ** 2 + C1) * (sigma1_sq + sigma2_sq + C2)

    return float(numerator / denominator)


def compute_l1(img1: np.ndarray, img2: np.ndarray) -> float:
    """Compute mean L1 (absolute) distance between two images. Lower = better."""
    return float(np.abs(img1.astype(np.float64) - img2.astype(np.float64)).mean())


def compute_mse(img1: np.ndarray, img2: np.ndarray) -> float:
    """Compute Mean Squared Error. Lower = better."""
    return float(((img1.astype(np.float64) - img2.astype(np.float64)) ** 2).mean())


# === FontDiffuser helpers (reused from run_inference_test.py) ===

def get_content_image_path(char: str) -> Path:
    if char.islower():
        return TEST_DATA_DIR / "ContentImage" / f"lower_{char}.png"
    return TEST_DATA_DIR / "ContentImage" / f"{char}.png"


def get_style_image_path(font: str, char: str) -> Path:
    if char.islower():
        filename = f"{font}+lower_{char}.png"
    else:
        filename = f"{font}+{char}.png"
    return TEST_DATA_DIR / "TargetImage" / font / filename


def get_ground_truth_path(font: str, char: str) -> Path:
    """Get the ground truth image for a character from the test font."""
    return get_style_image_path(font, char)


def build_args(ckpt_dir: str):
    from configs.fontdiffuser import get_parser
    parser = get_parser()
    parser.add_argument("--ckpt_dir", type=str, default=None)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--controlnet", type=bool, default=False)
    parser.add_argument("--character_input", action="store_true")
    parser.add_argument("--content_character", type=str, default=None)
    parser.add_argument("--content_image_path", type=str, default=None)
    parser.add_argument("--style_image_path", type=str, default=None)
    parser.add_argument("--save_image", action="store_true")
    parser.add_argument("--save_image_dir", type=str, default=None)
    parser.add_argument("--device", type=str, default=CUDA_DEVICE)
    parser.add_argument("--ttf_path", type=str, default="ttf/KaiXinSongA.ttf")

    args = parser.parse_args([
        f"--ckpt_dir={ckpt_dir}",
        "--resolution=96",
        "--style_image_size=96",
        "--content_image_size=96",
        "--content_encoder_downsample_size=3",
        "--channel_attn=True",
        "--content_start_channel=64",
        "--style_start_channel=64",
        "--num_inference_steps=50",
        "--guidance_scale=7.5",
        "--seed=42",
    ])
    args.style_image_size = (args.style_image_size, args.style_image_size)
    args.content_image_size = (args.content_image_size, args.content_image_size)
    return args


def load_pipeline(args):
    unet = build_unet(args=args)
    unet.load_state_dict(torch.load(f"{args.ckpt_dir}/unet.pth", map_location="cpu"))
    style_encoder = build_style_encoder(args=args)
    style_encoder.load_state_dict(torch.load(f"{args.ckpt_dir}/style_encoder.pth", map_location="cpu"))
    content_encoder = build_content_encoder(args=args)
    content_encoder.load_state_dict(torch.load(f"{args.ckpt_dir}/content_encoder.pth", map_location="cpu"))

    model = FontDiffuserModelDPM(
        unet=unet, style_encoder=style_encoder, content_encoder=content_encoder)
    model.to(args.device)

    train_scheduler = build_ddpm_scheduler(args=args)
    pipe = FontDiffuserDPMPipeline(
        model=model,
        ddpm_train_scheduler=train_scheduler,
        model_type=args.model_type,
        guidance_type=args.guidance_type,
        guidance_scale=args.guidance_scale,
    )
    return pipe


def process_images(args, content_path, style_path):
    content_image = Image.open(content_path).convert('RGB')
    style_image = Image.open(style_path).convert('RGB')

    content_transforms = transforms.Compose([
        transforms.Resize(args.content_image_size,
                          interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.ToTensor(),
        transforms.Normalize([0.5], [0.5])])
    style_transforms = transforms.Compose([
        transforms.Resize(args.style_image_size,
                          interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.ToTensor(),
        transforms.Normalize([0.5], [0.5])])

    content_tensor = content_transforms(content_image)[None, :].to(args.device)
    style_tensor = style_transforms(style_image)[None, :].to(args.device)
    return content_tensor, style_tensor


def generate_one(args, pipe, content_tensor, style_tensor):
    with torch.no_grad():
        images = pipe.generate(
            content_images=content_tensor,
            style_images=style_tensor,
            batch_size=1,
            order=args.order,
            num_inference_step=args.num_inference_steps,
            content_encoder_downsample_size=args.content_encoder_downsample_size,
            t_start=args.t_start,
            t_end=args.t_end,
            dm_size=args.content_image_size,
            algorithm_type=args.algorithm_type,
            skip_type=args.skip_type,
            method=args.method,
            correcting_x0_fn=args.correcting_x0_fn)
    return images[0]


def image_to_grayscale_array(img: Image.Image, size: int = 96) -> np.ndarray:
    """Convert PIL image to grayscale numpy array at target size."""
    return np.array(img.convert('L').resize((size, size), Image.BILINEAR))


def evaluate_checkpoint(step: int, fonts: list, args_template=None, pipe=None):
    """Evaluate a single checkpoint. Returns dict of metrics."""
    ckpt_dir = CKPT_BASE / f"global_step_{step}"
    if not ckpt_dir.exists():
        return None

    print(f"\n{'='*60}")
    print(f"Evaluating checkpoint: step {step}")
    print(f"{'='*60}")

    if pipe is None:
        args = build_args(str(ckpt_dir))
        set_seed(42)
        print("  Loading model...")
        pipe = load_pipeline(args)
        args_template = args
    else:
        # Update checkpoint path in existing args
        args_template.ckpt_dir = str(ckpt_dir)

    all_ssim = []
    all_l1 = []
    all_mse = []
    samples_generated = 0
    samples_failed = 0
    t_start = time.time()

    for font in fonts:
        style_path = get_style_image_path(font, STYLE_CHAR)
        if not style_path.exists():
            continue

        for char in EVAL_CHARS:
            content_path = get_content_image_path(char)
            gt_path = get_ground_truth_path(font, char)

            if not content_path.exists() or not gt_path.exists():
                continue

            try:
                content_tensor, style_tensor = process_images(
                    args_template, content_path, style_path)
                generated = generate_one(args_template, pipe, content_tensor, style_tensor)

                # Convert to comparable arrays
                gen_arr = image_to_grayscale_array(generated)
                gt_arr = image_to_grayscale_array(Image.open(gt_path))

                ssim = compute_ssim(gen_arr, gt_arr)
                l1 = compute_l1(gen_arr, gt_arr)
                mse = compute_mse(gen_arr, gt_arr)

                all_ssim.append(ssim)
                all_l1.append(l1)
                all_mse.append(mse)
                samples_generated += 1

            except Exception as e:
                samples_failed += 1

        print(f"  {font}: {samples_generated} samples so far")

    elapsed = time.time() - t_start

    if not all_ssim:
        print(f"  No samples generated!")
        return None

    result = {
        "step": step,
        "ssim_mean": np.mean(all_ssim),
        "ssim_std": np.std(all_ssim),
        "l1_mean": np.mean(all_l1),
        "l1_std": np.std(all_l1),
        "mse_mean": np.mean(all_mse),
        "mse_std": np.std(all_mse),
        "samples": samples_generated,
        "failed": samples_failed,
        "time_sec": elapsed,
    }

    print(f"  SSIM: {result['ssim_mean']:.4f} ± {result['ssim_std']:.4f}")
    print(f"  L1:   {result['l1_mean']:.2f} ± {result['l1_std']:.2f}")
    print(f"  MSE:  {result['mse_mean']:.1f} ± {result['mse_std']:.1f}")
    print(f"  Samples: {samples_generated}, Time: {elapsed:.0f}s")

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate FontDiffuser checkpoints against ground truth")
    parser.add_argument("--steps", type=int, nargs="+", default=None,
                        help="Specific checkpoint steps to evaluate (default: all available)")
    parser.add_argument("--max-fonts", type=int, default=10,
                        help="Max test fonts to use (default: 10, use 0 for all)")
    parser.add_argument("--ckpt-base", type=str, default=None,
                        help="Override checkpoint base directory")
    args = parser.parse_args()

    global CKPT_BASE
    if args.ckpt_base:
        CKPT_BASE = Path(args.ckpt_base)

    # Discover test fonts
    all_fonts = sorted([
        d.name for d in (TEST_DATA_DIR / "TargetImage").iterdir() if d.is_dir()
    ])

    if args.max_fonts and args.max_fonts > 0 and len(all_fonts) > args.max_fonts:
        import random
        random.seed(42)
        fonts = sorted(random.sample(all_fonts, args.max_fonts))
    else:
        fonts = all_fonts

    # Discover checkpoints
    if args.steps:
        steps = sorted(args.steps)
    else:
        steps = sorted([
            int(d.name.replace("global_step_", ""))
            for d in CKPT_BASE.iterdir()
            if d.is_dir() and d.name.startswith("global_step_")
        ])

    if not steps:
        print(f"No checkpoints found in {CKPT_BASE}")
        return

    print(f"Checkpoints to evaluate: {steps}")
    print(f"Test fonts: {len(fonts)} (of {len(all_fonts)} available)")
    print(f"Chars per font: {len(EVAL_CHARS)}")
    print(f"Max samples per checkpoint: {len(fonts) * len(EVAL_CHARS)}")

    # Change to FontDiffuser dir
    original_cwd = os.getcwd()
    os.chdir(str(FONTDIFFUSER_DIR))

    results = []
    try:
        for step in steps:
            # Each checkpoint needs its own model load (different weights)
            result = evaluate_checkpoint(step, fonts)
            if result:
                results.append(result)
            # Free GPU memory between checkpoints
            torch.cuda.empty_cache()
    finally:
        os.chdir(original_cwd)

    if not results:
        print("\nNo results to report.")
        return

    # Print summary table
    print(f"\n{'='*80}")
    print(f"CHECKPOINT EVALUATION SUMMARY")
    print(f"{'='*80}")
    print(f"{'Step':>8} | {'SSIM ↑':>12} | {'L1 ↓':>12} | {'MSE ↓':>12} | {'Samples':>8} | {'Time':>6}")
    print(f"{'-'*8}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*8}-+-{'-'*6}")

    best_ssim_step = max(results, key=lambda r: r["ssim_mean"])["step"]
    best_l1_step = min(results, key=lambda r: r["l1_mean"])["step"]

    for r in results:
        ssim_marker = " ★" if r["step"] == best_ssim_step else ""
        l1_marker = " ★" if r["step"] == best_l1_step else ""
        print(f"{r['step']:>8} | {r['ssim_mean']:.4f}±{r['ssim_std']:.3f}{ssim_marker:>1} | "
              f"{r['l1_mean']:.2f}±{r['l1_std']:.1f}{l1_marker:>1} | "
              f"{r['mse_mean']:.1f}±{r['mse_std']:.0f} | "
              f"{r['samples']:>8} | {r['time_sec']:>5.0f}s")

    print(f"\n★ Best SSIM: step {best_ssim_step}")
    print(f"★ Best L1:   step {best_l1_step}")

    if best_ssim_step == best_l1_step:
        print(f"\n→ Recommended checkpoint: global_step_{best_ssim_step}")
    else:
        print(f"\n→ SSIM and L1 disagree. Check the table — SSIM is generally more reliable.")
        print(f"→ Recommended: global_step_{best_ssim_step} (best SSIM)")

    # Save results to CSV
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = RESULTS_DIR / "checkpoint_scores.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print(f"\nResults saved to: {csv_path}")


if __name__ == "__main__":
    main()
