# FontDiffuser Training Guide

**Status**: Phase 1 complete (10K steps, sans-serif), ready for inference testing  
**Last Updated**: February 10, 2026  
**Approach**: Sans-serif only — 100 training fonts, 5 held-out test fonts

---

## User Guide — Commands to Run

Complete step-by-step commands for the full training pipeline. Run each step in order.

### Step 0: Activate Virtual Environment

```powershell
cd C:\Users\Josh\Documents\Github\font-ai
.\.venv\Scripts\Activate.ps1
```

### Step 1: Extract Glyphs from Font Files

Renders every character from downloaded TTF/OTF files as 128×128 grayscale PNGs.

```powershell
cd C:\Users\Josh\Documents\Github\font-ai\model

# Extract sans-serif glyphs (use --category both for both categories)
python extract_glyphs.py --category sans-serif

# To regenerate existing:
python extract_glyphs.py --category sans-serif --overwrite
```

Output: `model/dataset/sans-serif/{font_name}/{char}.png`

### Step 2: Prepare Training Dataset

Organizes extracted glyphs into ContentImage/ + TargetImage/ structure for FontDiffuser.

```powershell
cd C:\Users\Josh\Documents\Github\font-ai\model

# Sans-serif with all available fonts (default 7% test split)
python prepare_dataset.py --category sans-serif --overwrite

# Limit to N fonts:
python prepare_dataset.py --category sans-serif --limit 100 --overwrite

# Custom test split (10%):
python prepare_dataset.py --category sans-serif --test-split 0.10 --overwrite

# No test split (all fonts for training):
python prepare_dataset.py --category sans-serif --no-test-split --overwrite

# Generate test data only (from fonts NOT in existing training set):
python prepare_dataset.py --category sans-serif --test-only
```

Output structure:
```
model/training_data/sans-serif/train/ContentImage/   ← 29 Arial reference chars
model/training_data/sans-serif/train/TargetImage/    ← training fonts
model/test_data/sans-serif/ContentImage/             ← same Arial reference chars
model/test_data/sans-serif/TargetImage/              ← held-out test fonts
```

### Step 3: Download Pre-trained Weights

Required for initializing FontDiffuser and for Phase 2 training.

**Download from**:
- Google Drive: https://drive.google.com/drive/folders/12hfuZ9MQvXqcteNuz7JQ2B_mUcTr-5jZ
- BaiduYun: https://pan.baidu.com/s/19t1B7le8x8L2yFGaOvyyBQ (code: gexg)

Place files in:
```
FontDiffuser/ckpt/
├── unet.pth              # U-Net weights
├── content_encoder.pth   # Content encoder
├── style_encoder.pth     # Style encoder
└── scr_210000.pth        # Style Contrastive Regularization (Phase 2)
```

### Step 4: Configure Accelerate (One-Time)

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser
accelerate config
```

Settings: This machine → No distributed training → 1 GPU → fp16 → No DeepSpeed.

### Step 5: Run Phase 1 Training

Trains content encoder, style encoder, and U-Net denoiser.

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser

# Using the custom training script (recommended)
accelerate launch train.py `
    --seed=123 `
    --experience_name="FontAI_sans_serif_phase_1" `
    --data_root="../font-ai/model/training_data/sans-serif" `
    --output_dir="outputs/font-ai/sans-serif_phase1" `
    --report_to="tensorboard" `
    --resolution=96 `
    --style_image_size=96 `
    --content_image_size=96 `
    --content_encoder_downsample_size=3 `
    --channel_attn=True `
    --content_start_channel=64 `
    --style_start_channel=64 `
    --train_batch_size=8 `
    --perceptual_coefficient=0.01 `
    --offset_coefficient=0.5 `
    --max_train_steps=10000 `
    --ckpt_interval=2000 `
    --gradient_accumulation_steps=1 `
    --log_interval=50 `
    --learning_rate=1e-4 `
    --lr_scheduler="linear" `
    --lr_warmup_steps=1000 `
    --drop_prob=0.1 `
    --mixed_precision="fp16"

# Or via bash script (Git Bash / WSL):
bash scripts/train_phase_1_custom.sh
```

