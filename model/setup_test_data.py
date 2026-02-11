"""Quick script to set up test data from untrained fonts."""
import shutil
from pathlib import Path

base = Path(__file__).parent
test_dir = base / "test_data" / "sans-serif"
dataset_dir = base / "dataset" / "sans-serif"
train_content = base / "training_data" / "sans-serif" / "train" / "ContentImage"

# Test fonts (never trained on, full 90-char coverage)
test_fonts = [
    "Roboto-Regular",
    "Impact",
    "Gidole-Regular",
    "YanoneKaffeesatz-Regular",
    "LinBiolinum_R",
]

# Create test ContentImage (copy from training)
test_content = test_dir / "ContentImage"
if test_content.exists():
    shutil.rmtree(test_content)
shutil.copytree(train_content, test_content)
content_count = len(list(test_content.glob("*.png")))
print(f"ContentImage: {content_count} files")

# Create test TargetImage with FontDiffuser naming
test_target = test_dir / "TargetImage"
test_target.mkdir(parents=True, exist_ok=True)

for font_name in test_fonts:
    src = dataset_dir / font_name
    if not src.exists():
        print(f"WARNING: {font_name} not found in dataset, skipping")
        continue
    dst = test_target / font_name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    count = 0
    for f in src.glob("*.png"):
        char = f.stem
        shutil.copy2(f, dst / f"{font_name}+{char}.png")
        count += 1
    print(f"  {font_name}: {count} character images")

print(f"\nTest data ready at: {test_dir.resolve()}")
print(f"Test fonts: {len(test_fonts)}")
