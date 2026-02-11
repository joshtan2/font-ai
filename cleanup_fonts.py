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
    
    skip_words = [
        'bold', 'italic', 'light', 'thin', 'black', 'heavy',
        'medium', 'semi', 'extra', 'ultra', 'condensed', 'expanded',
        'oblique', 'slanted', '-i.', '-b.', '-bi.', '-it.',
        '_bold', '_italic', '_light', '_thin', 'demi'
    ]
    
    for word in skip_words:
        if word in filename_lower:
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