**Key parameters** (do NOT change `resolution` — see Known Issues):
| Parameter | Value | Notes |
|-----------|-------|-------|
| `resolution` | **96** | MUST be 96, not 128 — architecture hardcoded |
| `max_train_steps` | 10000 | 5K–10K is good for 100 fonts |
| `train_batch_size` | 8 | Uses ~12GB VRAM |
| `learning_rate` | 1e-4 | With linear scheduler + 1K warmup |
| `ckpt_interval` | 2000 | Saves every 2K steps |

**Training performance** (RTX 4080):
- Speed: ~2.4 iterations/second
- Time: ~70 minutes for 10K steps
- Loss: starts ~1.9, drops to ~0.03 by 10K steps
- VRAM: ~12–14GB

**Outputs**:
```
FontDiffuser/outputs/font-ai/sans-serif_phase1/
├── global_step_2000/
├── global_step_4000/
├── global_step_6000/
├── global_step_8000/
└── global_step_10000/
    ├── unet.pth
    ├── content_encoder.pth
    ├── style_encoder.pth
    └── total_model.pth
```

### Step 6: Run Phase 2 Training (Optional)

Adds Style Contrastive Regularization for better style consistency.

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser

accelerate launch train.py `
    --seed=123 `
    --phase=2 `
    --experience_name="FontAI_sans_serif_phase_2" `
    --data_root="../font-ai/model/training_data/sans-serif" `
    --output_dir="outputs/font-ai/sans-serif_phase2" `
    --phase1_ckpt_dir="outputs/font-ai/sans-serif_phase1/global_step_10000" `
    --scr_ckpt_path="./ckpt/scr_210000.pth" `
    --resolution=96 `
    --style_image_size=96 `
    --content_image_size=96 `
    --content_encoder_downsample_size=3 `
    --train_batch_size=8 `
    --max_train_steps=3000 `
    --ckpt_interval=1000 `
    --learning_rate=5e-6 `
    --mixed_precision="fp16"
```

- Requires: Phase 1 checkpoint + `scr_210000.pth`
- Time: ~25 minutes for 3K steps

### Step 7: Run Inference (Sampling)

Generate characters using FontDiffuser's built-in `sample.py`:

```powershell
cd C:\Users\Josh\Documents\Github\FontDiffuser

python sample.py `
    --ckpt_dir="outputs/font-ai/sans-serif_phase1/global_step_10000" `
    --content_image_path="../font-ai/model/test_data/sans-serif/ContentImage/A.png" `
    --style_image_path="../font-ai/model/test_data/sans-serif/TargetImage/Roboto-Regular/Roboto-Regular+A.png" `
    --save_image_dir="./sample_output" `
    --resolution=96 `
    --style_image_size=96 `
    --content_image_size=96 `
    --content_encoder_downsample_size=3 `
    --num_inference_steps=50 `
    --guidance_scale=7.5 `
    --mixed_precision="fp16"
```

---

## ✅ Completed Tasks

### 1. Environment Setup ✅
- Python 3.10.6 virtual environment at `font-ai/.venv`
- PyTorch 1.13.1+cu117 with CUDA 11.7
- FontDiffuser dependencies: transformers 4.33.1, accelerate 0.23.0, diffusers 0.22.0, fonttools, kornia, info-nce-pytorch, opencv-python
- FontDiffuser cloned to `C:\Users\Josh\Documents\Github\FontDiffuser`

### 2. Data Pipeline ✅

#### Glyph Extraction (`extract_glyphs.py`)
- Extracts characters from TTF/OTF as 128×128 grayscale PNGs
- Sans-serif: 408 fonts extracted, Serif: 312 fonts extracted
- Total: ~65,000 character images (720 fonts × ~90 chars each)
- Lowercase files use `lower_` prefix (e.g., `lower_a.png`) for Windows compatibility

