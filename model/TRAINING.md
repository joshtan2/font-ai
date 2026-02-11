# FontDiffuser Training Guide

**Status**: Dataset prepared, ready for Phase 1 training  
**Last Updated**: February 10, 2026  
**Approach**: Quick test with 50 fonts per category (100 total)

## Quick Reference

```powershell
# Current working directory
cd C:\Users\Josh\Documents\Github\font-ai\model

# Virtual environment
.\..\. venv\Scripts\Activate.ps1

# Prepare dataset (COMPLETED)
python prepare_dataset.py --quick-test

# Phase 1 training (NEXT STEP)
cd C:\Users\Josh\Documents\Github\FontDiffuser
accelerate launch scripts/train.py --phase 1 --config scripts/train_phase1.yaml

# Phase 2 training (AFTER PHASE 1)
accelerate launch scripts/train.py --phase 2 --config scripts/train_phase2.yaml
```

## ✅ Completed Tasks

### 1. Environment Setup
- ✅ Python 3.10.6 virtual environment at `C:\Users\Josh\Documents\Github\font-ai\.venv`
- ✅ PyTorch 1.13.1+cu117 with CUDA 11.7
- ✅ FontDiffuser dependencies installed:
  - transformers 4.33.1
  - accelerate 0.23.0
  - diffusers 0.22.0
  - fonttools 4.61.1
  - kornia 0.8.2
  - info-nce-pytorch
  - opencv-python
- ✅ FontDiffuser cloned to `C:\Users\Josh\Documents\Github\FontDiffuser`

### 2. Project Structure
```
font-ai/
├── data_collection/           # Font downloading scripts
│   ├── download_fonts.py
│   └── cleanup_fonts.py
├── model/                     # Training & inference
│   ├── extract_glyphs.py     ✅ COMPLETED
│   ├── prepare_dataset.py    ✅ COMPLETED
│   ├── dataset/              ✅ 383 fonts extracted
│   │   ├── sans-serif/       233 fonts
│   │   └── serif/            150 fonts
│   └── training_data/        ✅ READY FOR TRAINING
│       ├── sans-serif/       50 fonts prepared
│       │   ├── ContentImage/     29 reference chars
│       │   └── TargetImage/      50 font directories
│       └── serif/            50 fonts prepared
│           ├── ContentImage/     29 reference chars
│           └── TargetImage/      50 font directories
├── fonts/                    # Downloaded TTF/OTF files
│   ├── sans-serif/          233 fonts
│   └── serif/               150 fonts
└── .venv/                   # Python environment
```

### 3. Data Pipeline ✅

#### Glyph Extraction (extract_glyphs.py)
```powershell
# Extracts all characters from TTF/OTF as 128x128 PNG images
python extract_glyphs.py --category both

# Results:
# - Sans-serif: 408 fonts extracted
# - Serif: 312 fonts extracted  
# - Total: ~65,000 character images (720 fonts × ~90 chars each)
# - Output: model/dataset/{category}/{font_name}/{char}.png
# - Lowercase files use "lower_" prefix (e.g., lower_a.png) for Windows compatibility
# - Incremental: Skips already extracted fonts (uses --overwrite to regenerate)
```

#### Dataset Preparation (prepare_dataset.py)
```powershell
# Organizes glyphs into FontDiffuser training format
python prepare_dataset.py --quick-test

# Results:
# - ContentImage/: 29 reference chars from Arial (neutral, clean reference)
# - TargetImage/: 50 fonts × ~70 chars each
# - Structure: TargetImage/{font_name}/{font_name}+{char}.png
# - Quick test: 50 fonts per category (100 total)
# - Arial is used by default for generic reference (can override with --reference-font)
```

**KEY INSIGHT - ContentImage vs TargetImage**:
- **ContentImage**: Generic reference characters (A-M, a-m, y, q, 0) from **Arial**
  - Purpose: Neutral examples showing basic character shapes
  - NOT style-specific - just clean letter forms
  - Used as INPUT during training
  
- **TargetImage**: All characters from each unique font  
  - Purpose: What the model learns to GENERATE
  - Contains the actual font styles we want to learn
  - Model learns: "Given generic Arial reference → generate this font's style"

### 3. Character Sets

**Reference Characters (29 total)** - Used as style input:
- Uppercase: `A B C D E F G H I J K L M` (13)
- Lowercase: `a b c d e f g h i j k l m` (13)
- Special: `g y q` (3 for descenders/curves)

