# Font Generation Model

FontDiffuser-based model for font completion. Given a subset of characters, generates the remaining alphabet, numbers, and punctuation in the same style.

## Overview

This pipeline uses [FontDiffuser](https://github.com/yeungchenwa/FontDiffuser) to perform few-shot font generation:
- **Input**: 29 reference characters (A-M, a-m, g, y, q)
- **Output**: Remaining 50+ characters (N-Z, n-z, 0-9, punctuation)

## Pipeline Steps

1. **Glyph Extraction** - Extract character images from TTF/OTF fonts
2. **Dataset Preparation** - Organize data for FontDiffuser training
3. **Phase 1 Training** - Train diffusion model with content/style encoders
4. **Phase 2 Training** - Add style contrastive learning
5. **Inference** - Generate complete fonts from partial character sets

## Scripts

### `extract_glyphs.py`
Extracts individual character glyphs from font files as 128x128 grayscale images.

```powershell
# Extract all fonts (skips already extracted fonts by default)
python extract_glyphs.py

# Extract only sans-serif (for testing with limit)
python extract_glyphs.py --category sans-serif --limit 10

# Force overwrite all existing extractions
python extract_glyphs.py --overwrite

# Custom output directory and image size
python extract_glyphs.py --output ./my_dataset --size 256
```

**Note:** By default, the script skips fonts that have already been extracted (checks if output directory exists with 20+ character images). Use `--overwrite` to regenerate all fonts from scratch.

## Character Sets

**Reference Characters (29):**
- Uppercase: A-M
- Lowercase: a-m, g, y, q
- Rationale: Covers curves, descenders, bowls, vertical/diagonal strokes

**Target Characters (50+):**
- Uppercase: N-Z
- Lowercase: n-z (excluding g, y, q)
- Numbers: 0-9
- Punctuation: !@#$%&*()+-=[]{},.?;:'"<>/\|

## Directory Structure

```
model/
├── extract_glyphs.py          # Glyph extraction script
├── prepare_dataset.py         # (TODO) Format data for FontDiffuser
├── train_phase1.sh            # (TODO) Phase 1 training config
├── train_phase2.sh            # (TODO) Phase 2 training config
├── inference.py               # (TODO) Font completion script
├── dataset/                   # Extracted glyph images
│   ├── sans-serif/
│   │   ├── Font1/
│   │   │   ├── A.png
│   │   │   ├── B.png
│   │   │   └── ...
│   │   └── Font2/
│   └── serif/
└── checkpoints/               # Trained model weights
    ├── sans-serif/
    └── serif/
```

## Requirements

- Python 3.9+
- PyTorch 1.13.1+cu117
- FontDiffuser dependencies
- Pillow (PIL)
- fontTools

## Setup

1. Install dependencies:
```powershell
pip install torch==1.13.1+cu117 torchvision==0.14.1+cu117 --extra-index-url https://download.pytorch.org/whl/cu117
pip install pillow fonttools diffusers accelerate tqdm
```

2. Download FontDiffuser pre-trained weights (see instructions below)

## Training

Training is split into two phases:
- **Phase 1**: ~50,000 steps, 2-3 days on RTX 4080
- **Phase 2**: ~20,000 steps, 1-2 days on RTX 4080

Separate models trained for serif and sans-serif fonts.

## GPU Requirements

- **Recommended**: RTX 4080 (16GB VRAM)
- **Minimum**: RTX 3080 (12GB VRAM)
- **Batch size**: 8-16 depending on VRAM
