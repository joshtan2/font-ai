"""Generate reference font content images for ALL characters needed by FontDiffuser training."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import string

# Load repo-level config (reads ../.env if present)
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import REFERENCE_FONT, FONT_CATEGORY

IMG_SIZE = 128
BG = 255
FG = 0

font_path = REFERENCE_FONT
out_dir = Path(__file__).parent / "training_data" / FONT_CATEGORY / "train" / "ContentImage"
out_dir.mkdir(parents=True, exist_ok=True)

# Build list of (character, filename) pairs
all_chars = []

# Uppercase A-Z
for c in string.ascii_uppercase:
    all_chars.append((c, f"{c}.png"))

# Lowercase a-z (with lower_ prefix for Windows case-insensitivity)
for c in string.ascii_lowercase:
    all_chars.append((c, f"lower_{c}.png"))

# Digits 0-9
for c in string.digits:
    all_chars.append((c, f"{c}.png"))

# Special characters (use U+XXXX format matching extract_glyphs.py)
specials = "!@#$%&*()+-=[]{},.?;:'\"/\\|<>"
for c in specials:
    cp = f"U+{ord(c):04X}"
    all_chars.append((c, f"{cp}.png"))

generated = 0
skipped = 0

for ch, fname in all_chars:
    fpath = out_dir / fname
    if fpath.exists():
        skipped += 1
        continue
    
    font_size = int(IMG_SIZE * 0.7)
    font = ImageFont.truetype(font_path, font_size)
    img = Image.new("L", (IMG_SIZE, IMG_SIZE), BG)
    draw = ImageDraw.Draw(img)
    bbox = font.getbbox(ch)
    if bbox:
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = (IMG_SIZE - tw) // 2 - bbox[0]
        y = (IMG_SIZE - th) // 2 - bbox[1]
        draw.text((x, y), ch, fill=FG, font=font)
    img.save(str(fpath))
    generated += 1

print(f"Generated {generated} content images, {skipped} already existed")
print(f"Total files: {len(list(out_dir.glob('*.png')))}")
