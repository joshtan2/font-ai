"""
Prepare extracted glyphs for FontDiffuser training.

Organizes character PNGs into ContentImage/ (reference chars) and 
TargetImage/{font}/ (all chars per font) structure expected by FontDiffuser.
Supports train/test splitting to hold out fonts for evaluation.

Output structure:
    training_data/{category}/train/ContentImage/   <- Arial reference chars
    training_data/{category}/train/TargetImage/     <- training fonts
    test_data/{category}/ContentImage/              <- same Arial reference chars
    test_data/{category}/TargetImage/               <- held-out test fonts

Usage:
    # Prepare sans-serif with 7% test split (default)
    python prepare_dataset.py --category sans-serif --overwrite
    
    # Custom test split (10%)
    python prepare_dataset.py --category sans-serif --test-split 0.10 --overwrite
    
    # No test split (all fonts for training)
    python prepare_dataset.py --category sans-serif --no-test-split --overwrite
    
    # Quick test with 50 fonts per category
    python prepare_dataset.py --quick-test
    
    # Use specific font for reference (e.g., Arial)
    python prepare_dataset.py --category both --reference-font "C:/Windows/Fonts/Arial.ttf"
    
    # Force regenerate (overwrites existing)
    python prepare_dataset.py --category both --overwrite
"""

import argparse
import random
import shutil
import sys
from pathlib import Path
from tqdm import tqdm
from typing import Tuple, List
from PIL import Image, ImageDraw, ImageFont

# Load repo-level config (reads ../.env if present)
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import REFERENCE_FONT

# Reference characters (29 total) - used for ContentImage/
REFERENCE_CHARS = [
    'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M',  # Uppercase (13)
    'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm',  # Lowercase (13)
    'y', 'q', '0'  # Special: descenders + digit sample (3)
]

# Image settings
IMG_SIZE = 128
BACKGROUND_COLOR = 255  # White
TEXT_COLOR = 0  # Black

def render_character(font_path: Path, character: str, size: int = IMG_SIZE) -> Image.Image:
    """
    Render a single character from a font file as an image.
    
    Args:
        font_path: Path to TTF/OTF font file
        character: Character to render
        size: Output image size (square)
        
    Returns:
        PIL Image with rendered character
    """
    # Determine optimal font size
    font_size = int(size * 0.7)
    
    try:
        for _ in range(10):
            font = ImageFont.truetype(str(font_path), font_size)
            bbox = font.getbbox(character)
            
            if bbox:
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                max_dim = max(width, height)
                
                if max_dim > size * 0.85:
                    font_size = int(font_size * 0.9)
                elif max_dim < size * 0.65:
                    font_size = int(font_size * 1.1)
                else:
                    break
    except Exception as e:
        print(f"Warning: Could not optimize size for '{character}': {e}")
    
    # Create image
    img = Image.new('L', (size, size), BACKGROUND_COLOR)
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype(str(font_path), font_size)
        bbox = font.getbbox(character)
        
        if bbox:
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            x = (size - width) // 2 - bbox[0]
            y = (size - height) // 2 - bbox[1]
            draw.text((x, y), character, font=font, fill=TEXT_COLOR)
    except Exception as e:
        print(f"Error rendering '{character}': {e}")
    
    return img

def get_char_filename(char):
    """Get filename for character (handles lower_ prefix on Windows)"""
    if char.islower():
        return f"lower_{char}.png"
    return f"{char}.png"