**Target Characters (56+ total)** - What the model generates:
- Uppercase: `N O P Q R S T U V W X Y Z` (13)
- Lowercase: `n o p r s t u v w x z` (11, excludes g/y/q)
- Digits: `0 1 2 3 4 5 6 7 8 9` (10)
- Punctuation: `! @ # $ % & * ( ) , . ? ; : " - ' _ + =` (22+)

**Total**: 85+ characters per completed font

## 📋 Pending Tasks

### Task 1: Download Pre-trained Weights ⏳

FontDiffuser requires pre-trained checkpoints for Phase 2 training.

**Download from**:
- Google Drive: https://drive.google.com/drive/folders/12hfuZ9MQvXqcteNuz7JQ2B_mUcTr-5jZ
- BaiduYun: https://pan.baidu.com/s/19t1B7le8x8L2yFGaOvyyBQ (code: gexg)

**Required files**:
```
FontDiffuser/ckpt/
├── unet.pth              # U-Net weights
├── content_encoder.pth   # Content encoder
├── style_encoder.pth     # Style encoder
└── scr.pth              # Style Contrastive Regularization (needed for Phase 2)
```

**Download steps**:
```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser
mkdir ckpt
# Download files and extract to ckpt/ directory
```

### Task 2: Configure Accelerate ⏳

First-time setup for distributed training:

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser
accelerate config
```

**Recommended settings**:
- Compute environment: This machine
- Machine type: No distributed training
- GPU count: 1
- Mixed precision: fp16 (for RTX 4080)
- DeepSpeed: No

### Task 3: Create Training Configuration Files ⏳

FontDiffuser needs custom config files pointing to our dataset.

#### Phase 1 Config (train_phase1.yaml)

Create at `FontDiffuser/scripts/train_phase1.yaml`:

```yaml
# Sans-serif Phase 1 Training
model:
  unet_channels: 256
  num_res_blocks: 2
  attention_resolutions: [8, 16]

data:
  data_root: "C:/Users/Josh/Documents/Github/font-ai/model/training_data/sans-serif"
  content_image_dir: "ContentImage"
  target_image_dir: "TargetImage"
  resolution: 128
  
training:
  batch_size: 8              # Adjust based on VRAM (8-16 for RTX 4080)
  learning_rate: 1e-5
  max_train_steps: 5000      # Quick test (vs 50000 for full training)
  gradient_accumulation_steps: 1
  mixed_precision: "fp16"
  checkpointing_steps: 500
  validation_steps: 500
  
output:
  output_dir: "./output/sans-serif_phase1_quicktest"
  logging_dir: "./logs/sans-serif_phase1_quicktest"
```

**For serif fonts**: Copy and change:
- `data.data_root`: `...training_data/serif`
- `output.output_dir`: `./output/serif_phase1_quicktest`
- `output.logging_dir`: `./logs/serif_phase1_quicktest`

#### Phase 2 Config (train_phase2.yaml)

Create at `FontDiffuser/scripts/train_phase2.yaml`:

```yaml
# Sans-serif Phase 2 Training (Style Contrastive Learning)
model:
  phase1_ckpt_dir: "./output/sans-serif_phase1_quicktest"  # Phase 1 checkpoint
  scr_ckpt_path: "./ckpt/scr.pth"                          # Pre-trained SCR
  
data:
  data_root: "C:/Users/Josh/Documents/Github/font-ai/model/training_data/sans-serif"
  content_image_dir: "ContentImage"
  target_image_dir: "TargetImage"
  resolution: 128
  
training:
  batch_size: 8
  learning_rate: 5e-6        # Lower LR for fine-tuning
  max_train_steps: 2000      # Quick test (vs 20000 for full)
  gradient_accumulation_steps: 1
  mixed_precision: "fp16"
  checkpointing_steps: 200
  validation_steps: 200
  
output:
  output_dir: "./output/sans-serif_phase2_quicktest"
  logging_dir: "./logs/sans-serif_phase2_quicktest"
```

### Task 4: Phase 1 Training ⏳

Train content and style encoders + U-Net denoising model.

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser

# Sans-serif fonts (3-4 hours for 5K steps on RTX 4080)
accelerate launch scripts/train.py --phase 1 --config scripts/train_phase1.yaml

# Monitor training
tensorboard --logdir ./logs/sans-serif_phase1_quicktest
```

**Expected timeline** (quick test):
- Steps: 5,000
- Batch size: 8
- Time: ~3-4 hours on RTX 4080
- Checkpoints saved every 500 steps

**What to monitor**:
- Loss curves (should decrease steadily)
- Sample generations (quality improves over time)
- GPU utilization (~90%+)
- VRAM usage (~12-14GB with batch_size=8)

