"""
Clean up font folders - remove bold, italic, and other variants
Keep only regular fonts and convert to TTF preference
"""
from pathlib import Path
import shutil

BASE_DIR = Path(__file__).parent
SANS_SERIF_DIR = BASE_DIR / "fonts" / "sans-serif"
SERIF_DIR = BASE_DIR / "fonts" / "serif"

def is_regular_font(filename):
    """Check if font is regular variant"""
    filename_lower = filename.lower()
    base_name = filename_lower.replace('.ttf', '').replace('.otf', '')
    
    # Skip if contains variant indicators or demo versions
    skip_patterns = [
        'bold', 'italic', 'light', 'thin', 'black', 'heavy',
        'medium', 'semi', 'extra', 'ultra', 'condensed', 'expanded',
        'oblique', 'slanted', 'demi', 'narrow', 'wide', 'compressed',
        '-i.', '-b.', '-bi.', '-it.', '-i_', '-b_',
        '_bold', '_italic', '_light', '_thin', '_black', '_heavy',
        '_medium', '_semi', '_extra', '_ultra', '_narrow',
        'ital', 'obl', 'demo', 'trial', 'outline',
        # Abbreviations used in font names
        ' bd.', ' bd ', '_bd.', '_bd_', '-bd.', '-bd-',  # Bold
        ' it.', ' it ', '_it.', '_it_', '-it.', '-it-',  # Italic
        ' lt.', ' lt ', '_lt.', '_lt_', '-lt.', '-lt-',  # Light
        ' eb.', ' eb ', '_eb.', '_eb_', '-eb.', '-eb-',  # Extra Bold
        ' sb.', ' sb ', '_sb.', '_sb_', '-sb.', '-sb-',  # Semi Bold
        ' th.', ' th ', '_th.', '_th_', '-th.', '-th-',  # Thin
        ' md.', ' md ', '_md.', '_md_', '-md.', '-md-',  # Medium
        ' bl.', ' bl ', '_bl.', '_bl_', '-bl.', '-bl-',  # Black
        ' rg it', ' rg_it', '-rg_it', '-rg-it'  # Regular Italic combos
    ]
    
    # Check for variant patterns
    for pattern in skip_patterns:
        if pattern in base_name:
            return False
    
    # Additional check: if filename contains "regular" but also has variant words after it
    # This catches cases like "Font-RegularItalic" or "Font-Regular-Bold"
    if 'regular' in base_name:
        parts_after_regular = base_name.split('regular', 1)[1] if 'regular' in base_name else ''
        for pattern in skip_patterns:
            if pattern in parts_after_regular:
                return False
    
    return True

def cleanup_directory(directory):
    """Remove variant fonts from directory"""
    print(f"\nCleaning {directory.name}...")
    
    ttf_files = list(directory.glob("*.ttf"))
    otf_files = list(directory.glob("*.otf"))
    
    print(f"  Found {len(ttf_files)} TTF and {len(otf_files)} OTF files")
    
    removed_count = 0
    kept_ttf = 0
    kept_otf = 0
    
    # Remove variants
    for font_file in ttf_files + otf_files:
        if not is_regular_font(font_file.name):
            print(f"  Removing variant: {font_file.name}")
            font_file.unlink()
            removed_count += 1
        else:
            if font_file.suffix.lower() == '.ttf':
                kept_ttf += 1
            else:
                kept_otf += 1
    
    print(f"  ✓ Removed {removed_count} variant fonts")
    print(f"  ✓ Kept {kept_ttf} TTF and {kept_otf} OTF regular fonts")
    
    return kept_ttf, kept_otf

# Clean both directories
print("="*60)
print("Font Cleanup - Removing Bold/Italic Variants")
print("="*60)

sans_ttf, sans_otf = cleanup_directory(SANS_SERIF_DIR)
serif_ttf, serif_otf = cleanup_directory(SERIF_DIR)

print(f"\n{'='*60}")
print("CLEANUP COMPLETE")
print(f"Sans-serif: {sans_ttf} TTF, {sans_otf} OTF")
print(f"Serif: {serif_ttf} TTF, {serif_otf} OTF")
print(f"Total regular fonts: {sans_ttf + sans_otf + serif_ttf + serif_otf}")
print(f"{'='*60}")