def find_best_reference_font(dataset_dir: Path, fonts: List[Path]) -> Path:
    """
    Find font with best coverage of reference characters.
    Prioritizes fonts with both uppercase AND lowercase letters.
    Requires at least 10/13 lowercase a-m and 10/13 uppercase A-M.
    
    Args:
        dataset_dir: Path to dataset/{category}/ directory
        fonts: List of font directories
        
    Returns:
        Path to font directory with most reference chars
    """
    best_font = None
    best_count = 0
    
    # Separate checks for uppercase and lowercase
    uppercase_required = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M']
    lowercase_required = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm']
    
    for font_dir in fonts:
        # Count coverage for uppercase and lowercase separately
        uppercase_count = sum(1 for char in uppercase_required 
                             if (font_dir / get_char_filename(char)).exists())
        lowercase_count = sum(1 for char in lowercase_required 
                             if (font_dir / get_char_filename(char)).exists())
        
        # Require at least 10/13 of each case
        if uppercase_count >= 10 and lowercase_count >= 10:
            # Count total reference chars
            char_count = sum(1 for char in set(REFERENCE_CHARS) 
                            if (font_dir / get_char_filename(char)).exists())
            
            if char_count > best_count:
                best_count = char_count
                best_font = font_dir
    
    if best_font is None:
        # Fallback: try with lower requirements
        print("Warning: No font with 10+ uppercase AND lowercase. Trying lower threshold...")
        for font_dir in fonts:
            uppercase_count = sum(1 for char in uppercase_required 
                                 if (font_dir / get_char_filename(char)).exists())
            lowercase_count = sum(1 for char in lowercase_required 
                                 if (font_dir / get_char_filename(char)).exists())
            
            if uppercase_count >= 5 and lowercase_count >= 5:
                char_count = sum(1 for char in set(REFERENCE_CHARS) 
                                if (font_dir / get_char_filename(char)).exists())
                if char_count > best_count:
                    best_count = char_count
                    best_font = font_dir
    
    if best_font is None:
        raise ValueError(f"No fonts found with both uppercase and lowercase reference characters in {dataset_dir}")
    
    unique_chars = len(set(REFERENCE_CHARS))
    print(f"Selected reference font: {best_font.name} ({best_count}/{unique_chars} unique chars)")
    return best_font

def char_stem_to_char(stem: str) -> str:
    """Convert a character filename stem back to the actual character.
    
    Examples:
        'A' -> 'A'
        'lower_a' -> 'a'
        'U+0021' -> '!'
        'q' -> 'q'  (standalone lowercase on Windows handled as-is)
        '0' -> '0'
    """
    if stem.startswith('lower_') and len(stem) == 7:
        return stem[6]  # lower_a -> 'a'
    if stem.startswith('U+') and len(stem) == 6:
        try:
            return chr(int(stem[2:], 16))
        except ValueError:
            return None
    if len(stem) == 1:
        return stem
    return None  # Unknown format


def collect_all_char_stems(target_dir: Path) -> set:
    """Scan TargetImage fonts and collect all unique character stems.
    
    Returns set of character filename stems found across all fonts,
    e.g. {'A', 'lower_a', 'U+0021', '0', 'N', ...}
    """
    stems = set()
    if not target_dir.exists():
        return stems
    for font_dir in target_dir.iterdir():
        if not font_dir.is_dir():
            continue
        for img_file in font_dir.glob("*.png"):
            # Filename format: FontName+charStem.png
            name = img_file.stem  # e.g. "A25-SQUANOVA+lower_a"
            parts = name.split('+', 1)
            if len(parts) == 2:
                stems.add(parts[1])
    return stems


