# FontDiffuser Training Guide

**Status**: Ready for Phase 1 v3 training (50K steps, 1081 sans-serif fonts, 81 test fonts)  
**Last Updated**: February 10, 2026  
**Approach**: Sans-serif only — 1081 training fonts, 81 held-out test fonts (7% split, seed=42)

---

## User Guide — Commands to Run

Complete step-by-step commands for the full training pipeline. Run each step in order.

### Step 0: Virtual Environment

The VS Code workspace is configured to **auto-activate** the venv in every new terminal (via `.vscode/settings.json`). You should see `(.venv)` in your prompt automatically.

If you need to activate manually:
```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1
```

> **Note**: All commands below include venv activation so they're fully self-contained — you can copy-paste any single block and it will work regardless of your current terminal state.

### Step 1: Extract Glyphs from Font Files

Renders every character from downloaded TTF/OTF files as 128×128 grayscale PNGs.

```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python extract_glyphs.py --category sans-serif
```

To regenerate existing:
```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python extract_glyphs.py --category sans-serif --overwrite
```

Output: `model/dataset/sans-serif/{font_name}/{char}.png` (855 sans-serif fonts extracted)

### Step 2: Prepare Training Dataset

Organizes extracted glyphs into ContentImage/ + TargetImage/ structure for FontDiffuser.

```powershell
# Sans-serif with all available fonts (default 7% test split, seed=42)
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python prepare_dataset.py --category sans-serif --overwrite
```

```powershell
# Limit to N fonts:
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python prepare_dataset.py --category sans-serif --limit 100 --overwrite
```

```powershell
# Custom test split (10%):
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python prepare_dataset.py --category sans-serif --test-split 0.10 --overwrite
```

```powershell
# No test split (all fonts for training):
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python prepare_dataset.py --category sans-serif --no-test-split --overwrite
```

```powershell
# Generate test data only (from fonts NOT in existing training set):
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python prepare_dataset.py --category sans-serif --test-only
```

Output structure:
```
model/training_data/sans-serif/train/ContentImage/   ← ~90 Arial chars (all chars found in TargetImage)
model/training_data/sans-serif/train/TargetImage/    ← 1081 training fonts
model/test_data/sans-serif/ContentImage/             ← same Arial chars
model/test_data/sans-serif/TargetImage/              ← 81 held-out test fonts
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
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\FontDiffuser; accelerate config
```

Settings: This machine → No distributed training → 1 GPU → fp16 → No DeepSpeed.

### Step 5: Run Phase 1 Training

Trains content encoder, style encoder, and U-Net denoiser.

```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\FontDiffuser; accelerate launch train.py `
    --seed=123 `
    --experience_name="FontAI_sans_serif_phase_1_v3" `
    --data_root="../font-ai/model/training_data/sans-serif" `
    --output_dir="outputs/font-ai/sans-serif_phase1_v3" `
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
    --max_train_steps=50000 `
    --ckpt_interval=5000 `
    --gradient_accumulation_steps=1 `
    --log_interval=50 `
    --learning_rate=1e-4 `
    --lr_scheduler="linear" `
    --lr_warmup_steps=1000 `
    --drop_prob=0.1 `
    --mixed_precision="fp16"
```

**Key parameters** (do NOT change `resolution` — see Known Issues):
| Parameter | Value | Notes |
|-----------|-------|-------|
| `resolution` | **96** | MUST be 96, not 128 — architecture hardcoded |
| `max_train_steps` | 50000 | ~46 steps/font for 1081 fonts |
| `train_batch_size` | 8 | Uses ~12GB VRAM |
| `learning_rate` | 1e-4 | With linear scheduler + 1K warmup |
| `ckpt_interval` | 5000 | Saves every 5K steps (test quality at each) |
| `report_to` | tensorboard | Logs to TensorBoard (see Step 5b) |

### Step 5b: Monitor Training with TensorBoard

```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; tensorboard --logdir C:\Users\Josh\Documents\Github\FontDiffuser\outputs\font-ai --port 6007
```

Open http://localhost:6007 in your browser to view loss curves and training metrics.

**Training performance** (RTX 4080, 1081 fonts):
- Speed: ~1.9–2.0 iterations/second
- Time: ~7 hours for 50K steps
- VRAM: ~12–14GB
- Checkpoints every 5K steps — run `evaluate_checkpoints.py` to find the best one

**Outputs**:
```
FontDiffuser/outputs/font-ai/sans-serif_phase1_v3/
├── global_step_5000/
├── global_step_10000/
├── global_step_15000/
├── global_step_20000/
├── global_step_25000/
├── global_step_30000/
├── global_step_35000/
├── global_step_40000/
├── global_step_45000/
└── global_step_50000/
    ├── unet.pth
    ├── content_encoder.pth
    ├── style_encoder.pth
    └── total_model.pth
