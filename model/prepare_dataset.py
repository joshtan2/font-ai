"""
Prepare extracted glyphs for FontDiffuser training.

Organizes character PNGs into ContentImage/ (reference chars) and 
TargetImage/{font}/ (all chars per font) structure expected by FontDiffuser.

Usage:
    # Quick test with 50 fonts per category
    python prepare_dataset.py --quick-test
    
    # Use specific font for reference (e.g., Arial)
    python prepare_dataset.py --category both --reference-font "C:/Windows/Fonts/Arial.ttf"
    
    # Prepare all fonts with auto-selected reference
    python prepare_dataset.py --category both
    
    # Force regenerate (overwrites existing)
    python prepare_dataset.py --category both --overwrite
"""

import argparse
import shutil
from pathlib import Path
from tqdm import tqdm
from typing import Tuple, List
from PIL import Image, ImageDraw, ImageFont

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

def create_content_images(reference_source, output_dir: Path) -> int:
    """
    Create reference characters in ContentImage/ directory.
    
    Args:
        reference_source: Either Path to font file (.ttf/.otf) or Path to font directory with PNGs
        output_dir: Path to ContentImage/ directory
        
    Returns:
        Number of characters created
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    copied = 0
    
    # Check if reference_source is a font file or directory
    if reference_source.is_file() and reference_source.suffix.lower() in ['.ttf', '.otf']:
        # Render characters from font file
        print(f"Rendering reference characters from: {reference_source.name}")
        for char in set(REFERENCE_CHARS):
            try:
                img = render_character(reference_source, char)
                # Use get_char_filename to handle Windows case-insensitivity
                filename = get_char_filename(char)[:-4]  # Remove .png extension
                dst = output_dir / f"{filename}.png"
                img.save(dst)
                copied += 1
            except Exception as e:
                print(f"Warning: Could not render '{char}': {e}")
    else:
        # Copy from dataset directory
        print(f"Copying reference characters from: {reference_source.name}")
        
        for char in set(REFERENCE_CHARS):
            src = reference_source / get_char_filename(char)
            if src.exists():
                dst = output_dir / f"{char}.png"  # Output without lower_ prefix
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

def prepare_category(category: str, limit: int = None, overwrite: bool = False, reference_font_path: str = None):
    """
    Prepare training data for one category.
    
    Args:
        category: 'serif' or 'sans-serif'
        limit: Maximum number of fonts to process (None = all)
        overwrite: If True, regenerate existing data
        reference_font_path: Path to custom font file for reference characters (e.g., Arial.ttf)
    """
    base_dir = Path(__file__).parent
    dataset_dir = base_dir / "dataset" / category
    output_dir = base_dir / "training_data" / category
    
    if not dataset_dir.exists():
        print(f"Error: Dataset directory not found: {dataset_dir}")
        return
    
    print(f"\n{'='*60}")
    print(f"Preparing {category} training data")
    print(f"{'='*60}")
    
    # Get list of font directories
    font_dirs = [d for d in dataset_dir.iterdir() if d.is_dir()]
    print(f"Found {len(font_dirs)} fonts in {category}")
    
    # Apply limit if specified
    if limit:
        font_dirs = font_dirs[:limit]
        print(f"Limited to {len(font_dirs)} fonts")
    
    # Use reference font (default: Arial for neutral, generic style)
    if reference_font_path:
        print(f"\nUsing reference font: {reference_font_path}")
        reference_font = Path(reference_font_path)
        if not reference_font.exists():
            print(f"Error: Reference font not found: {reference_font_path}")
            print("Falling back to dataset font...")
            reference_font = find_best_reference_font(dataset_dir, font_dirs)
    else:
        print("\nFinding best reference font from dataset...")
        reference_font = find_best_reference_font(dataset_dir, font_dirs)
    
    # Create ContentImage/ directory
    print("\nCreating ContentImage/...")
    content_dir = output_dir / "ContentImage"
    created = create_content_images(reference_font, content_dir)
    
    # Check if we rendered or copied
    if reference_font.suffix.lower() in ['.ttf', '.otf']:
        print(f"Rendered {created} reference characters from {reference_font.name}")
    else:
        print(f"Copied {created} reference characters from dataset font")
    
    # Create TargetImage/ directories
    print("\nCreating TargetImage/...")
    target_dir = output_dir / "TargetImage"
    processed, skipped = create_target_images(dataset_dir, font_dirs, 
                                              target_dir, overwrite)
    
    print(f"\nResults:")
    print(f"  Fonts processed: {processed}")
    print(f"  Fonts skipped: {skipped}")
    print(f"  Output directory: {output_dir}")
    
    # Verify output
    content_files = list(content_dir.glob("*.png"))
    target_fonts = list(target_dir.iterdir())
    
    print(f"\nVerification:")
    print(f"  ContentImage files: {len(content_files)}")
    print(f"  TargetImage fonts: {len(target_fonts)}")
    
    # Sample check
    if target_fonts:
        sample_font = target_fonts[0]
        sample_files = list(sample_font.glob("*.png"))
        print(f"  Sample font '{sample_font.name}': {len(sample_files)} characters")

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
        default="C:/Windows/Fonts/arial.ttf",
        help="Path to font file for reference characters (default: Arial for neutral style)"
    )
    
    args = parser.parse_args()
    
    # Set limit for quick test
    limit = args.limit
    if args.quick_test:
        limit = 50
        print("Quick test mode: processing 50 fonts per category")
    
    # Process categories
    categories = ["serif", "sans-serif"] if args.category == "both" else [args.category]
    
    for category in categories:
        prepare_category(category, limit=limit, overwrite=args.overwrite, 
                        reference_font_path=args.reference_font)
    
    print(f"\n{'='*60}")
    print("Dataset preparation complete!")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