#### Dataset Preparation (`prepare_dataset.py`)
- Organizes glyphs into FontDiffuser training format
- Supports train/test splitting (`--test-split 0.07` default)
- `--test-only` flag generates test data from untrained fonts
- `--seed 42` for reproducible splits
- Outputs to `training_data/{category}/train/` subfolder (required by FontDiffuser's dataset loader)

**KEY INSIGHT — ContentImage vs TargetImage**:
- **ContentImage**: 29 generic reference characters from **Arial** (neutral letter forms, used as INPUT)
- **TargetImage**: All characters from each unique font (what the model learns to GENERATE)
- Model learns: "Given generic Arial reference → generate this font's style"

### 3. Pre-trained Weights Downloaded ✅

```
FontDiffuser/ckpt/
├── unet.pth
├── content_encoder.pth
├── style_encoder.pth
└── scr_210000.pth
```

### 4. Accelerate Configured ✅

Single GPU, fp16 mixed precision, no distributed training.

### 5. Phase 1 Training Complete ✅

**Training run**: 10,000 steps on 100 sans-serif fonts
- Speed: ~2.4 it/s on RTX 4080
- Loss: 1.9 → 0.03
- Checkpoints saved at steps 2000, 4000, 6000, 8000, 10000
- Output: `FontDiffuser/outputs/font-ai/sans-serif_phase1/`

### 6. Test Data Created ✅

5 held-out fonts (never used in training) for evaluation:
- Roboto-Regular, Impact, Gidole-Regular, YanoneKaffeesatz-Regular, LinBiolinum_R
- 90 characters each
- Location: `model/test_data/sans-serif/{ContentImage,TargetImage}`
- Created via `model/setup_test_data.py`

## 📋 Pending Tasks

### Phase 2 Training ⏳
- Run Phase 2 with SCR for improved style consistency (see Step 6 above)

### Inference Testing ⏳
- Test sampling with FontDiffuser's `sample.py` on held-out test fonts
- Evaluate quality across checkpoints (2K, 4K, 6K, 8K, 10K)

### Build Custom Inference Pipeline ⏳
- Create `font-ai/model/inference.py` for batch font completion
- Input: few reference character images
- Output: complete font (85+ characters)

### Serif Training ⏳
- Repeat pipeline for serif fonts (312 available)

### Evaluation & Scaling ⏳
- If quality is good: scale to full dataset (408 sans-serif fonts, 50K steps)
- If quality needs work: adjust guidance scale, increase steps, tune learning rate

## Project Structure

```
font-ai/
├── model/
│   ├── extract_glyphs.py         ✅ Glyph extraction
│   ├── prepare_dataset.py        ✅ Dataset preparation (with test split)
│   ├── setup_test_data.py        ✅ Test data creation script
│   ├── dataset/                  ✅ 408 sans-serif + 312 serif fonts extracted
│   │   ├── sans-serif/           408 fonts
│   │   └── serif/                312 fonts (150 usable)
│   ├── training_data/            ✅ Phase 1 training data
│   │   └── sans-serif/
│   │       └── train/
│   │           ├── ContentImage/     29 Arial reference chars
│   │           └── TargetImage/      100 font directories
│   └── test_data/                ✅ Held-out evaluation data
│       └── sans-serif/
│           ├── ContentImage/     29 Arial reference chars
│           └── TargetImage/      5 untrained fonts × 90 chars
├── fonts/                        Downloaded TTF/OTF files
│   ├── sans-serif/
│   └── serif/
└── .venv/                        Python environment

FontDiffuser/
├── train.py                      Main training script
├── sample.py                     Inference/sampling script
├── ckpt/                         ✅ Pre-trained weights
│   ├── unet.pth
│   ├── content_encoder.pth
│   ├── style_encoder.pth
│   └── scr_210000.pth
├── scripts/
│   └── train_phase_1_custom.sh   ✅ Custom Phase 1 training script
└── outputs/font-ai/
    └── sans-serif_phase1/        ✅ Phase 1 checkpoints
        ├── global_step_2000/
        ├── global_step_4000/
        ├── global_step_6000/
        ├── global_step_8000/
        └── global_step_10000/
```

## Character Sets

**Reference Characters (29 total)** — used as ContentImage / style input:
- Uppercase: `A B C D E F G H I J K L M` (13)
- Lowercase: `a b c d e f g h i j k l m` (13)
- Special: `g y q` (3 for descenders/curves)

**Target Characters (56+ total)** — what the model generates:
- Uppercase: `N O P Q R S T U V W X Y Z` (13)
- Lowercase: `n o p r s t u v w x z` (11, excludes g/y/q)
- Digits: `0 1 2 3 4 5 6 7 8 9` (10)
- Punctuation: `! @ # $ % & * ( ) , . ? ; : " - ' _ + =` (22+)

**Total**: 85+ characters per completed font

## Known Issues & Fixes

### Resolution MUST Be 96 (Not 128)

**Symptom**: `RuntimeError: Expected weight to be a vector of size equal to the number of channels in input, but got weight of shape [128] and input of shape [8, 256, 16, 16]`

**Root cause**: FontDiffuser's content encoder architecture is hardcoded. At resolution=128, it creates 5 downsampling blocks producing 256-channel features, but the UNet's `OffsetRefStrucInter` GroupNorm layers expect 128 channels (what resolution=96 produces with 3 blocks).

**Fix**: Always use `--resolution=96 --style_image_size=96 --content_image_size=96`. Input images (128×128 PNGs) are resized at load time by the transforms — no need to change the PNGs.

### Font Names with Dots Break Dataset Loader

**Symptom**: `ValueError: not enough values to unpack (expected 2, got 1)` in `font_dataset.py`

**Root cause**: Font names like "EA Sports Covers SC 1.5" contain dots. The original code used `.split('.')[0]` to strip the file extension, which truncated the name and removed the `+` separator.

**Fix**: Changed `FontDiffuser/dataset/font_dataset.py` line 50 from:
```python
target_image_name.split('.')[0]
```
to:
```python
os.path.splitext(target_image_name)[0]
```

### FontDiffuser Dataset Loader Path Convention

The `FontDataset` class in `font_dataset.py` automatically appends `{self.phase}/` (default: `train/`) to the `data_root` argument. So `--data_root` should point to `training_data/sans-serif` (NOT `training_data/sans-serif/train`).

## Troubleshooting

### GPU Out of Memory
- Reduce `--train_batch_size` from 8 to 4
- Increase `--gradient_accumulation_steps` to 2 to maintain effective batch size

### Training Too Slow
- Check GPU utilization: `nvidia-smi` (should be 90%+)
- Ensure `--mixed_precision="fp16"` is set

### Poor Quality Results
- Increase guidance scale in inference (7.5 → 9.0)
- Train longer (5K → 10K steps)
- Try Phase 2 training for better style consistency
- Verify reference characters are high quality

### Loss Not Decreasing
- Lower learning rate (1e-4 → 5e-5)
- Check data loading (verify paths)
- Verify pre-trained weights loaded correctly

## Hardware Specs

- **GPU**: RTX 4080 (16GB VRAM)
- **CUDA**: 11.7
- **PyTorch**: 1.13.1+cu117
- **Batch size**: 8 uses ~12–14GB VRAM
- **Storage**: ~50GB (datasets + checkpoints)

## Important Paths

```
# Project root
C:\Users\Josh\Documents\Github\font-ai

# FontDiffuser repo
C:\Users\Josh\Documents\Github\FontDiffuser

# Training data (FontDiffuser reads from train/ subfolder automatically)
C:\Users\Josh\Documents\Github\font-ai\model\training_data\sans-serif

# Test data (held-out fonts)
C:\Users\Josh\Documents\Github\font-ai\model\test_data\sans-serif

# Phase 1 checkpoints
C:\Users\Josh\Documents\Github\FontDiffuser\outputs\font-ai\sans-serif_phase1

# Pre-trained weights
C:\Users\Josh\Documents\Github\FontDiffuser\ckpt
```

## Dataset Statistics

- **Total fonts collected**: 720 (408 sans-serif + 312 serif)
- **Total character images extracted**: ~65,000 (720 fonts × ~90 chars each)
- **Training dataset**: 100 sans-serif fonts (~6,400 character images)
- **Test dataset**: 5 sans-serif fonts (Roboto, Impact, Gidole, YanoneKaffeesatz, LinBiolinum) × 90 chars each
- **Reference characters**: 29 (rendered from Arial for neutral style)
- **Target characters per font**: 56–70 (varies by font coverage)
- **Image resolution**: 128×128 grayscale PNG (resized to 96×96 during training)
- **ContentImage font**: Arial (Windows system font) — neutral reference
- **TargetImage fonts**: Unique sans-serif fonts from DaFont

## References

- **Paper**: FontDiffuser: One-Shot Font Generation via Denoising Diffusion (AAAI 2024)
- **Code**: https://github.com/yeungchenwa/FontDiffuser
- **ArXiv**: https://arxiv.org/abs/2312.12142
- **Weights**: Google Drive / BaiduYun (see Step 3)

---

**Current Status**: ✅ Phase 1 training complete (10K steps, 100 sans-serif fonts)

**Next Steps (IN ORDER)**:
1. ⏳ **Test inference** with `sample.py` on held-out test fonts
2. ⏳ **Phase 2 training** with SCR (~25 min)
3. ⏳ **Build custom inference pipeline** (`model/inference.py`) for batch font completion
4. ⏳ **Evaluate** across checkpoints and scale if quality is good
