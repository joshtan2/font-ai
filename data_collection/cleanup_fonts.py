"""
Clean up font folders - remove bold, italic, and other variants
Keep only TTF regular fonts (remove OTF, WOFF, duplicates, variants)
"""
from pathlib import Path
import shutil
import re

BASE_DIR = Path(__file__).parent.parent
SANS_SERIF_DIR = BASE_DIR / "fonts" / "sans-serif"
SERIF_DIR = BASE_DIR / "fonts" / "serif"

def get_font_base_name(filename):
    """Extract base font family name without variants or extensions"""
    name = filename.lower()
    # Remove extensions
    name = re.sub(r'\.(ttf|otf|woff2?)', '', name)
    # Remove common variant suffixes
    name = re.sub(r'[-_\s](regular|rg|normal|book|roman|display|text|std)$', '', name)
    # Remove numbered versions (_1, _2, etc.)
    name = re.sub(r'_\d+$', '', name)
    return name.strip()

def is_regular_font(filename):
    """Check if font is regular variant (not bold/italic/etc)"""
    filename_lower = filename.lower()
    base_name = filename_lower.replace('.ttf', '').replace('.otf', '').replace('.woff2', '').replace('.woff', '')
    
    # Skip if contains variant indicators
    skip_patterns = [
        # Common weight variants
        'bold', 'light', 'thin', 'black', 'heavy', 'medium', 
        'demi', 'ultra', 'extra',
        # Style variants
        'italic', 'oblique', 'slanted', 'cursive',
        # Width variants
        'condensed', 'compressed', 'narrow', 'extended', 'expanded', 'wide',
        # Versions
        'demo', 'trial', 'preview', 'sample',
        # Effects
        'outline', 'inline', 'shadow', 'rough', 'stencil',
        # Subfamily indicators (e.g., BebasKai vs Bebas)
        'kai', 'neue',
        
        # Abbreviations - space/underscore/dash separated
        r'[-_\s]bd($|\.)', r'[-_\s]it($|\.)', r'[-_\s]lt($|\.)', 
        r'[-_\s]eb($|\.)', r'[-_\s]sb($|\.)', r'[-_\s]th($|\.)',
        r'[-_\s]md($|\.)', r'[-_\s]bl($|\.)', r'[-_\s]hv($|\.)',
        r'[-_\s]el($|\.)', r'[-_\s]xb($|\.)', r'[-_\s]ub($|\.)',
        
        # LinLibertine style suffix patterns (_aBL, _RBI, etc.)
        # Match _[letter(s)][B|I|L|Z|S][letter(s)] but NOT _R or _Regular alone
        r'_[a-z]*[bil][a-z]+($|\.)',  # _aBL, _RBI, _aZL, _aSI, etc.
        r'_[a-z]+[bil]($|\.)',  # _aB, _RI, _RZ (but won't match single _R)
        r'_dr[a-z]*($|\.)',  # _DR, _DRS, _aDRS
        r'_i($|\.)',  # _I (italic)
        r'_rz[a-z]*($|\.)',  # _RZ, _RZI
        r'_rb[a-z]*($|\.)',  # _RB, _RBI
        r'_ri($|\.)',  # _RI (regular italic)
        r'_as[a-z]*($|\.)',  # _aS, _aSI, _aSZI (small caps variants)
        
        # Multi-word variants
        'el it', 'rg it', 'ex bd', 'sm caps', 'small caps',
        'all caps', 'title case', 'swash', 'ligature', 'ligatura',
        
        # Special cases
        'comp', 'cond', 'ext', 'exp', 'cram', 'breit',
        'hairline', 'poster', 'titling', 'script',
        'rounded', 'square', 'sans', 'serif',
    ]
    
    # Check for variant patterns
    for pattern in skip_patterns:
        if isinstance(pattern, str):
            if pattern in base_name:
                return False
        else:  # regex pattern
            if re.search(pattern, base_name):
                return False
    
    # Additional check: if filename contains "regular" but also has variant words after it
    if 'regular' in base_name:
        parts_after_regular = base_name.split('regular', 1)[1] if 'regular' in base_name else ''
        for pattern in skip_patterns:
            if isinstance(pattern, str) and pattern in parts_after_regular:
                return False
    
    return True

def cleanup_directory(directory):
    """Remove variant fonts and non-TTF files from directory"""
    print(f"\nCleaning {directory.name}...")
    
    # Get all font files by extension (deduplicate for case-insensitive filesystems)
    ttf_files = list(set(list(directory.glob("*.ttf")) + list(directory.glob("*.TTF"))))
    otf_files = list(set(list(directory.glob("*.otf")) + list(directory.glob("*.OTF"))))
    woff_files = list(set(list(directory.glob("*.woff")) + list(directory.glob("*.WOFF"))))
    woff2_files = list(set(list(directory.glob("*.woff2")) + list(directory.glob("*.WOFF2"))))
    
    woff_all = woff_files + woff2_files
    
    print(f"  Found {len(ttf_files)} TTF, {len(otf_files)} OTF, {len(woff_all)} WOFF files")
    
    removed_count = 0
    kept_count = 0
    
    # Step 1: Remove all WOFF/WOFF2 files (web fonts not needed for training)
    for font_file in woff_all:
        if font_file.exists():
            print(f"  Removing web font: {font_file.name}")
            font_file.unlink()
            removed_count += 1
    
    # Step 2: Remove all OTF files (we only want TTF)
    for font_file in otf_files:
        if font_file.exists():
            print(f"  Removing OTF: {font_file.name}")
            font_file.unlink()
            removed_count += 1
    
    # Step 3: Remove variant TTF files
    for font_file in ttf_files:
        if not font_file.exists():
            continue
        if not is_regular_font(font_file.name):
            print(f"  Removing variant: {font_file.name}")
            font_file.unlink()
            removed_count += 1
        else:
            kept_count += 1
    
    # Step 4: Remove duplicate TTF files (files with _1, _2 suffixes)
    # Group by base name
    remaining_ttf = list(set(list(directory.glob("*.ttf")) + list(directory.glob("*.TTF"))))
    remaining_ttf = [f for f in remaining_ttf if f.exists()]
    font_families = {}
    
    for font_file in remaining_ttf:
        base_name = get_font_base_name(font_file.name)
        if base_name not in font_families:
            font_families[base_name] = []
        font_families[base_name].append(font_file)
    
    # Keep only the first file for each family
    for base_name, files in font_families.items():
        if len(files) > 1:
            # Sort to get consistent selection (prefer shorter names without _1)
            files.sort(key=lambda f: (len(f.name), f.name))
            kept = files[0]
            for font_file in files[1:]:
                if font_file.exists():
                    print(f"  Removing duplicate: {font_file.name} (keeping {kept.name})")
                    font_file.unlink()
                    removed_count += 1
                    kept_count -= 1
    
    print(f"  ✓ Removed {removed_count} files")
    print(f"  ✓ Kept {kept_count} TTF regular fonts")
    
    return kept_count

# Clean both directories
print("="*60)
print("Font Cleanup - Keep Only TTF Regular Fonts")
print("="*60)

sans_count = cleanup_directory(SANS_SERIF_DIR)
serif_count = cleanup_directory(SERIF_DIR)

print(f"\n{'='*60}")
print("CLEANUP COMPLETE")
print(f"Sans-serif: {sans_count} TTF fonts")
print(f"Serif: {serif_count} TTF fonts")
print(f"Total regular fonts: {sans_count + serif_count}")
print(f"{'='*60}")