def create_content_images(reference_source, output_dir: Path, 
                          target_dir: Path = None) -> int:
    """
    Create reference characters in ContentImage/ directory.
    
    Renders a content image for EVERY character found in TargetImage,
    not just the reference characters. FontDiffuser needs a matching
    ContentImage for each character in TargetImage.
    
    Args:
        reference_source: Either Path to font file (.ttf/.otf) or Path to font directory with PNGs
        output_dir: Path to ContentImage/ directory
        target_dir: Path to TargetImage/ directory (to scan for all character stems)
        
    Returns:
        Number of characters created
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Determine which characters we need
    if target_dir and target_dir.exists():
        # Scan TargetImage to find ALL unique character stems
        needed_stems = collect_all_char_stems(target_dir)
        if not needed_stems:
            # Fallback to reference chars only
            needed_stems = {get_char_filename(c)[:-4] for c in set(REFERENCE_CHARS)}
    else:
        needed_stems = {get_char_filename(c)[:-4] for c in set(REFERENCE_CHARS)}
    
    copied = 0
    
    # Check if reference_source is a font file or directory
    if reference_source.is_file() and reference_source.suffix.lower() in ['.ttf', '.otf']:
        # Render characters from font file
        print(f"Rendering reference characters from: {reference_source.name}")
        print(f"  Characters to render: {len(needed_stems)}")
        for stem in sorted(needed_stems):
            char = char_stem_to_char(stem)
            if char is None:
                continue
            try:
                img = render_character(reference_source, char)
                dst = output_dir / f"{stem}.png"
                img.save(dst)
                copied += 1
            except Exception as e:
                # Silently skip chars the font can't render
                pass
    else:
        # Copy from dataset directory
        print(f"Copying reference characters from: {reference_source.name}")
        for stem in sorted(needed_stems):
            src = reference_source / f"{stem}.png"
            if src.exists():
                dst = output_dir / f"{stem}.png"
                shutil.copy2(src, dst)
                copied += 1
    
    return copied

def create_target_images(dataset_dir: Path, fonts: List[Path], 
                        output_dir: Path, overwrite: bool = False) -> Tuple[int, int]:
    """
    Create per-font directories in TargetImage/ with all characters.
    
    Args:
        dataset_dir: Path to dataset/{category}/ directory
        fonts: List of font directories to process
        output_dir: Path to TargetImage/ directory
        overwrite: If False, skip fonts that already exist
        
    Returns:
        Tuple of (fonts_processed, fonts_skipped)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    processed = 0
    skipped = 0
    
    for font_dir in tqdm(fonts, desc="Creating target images"):
        font_name = font_dir.name
        font_output_dir = output_dir / font_name
        
        # Skip if already exists and not overwriting
        if font_output_dir.exists() and not overwrite:
            # Check if it has reasonable number of files
            existing_files = list(font_output_dir.glob("*.png"))
            if len(existing_files) > 20:  # At least 20 characters
                skipped += 1
                continue
        
        # Create font directory
        font_output_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy all character images with FontDiffuser naming: fontname+char.png
        # Keep lower_ prefix for lowercase to avoid Windows case collisions
        # e.g. lower_m.png -> FontName+lower_m.png (distinct from FontName+M.png)
        char_files = list(font_dir.glob("*.png"))
        for char_file in char_files:
            char = char_file.stem  # e.g. 'A', 'lower_m', 'U+0021'
            dst = font_output_dir / f"{font_name}+{char}.png"
            shutil.copy2(char_file, dst)
        
        processed += 1
    
    return processed, skipped

