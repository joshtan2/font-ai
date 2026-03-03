"""
Batch inference test using FontDiffuser's sampling pipeline.

Tests the trained Phase 1 model on held-out test fonts by generating
characters and saving results for visual inspection. Loads the model
once and generates all samples in-process for efficiency.

Usage:
    cd <font-ai>/model
    python run_inference_test.py
    python run_inference_test.py --ckpt_step 6000  # Use a different checkpoint

Configuration (paths, device, run name) is loaded from ../.env — copy
.env.example to .env and edit before running.
"""

import os
import sys
import argparse
import time
from pathlib import Path
from PIL import Image

# Load repo-level config (reads ../.env if present)
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import FONTDIFFUSER_DIR, FONT_CATEGORY, CKPT_BASE, DEFAULT_CKPT_STEP, CUDA_DEVICE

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
OUTPUT_BASE = Path(__file__).parent / "inference_output"

# Test fonts — auto-discovered from test_data, or override with a subset
TEST_FONTS = sorted([
    d.name for d in (TEST_DATA_DIR / "TargetImage").iterdir() if d.is_dir()
])

# Use a representative sample if there are many test fonts
MAX_TEST_FONTS = 3  # Set to None to test all

# Characters to generate — a mix of uppercase, lowercase, digits
TEST_CHARS = [
    "N", "O", "R", "S", "T", "W", "Z",      # uppercase
    "n", "r", "s", "t", "w",                   # lowercase
    "1", "5", "8",                              # digits
]

# Style reference character
STYLE_CHAR = "A"


def get_content_image_path(char: str) -> Path:
    """Get the content image (Arial reference) for a character."""
    if char.islower():
        filename = f"lower_{char}.png"
    else:
        filename = f"{char}.png"
    return TEST_DATA_DIR / "ContentImage" / filename


def get_style_image_path(font: str, char: str) -> Path:
    """Get a style reference image from a test font."""
    if char.islower():
        filename = f"{font}+lower_{char}.png"
    else:
        filename = f"{font}+{char}.png"
    return TEST_DATA_DIR / "TargetImage" / font / filename


def build_args(ckpt_dir: str):
    """Build args namespace matching FontDiffuser's expected config."""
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
    """Load FontDiffuser model and create sampling pipeline."""
    print("Loading model...")
    unet = build_unet(args=args)
    unet.load_state_dict(torch.load(f"{args.ckpt_dir}/unet.pth", map_location="cpu"))
    style_encoder = build_style_encoder(args=args)
    style_encoder.load_state_dict(torch.load(f"{args.ckpt_dir}/style_encoder.pth", map_location="cpu"))
    content_encoder = build_content_encoder(args=args)
    content_encoder.load_state_dict(torch.load(f"{args.ckpt_dir}/content_encoder.pth", map_location="cpu"))

    model = FontDiffuserModelDPM(
        unet=unet,
        style_encoder=style_encoder,
        content_encoder=content_encoder)
    model.to(args.device)

    train_scheduler = build_ddpm_scheduler(args=args)
    pipe = FontDiffuserDPMPipeline(
        model=model,
        ddpm_train_scheduler=train_scheduler,
        model_type=args.model_type,
        guidance_type=args.guidance_type,
        guidance_scale=args.guidance_scale,
    )
    print("Model loaded successfully!")
    return pipe


def process_images(args, content_path, style_path):
    """Load and transform content+style images."""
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
    """Generate a single character image."""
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


def save_image(image, save_path):
    """Save a generated PIL image as PNG."""
    image.save(save_path)


def main():
    parser = argparse.ArgumentParser(description="Batch inference test")
    parser.add_argument("--ckpt_step", type=int, default=DEFAULT_CKPT_STEP,
                        help=f"Checkpoint step to use (default: {DEFAULT_CKPT_STEP})")
    cli_args = parser.parse_args()

    ckpt_dir = CKPT_BASE / f"global_step_{cli_args.ckpt_step}"
    if not ckpt_dir.exists():
        print(f"Checkpoint not found: {ckpt_dir}")
        available = sorted(CKPT_BASE.glob("global_step_*"))
        print(f"Available: {[p.name for p in available]}")
        return

    # Change to FontDiffuser dir so imports work
    original_cwd = os.getcwd()
    os.chdir(str(FONTDIFFUSER_DIR))

    try:
        args = build_args(str(ckpt_dir))
        set_seed(42)
        pipe = load_pipeline(args)

        # Select fonts to test
        fonts_to_test = TEST_FONTS
        if MAX_TEST_FONTS and len(fonts_to_test) > MAX_TEST_FONTS:
            import random
            random.seed(42)
            fonts_to_test = sorted(random.sample(fonts_to_test, MAX_TEST_FONTS))

        print(f"\n=== FontDiffuser Inference Test ===")
        print(f"Checkpoint: {ckpt_dir.name}")
        print(f"Style reference: '{STYLE_CHAR}' from each test font")
        print(f"Test fonts: {len(fonts_to_test)} (of {len(TEST_FONTS)} available)")
        print(f"Chars per font: {len(TEST_CHARS)}")
        print(f"Total samples: {len(fonts_to_test) * len(TEST_CHARS)}")

        total = 0
        success = 0
        start_time = time.time()

        for font in fonts_to_test:
            print(f"\n--- Font: {font} ---")
            font_output = OUTPUT_BASE / f"step_{cli_args.ckpt_step}" / font
            font_output.mkdir(parents=True, exist_ok=True)

            # Get style image from this font
            style_path = get_style_image_path(font, STYLE_CHAR)
            if not style_path.exists():
                print(f"  Style image not found: {style_path}")
                continue

            for char in TEST_CHARS:
                content_path = get_content_image_path(char)
                if not content_path.exists():
                    print(f"  Content image not found: {content_path}")
                    continue

                total += 1
                char_label = f"lower_{char}" if char.islower() else char
                save_path = font_output / f"{char_label}.png"

                try:
                    t0 = time.time()
                    content_tensor, style_tensor = process_images(args, content_path, style_path)
                    image = generate_one(args, pipe, content_tensor, style_tensor)
                    save_image(image, save_path)
                    dt = time.time() - t0
                    success += 1
                    print(f"  '{char}' -> {save_path.name} ({dt:.1f}s)")
                except Exception as e:
                    print(f"  '{char}' FAILED: {e}")

        elapsed = time.time() - start_time
        print(f"\n=== Results ===")
        print(f"Generated: {success}/{total} ({elapsed:.0f}s total, {elapsed/max(total,1):.1f}s/sample)")
        print(f"Output: {OUTPUT_BASE / f'step_{cli_args.ckpt_step}'}")
        print(f"\nOpen the output folder to visually inspect generated characters.")

    finally:
        os.chdir(original_cwd)


if __name__ == "__main__":
    main()