**Outputs**:
```
FontDiffuser/output/sans-serif_phase1_quicktest/
├── checkpoint-500/
├── checkpoint-1000/
├── ...
└── checkpoint-5000/
    ├── unet.pth
    ├── content_encoder.pth
    └── style_encoder.pth
```

### Task 5: Phase 2 Training ⏳

Add Style Contrastive Regularization to improve style consistency.

```powershell
# Requires: Phase 1 completed + scr.pth downloaded

# Sans-serif fonts (1-2 hours for 2K steps)
accelerate launch scripts/train.py --phase 2 --config scripts/train_phase2.yaml
```

**Expected timeline** (quick test):
- Steps: 2,000
- Time: ~1-2 hours
- Uses Phase 1 checkpoints + pre-trained SCR

**Outputs**:
```
FontDiffuser/output/sans-serif_phase2_quicktest/
└── checkpoint-2000/
    ├── unet.pth
    ├── content_encoder.pth
    ├── style_encoder.pth
    └── scr.pth
```

### Task 6: Repeat for Serif Fonts ⏳

Train separate model for serif category:

```powershell
# Phase 1 (3-4 hours)
accelerate launch scripts/train.py --phase 1 --config scripts/train_phase1_serif.yaml

# Phase 2 (1-2 hours)
accelerate launch scripts/train.py --phase 2 --config scripts/train_phase2_serif.yaml
```

**Total training time**: ~10-12 hours for both categories (quick test)

### Task 7: Build Inference Pipeline ⏳

Create `font-ai/model/inference.py` for font completion:

**Functionality**:
1. Load 29 reference character images
2. Load trained model checkpoints
3. Generate 56+ missing characters
4. Save complete font (85+ chars)

**Usage**:
```powershell
cd C:\Users\Josh\Documents\Github\font-ai\model

# Complete a font from reference characters
python inference.py \
  --reference-dir "test_reference_font" \
  --output-dir "output_completed_font" \
  --ckpt-dir "C:/Users/Josh/Documents/Github/FontDiffuser/output/sans-serif_phase2_quicktest/checkpoint-2000" \
  --category sans-serif \
  --guidance-scale 7.5 \
  --num-inference-steps 50
```

**Expected output**:
- Input: 29 reference PNGs
- Output: 85+ character PNGs in matching style
- Time: ~10 minutes per font (50 inference steps)

### Task 8: Evaluation & Scaling ⏳

After quick test completes:

**If quality is good**:
```powershell
# Scale to full dataset (383 fonts, 50K steps)
python prepare_dataset.py --category both  # No --quick-test flag
# Re-run Phase 1 & 2 with max_train_steps: 50000 and 20000
```

**If quality needs improvement**:
- Increase training steps
- Adjust guidance scale (7.5 → 8.0-10.0)
- Increase batch size (if VRAM allows)
- Add more reference characters
- Try different learning rates

## Training Timeline (Quick Test)

| Task | Time | Status |
|------|------|--------|
| Download pre-trained weights | 10 min | ⏳ Pending |
| Configure accelerate | 2 min | ⏳ Pending |
| Create config files | 5 min | ⏳ Pending |
| Phase 1 training (sans-serif) | 3-4 hours | ⏳ Pending |
| Phase 2 training (sans-serif) | 1-2 hours | ⏳ Pending |
| Phase 1 training (serif) | 3-4 hours | ⏳ Pending |
| Phase 2 training (serif) | 1-2 hours | ⏳ Pending |
| Build inference pipeline | 1 hour | ⏳ Pending |
| Test font completion | 30 min | ⏳ Pending |
| **Total** | **~12 hours** | |

## Troubleshooting

### GPU Out of Memory
```yaml
# Reduce batch size in config
training:
  batch_size: 4  # Down from 8
  gradient_accumulation_steps: 2  # Maintain effective batch size
```

### Training Too Slow
- Check GPU utilization: `nvidia-smi`
- Should be 90%+ GPU usage
- Enable mixed precision fp16
- Increase DataLoader workers

### Poor Quality Results
- Increase guidance scale in inference (7.5 → 9.0)
- Train longer (5K → 10K steps for quick test)
- Verify reference characters are high quality
- Check if font style is too unusual for 29 reference chars

### Loss Not Decreasing
- Lower learning rate (1e-5 → 5e-6)
- Check data loading (verify paths in config)
- Verify pre-trained weights loaded correctly
- Ensure ContentImage/ has all 29 reference chars

## Hardware Specs