def prepare_category(category: str, limit: int = None, overwrite: bool = False, 
                     reference_font_path: str = None, test_split: float = 0.07, 
                     seed: int = 42, test_only: bool = False):
    """
    Prepare training and test data for one category.
    
    Splits fonts into train/test sets. Training data goes to:
        training_data/{category}/train/ContentImage/
        training_data/{category}/train/TargetImage/
    Test data goes to:
        test_data/{category}/ContentImage/
        test_data/{category}/TargetImage/
    
    Args:
        category: 'serif' or 'sans-serif'
        limit: Maximum number of fonts to process (None = all)
        overwrite: If True, regenerate existing data
        reference_font_path: Path to custom font file for reference characters (e.g., Arial.ttf)
        test_split: Fraction of fonts to hold out for testing (0.0 = no split)
        seed: Random seed for reproducible train/test splits
        test_only: If True, only generate test data (uses existing training fonts to determine split)
    """
    base_dir = Path(__file__).parent
    dataset_dir = base_dir / "dataset" / category
    train_output_dir = base_dir / "training_data" / category / "train"
    test_output_dir = base_dir / "test_data" / category
    
    if not dataset_dir.exists():
        print(f"Error: Dataset directory not found: {dataset_dir}")
        return
    
    print(f"\n{'='*60}")
    print(f"Preparing {category} training data")
    print(f"{'='*60}")
    
    # Get list of font directories
    font_dirs = sorted([d for d in dataset_dir.iterdir() if d.is_dir()])
    print(f"Found {len(font_dirs)} fonts in {category}")
    
    # Apply limit if specified
    if limit:
        font_dirs = font_dirs[:limit]
        print(f"Limited to {len(font_dirs)} fonts")
    
    # Split into train/test
    if test_split > 0:
        # Check if training data already exists (for --test-only mode)
        existing_train_target = train_output_dir / "TargetImage"
        if test_only and existing_train_target.exists():
            # Determine test fonts by excluding fonts already in training
            existing_train_names = {d.name for d in existing_train_target.iterdir() if d.is_dir()}
            train_fonts = [d for d in font_dirs if d.name in existing_train_names]
            test_fonts = [d for d in font_dirs if d.name not in existing_train_names]
            print(f"\nTest-only mode (using existing training data):")
            print(f"  Existing training fonts: {len(train_fonts)}")
            print(f"  Test fonts (held out): {len(test_fonts)}")
            if not test_fonts:
                # All fonts are in training — use seed-based split to pick test fonts
                print("  All dataset fonts are in training. Using seed-based split...")
                rng = random.Random(seed)
                shuffled = font_dirs.copy()
                rng.shuffle(shuffled)
                n_test = max(1, int(len(shuffled) * test_split))
                test_fonts = sorted(shuffled[:n_test], key=lambda p: p.name)
                print(f"  Selected {len(test_fonts)} fonts for testing")
        else:
            rng = random.Random(seed)
            shuffled = font_dirs.copy()
            rng.shuffle(shuffled)
            n_test = max(1, int(len(shuffled) * test_split))
            test_fonts = sorted(shuffled[:n_test], key=lambda p: p.name)
            train_fonts = sorted(shuffled[n_test:], key=lambda p: p.name)
            print(f"\nTrain/test split (seed={seed}, split={test_split}):")
            print(f"  Training fonts: {len(train_fonts)}")
            print(f"  Test fonts: {len(test_fonts)}")
        print(f"  Test font names: {[f.name for f in test_fonts]}")
    else:
        train_fonts = font_dirs
        test_fonts = []
        print(f"\nNo test split — all {len(train_fonts)} fonts used for training")
    
    # Clean existing output if overwriting
    if overwrite:
        if test_only:
            # Only clean test data
            if test_output_dir.exists():
                print(f"  Removing existing test data: {test_output_dir}")
                shutil.rmtree(test_output_dir)
        else:
            for d in [train_output_dir, test_output_dir]:
                if d.exists():
                    print(f"  Removing existing: {d}")
                    shutil.rmtree(d)
    
    # Resolve reference font
    if reference_font_path:
        print(f"\nUsing reference font: {reference_font_path}")
        reference_font = Path(reference_font_path)
        if not reference_font.exists():
            print(f"Error: Reference font not found: {reference_font_path}")
            print("Falling back to dataset font...")
            reference_font = find_best_reference_font(dataset_dir, train_fonts)
    else:
        print("\nFinding best reference font from dataset...")
        reference_font = find_best_reference_font(dataset_dir, train_fonts)
    
    # --- Training data ---
    if not test_only:
        print(f"\n--- Training Data ---")
        
        # Create train TargetImage/ FIRST (so we can scan it for all characters)
        print("Creating train TargetImage/...")
        train_target_dir = train_output_dir / "TargetImage"
        processed, skipped = create_target_images(dataset_dir, train_fonts, 
                                                  train_target_dir, overwrite)
        print(f"  Fonts processed: {processed}, skipped: {skipped}")
        
        # Create train ContentImage/ (renders ALL characters found in TargetImage)
        print("Creating train ContentImage/...")
        train_content_dir = train_output_dir / "ContentImage"
        created = create_content_images(reference_font, train_content_dir, 
                                        target_dir=train_target_dir)
        if reference_font.suffix.lower() in ['.ttf', '.otf']:
            print(f"Rendered {created} content images from {reference_font.name}")
        else:
            print(f"Copied {created} content images from dataset font")
    else:
        print(f"\n--- Skipping training data (--test-only) ---")
        train_content_dir = train_output_dir / "ContentImage"
        train_target_dir = train_output_dir / "TargetImage"
    
    # --- Test data ---
    if test_fonts:
        print(f"\n--- Test Data ---")
        
        # Create test TargetImage/ FIRST
        print("Creating test TargetImage/...")
        test_target_dir = test_output_dir / "TargetImage"
        test_processed, test_skipped = create_target_images(dataset_dir, test_fonts,
                                                             test_target_dir, overwrite)
        print(f"  Fonts processed: {test_processed}, skipped: {test_skipped}")
        
        # Create test ContentImage/ (same Arial, all characters)
        print("Creating test ContentImage/...")
        test_content_dir = test_output_dir / "ContentImage"
        test_created = create_content_images(reference_font, test_content_dir,
                                              target_dir=test_target_dir)
        print(f"  {test_created} content images")
    
    # --- Summary ---
    print(f"\n{'='*60}")
    print(f"Summary for {category}:")
    print(f"{'='*60}")
    
    if train_content_dir.exists() and train_target_dir.exists():
        train_content_files = list(train_content_dir.glob("*.png"))
        train_target_fonts = [d for d in train_target_dir.iterdir() if d.is_dir()]
        print(f"  Training:")
        print(f"    ContentImage files: {len(train_content_files)}")
        print(f"    TargetImage fonts:  {len(train_target_fonts)}")
        print(f"    Output: {train_output_dir}")
    
    if test_fonts:
        test_content_files = list(test_content_dir.glob("*.png"))
        test_target_fonts = [d for d in test_target_dir.iterdir() if d.is_dir()] if test_target_dir.exists() else []
        print(f"  Testing:")
        print(f"    ContentImage files: {len(test_content_files)}")
        print(f"    TargetImage fonts:  {len(test_target_fonts)}")
        print(f"    Output: {test_output_dir}")
    
    # Sample check
    if train_target_fonts:
        sample_font = train_target_fonts[0]
        sample_files = list(sample_font.glob("*.png"))
        print(f"  Sample train font '{sample_font.name}': {len(sample_files)} characters")