```

### Step 6: Run Phase 2 Training (Optional)

Adds Style Contrastive Regularization for better style consistency.

```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\FontDiffuser; accelerate launch train.py `
    --seed=123 `
    --phase=2 `
    --experience_name="FontAI_sans_serif_phase_2" `
    --data_root="../font-ai/model/training_data/sans-serif" `
    --output_dir="outputs/font-ai/sans-serif_phase2" `
    --phase1_ckpt_dir="outputs/font-ai/sans-serif_phase1_v3/global_step_50000" `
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
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\FontDiffuser; python sample.py `
    --ckpt_dir="outputs/font-ai/sans-serif_phase1_v3/global_step_50000" `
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

Batch inference test across multiple fonts:
```powershell
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python run_inference_test.py
```

### Step 5c: Evaluate Checkpoints (Find the Best One)

After training completes, run the evaluation script to compare all checkpoints using SSIM and L1 metrics against ground truth test fonts:

```powershell
# Evaluate all checkpoints (10 test fonts, ~5 min per checkpoint)
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python evaluate_checkpoints.py
```

```powershell
# Evaluate specific checkpoints only
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python evaluate_checkpoints.py --steps 20000 30000 40000 50000
```

```powershell
# Use more test fonts for a more thorough evaluation (slower)
& C:\Users\Josh\Documents\Github\font-ai\.venv\Scripts\Activate.ps1; cd C:\Users\Josh\Documents\Github\font-ai\model; python evaluate_checkpoints.py --max-fonts 0
```

Outputs a comparison table with ★ marking the best checkpoint:
```
    Step |       SSIM ↑ |         L1 ↓ |        MSE ↓ |  Samples |   Time
   10000 | 0.6234±0.082 | 32.15±12.3   |  1842.3±1205 |      150 |   312s
   20000 | 0.7102±0.065 | 25.41±10.1   |  1203.1±890  |      150 |   315s  ★
   30000 | 0.7089±0.071 | 25.88±11.2   |  1245.6±920  |      150 |   310s
```

Results saved to `model/eval_results/checkpoint_scores.csv`. Use the best checkpoint for Phase 2 training.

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
- Sans-serif: **855 fonts** extracted, Serif: 312 fonts extracted
- Total: ~105,000 character images (1167 fonts × ~90 chars each)
- Lowercase files use `lower_` prefix (e.g., `lower_a.png`) for Windows compatibility

#### Dataset Preparation (`prepare_dataset.py`)
- Organizes glyphs into FontDiffuser training format
- Supports train/test splitting (`--test-split 0.07` default, `--seed 42`)
- `--test-only` flag generates test data from untrained fonts
- ContentImage now renders **ALL ~90 characters** found in TargetImage (not just 29 reference chars)
- Scans TargetImage directory to discover all unique character stems
- Outputs to `training_data/{category}/train/` subfolder (required by FontDiffuser's dataset loader)

**KEY INSIGHT — ContentImage vs TargetImage**:
- **ContentImage**: ~90 characters from **Arial** (neutral letter forms, one per unique character in TargetImage)
- **TargetImage**: All characters from each unique font (what the model learns to GENERATE)
- Model learns: "Given generic Arial reference → generate this font's style"
- **CRITICAL**: FontDiffuser requires a ContentImage for EVERY character that appears in TargetImage. Missing ContentImages cause `FileNotFoundError` during training.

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

### 5. Phase 1 Training ✅

**Training v1**: 10,000 steps on 100 sans-serif fonts (29 ContentImage chars — incomplete)
- Speed: ~2.4 it/s on RTX 4080
- Loss: 1.9 → 0.03
- Checkpoints: 2000, 4000, 6000 (8K/10K lost)
- Results: poor quality — insufficient fonts and missing ContentImage chars

**Training v2**: 6,000 steps on **796 sans-serif fonts** (90 ContentImage chars — complete)
- Speed: ~1.95 it/s on RTX 4080
- ContentImage bug fixed: now renders all ~90 characters
- Output: `FontDiffuser/outputs/font-ai/sans-serif_phase1_v2/`

### 6. Test Data Created ✅

59 held-out fonts (7% split, seed=42, never used in training) for evaluation:
- Location: `model/test_data/sans-serif/{ContentImage,TargetImage}`
- Created via `prepare_dataset.py --test-only`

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
│   ├── run_inference_test.py     ✅ Batch inference testing
│   ├── setup_test_data.py        ✅ Test data creation script
│   ├── dataset/                  ✅ 855 sans-serif + 312 serif fonts extracted
│   │   ├── sans-serif/           855 fonts
│   │   └── serif/                312 fonts (150 usable)
│   ├── training_data/            ✅ Phase 1 training data
│   │   └── sans-serif/
│   │       └── train/
│   │           ├── ContentImage/     ~90 Arial chars (all target chars)
│   │           └── TargetImage/      796 font directories
│   └── test_data/                ✅ Held-out evaluation data
│       └── sans-serif/
│           ├── ContentImage/     ~90 Arial chars
│           └── TargetImage/      59 untrained fonts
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

**ContentImage (~90 characters)** — rendered from Arial, one per unique character in TargetImage:
- The `prepare_dataset.py` script scans TargetImage for all unique character stems and renders
  the matching Arial glyph for each. This ensures every character the model sees in TargetImage
  has a corresponding ContentImage input.
- Uppercase: `A–Z` (26), Lowercase: `a–z` (26), Digits: `0–9` (10)
- Punctuation and symbols: `! @ # $ % & * ( ) , . ? ; : " - ' _ + =` etc.

**TargetImage (~90 characters per font)** — what the model learns to generate:
- All renderable characters from each font file
- Varies by font coverage (some fonts lack certain punctuation)

**Total**: ~90 characters per completed font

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

- **Total fonts collected**: 1167 (855 sans-serif + 312 serif)
- **Total character images extracted**: ~105,000 (1167 fonts × ~90 chars each)
- **Training dataset**: 796 sans-serif fonts (~71,600 character images)
- **Test dataset**: 59 sans-serif fonts (7% split, seed=42)
- **ContentImage characters**: ~90 (all unique characters found in TargetImage, rendered from Arial)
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

**Current Status**: ✅ Phase 1 v2 training (6K steps, 796 sans-serif fonts, 90 ContentImage chars)

**Next Steps (IN ORDER)**:
1. ⏳ **Test inference** with v2 checkpoints on 59 held-out test fonts
2. ⏳ **Phase 2 training** with SCR (~25 min)
3. ⏳ **Build custom inference pipeline** (`model/inference.py`) for batch font completion
4. ⏳ **Evaluate** across checkpoints and scale if quality is good