- **GPU**: RTX 4080 (16GB VRAM)
- **CUDA**: 11.7
- **PyTorch**: 1.13.1+cu117
- **Memory**: Sufficient for batch_size=8-16
- **Storage**: ~50GB (datasets + checkpoints)

## Important Paths

```
# Project root
C:\Users\Josh\Documents\Github\font-ai

# FontDiffuser repo
C:\Users\Josh\Documents\Github\FontDiffuser

# Training data
C:\Users\Josh\Documents\Github\font-ai\model\training_data\sans-serif
C:\Users\Josh\Documents\Github\font-ai\model\training_data\serif

# Checkpoints (after training)
C:\Users\Josh\Documents\Github\FontDiffuser\output\{category}_phase{1|2}_quicktest

# Pre-trained weights
C:\Users\Josh\Documents\Github\FontDiffuser\ckpt
```

## Next Session Checklist

When resuming in a new conversation:

1. ✅ Verify virtual environment activated
2. ✅ Check dataset prepared: `model/training_data/{sans-serif|serif}/`
3. ⏳ Download pre-trained weights to `FontDiffuser/ckpt/`
4. ⏳ Run `accelerate config`
5. ⏳ Create training config YAML files
6. ⏳ Start Phase 1 training for sans-serif
7. ⏳ Monitor training progress with tensorboard
8. ⏳ After Phase 1 completes, run Phase 2
9. ⏳ Repeat for serif fonts
10. ⏳ Build inference.py script
11. ⏳ Test font completion on sample fonts

## Dataset Statistics

- **Total fonts collected**: 720 (408 sans-serif + 312 serif)
- **Total character images extracted**: ~65,000 (720 fonts × ~90 chars each)
- **Quick test dataset**: 100 fonts (50 per category)
- **Reference characters**: 29 (rendered from Arial for neutral style)
  - Uppercase A-M (13)
  - Lowercase a-m (13)
  - Special: y, q, 0 (3)
- **Target characters per font**: 56-70 (varies by font coverage)
- **Image resolution**: 128×128 grayscale PNG
- **Training data size**: ~10MB (quick test), ~200MB (full dataset)
- **ContentImage font**: Arial (Windows system font) - neutral reference
- **TargetImage fonts**: Unique serif/sans-serif fonts from DaFont

## References

- **Paper**: FontDiffuser: One-Shot Font Generation via Denoising Diffusion (AAAI 2024)
- **Code**: https://github.com/yeungchenwa/FontDiffuser
- **ArXiv**: https://arxiv.org/abs/2312.12142
- **Weights**: Google Drive / BaiduYun (see Task 1)

---

**Last Command Executed**:
```powershell
# Extracted all 720 fonts with lowercase support (lower_ prefix for Windows)
python extract_glyphs.py --category both --overwrite
# Result: 408 sans-serif + 312 serif fonts → ~65,000 character images

# Prepared PRODUCTION dataset with 200 fonts
python prepare_dataset.py --limit 100 --overwrite
# Result: 100 fonts per category (200 total)
#   - Total character images: 12,798
#   - Serif: 100 fonts with ~6,400 character images
#   - Sans-serif: 100 fonts with ~6,400 character images
#   - ContentImage: 29 Arial reference characters per category
#   - TargetImage: 100 fonts × ~64 chars each per category

# Created training scripts in FontDiffuser repository
# - train_phase_1_custom.sh: 10K steps, ~3-4 hours
# - train_phase_2_custom.sh: 3K steps, ~1-1.5 hours
```

**Current Status**: ✅ Production dataset ready (200 fonts) + Training scripts configured
- **Dataset**: 200 fonts (100 per category) with 12,798 character images
- **ContentImage**: 29 Arial reference characters (neutral style)
- **TargetImage**: 100 fonts per category with all characters
- **Training configs**: Custom scripts created for Phase 1 & 2
- **Expected training time**: ~5.5 hours total on RTX 4080

**Next Steps (IN ORDER)**:
1. ⏳ **Download scr.pth** from Google Drive/BaiduYun → place in `FontDiffuser/ckpt/`
2. ⏳ **Configure accelerate** (one-time): `accelerate config` 
3. ⏳ **Start Phase 1 training** (~3-4 hours): See TRAINING_GUIDE.md
4. ⏳ **Start Phase 2 training** (~1-1.5 hours): After Phase 1 completes
5. ⏳ **Test inference**: Generate characters from partial font

**Ready for**: Downloading pre-trained weights and starting training

**Full instructions**: See `C:\Users\Josh\Documents\Github\FontDiffuser\TRAINING_GUIDE.md`