def main():
    parser = argparse.ArgumentParser(
        description="Prepare extracted glyphs for FontDiffuser training"
    )
    parser.add_argument(
        "--category",
        choices=["serif", "sans-serif", "both"],
        default="both",
        help="Font category to process"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of fonts per category (for testing)"
    )
    parser.add_argument(
        "--quick-test",
        action="store_true",
        help="Quick test mode: process 50 fonts per category"
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Regenerate existing training data"
    )
    parser.add_argument(
        "--reference-font",
        type=str,
        default=REFERENCE_FONT,
        help="Path to font file for reference characters (default: from .env or OS-detected)"
    )
    parser.add_argument(
        "--test-split",
        type=float,
        default=0.07,
        help="Fraction of fonts to hold out for testing (default: 0.07 = 7%%)"
    )
    parser.add_argument(
        "--no-test-split",
        action="store_true",
        help="Disable test split — use all fonts for training"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible train/test splits (default: 42)"
    )
    parser.add_argument(
        "--test-only",
        action="store_true",
        help="Only generate test data without modifying existing training data"
    )
    
    args = parser.parse_args()
    
    # Set limit for quick test
    limit = args.limit
    if args.quick_test:
        limit = 50
        print("Quick test mode: processing 50 fonts per category")
    
    # Determine test split
    test_split = 0.0 if args.no_test_split else args.test_split
    
    # Process categories
    categories = ["serif", "sans-serif"] if args.category == "both" else [args.category]
    
    for category in categories:
        prepare_category(category, limit=limit, overwrite=args.overwrite, 
                        reference_font_path=args.reference_font,
                        test_split=test_split, seed=args.seed,
                        test_only=args.test_only)
    
    print(f"\n{'='*60}")
    print("Dataset preparation complete!")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
