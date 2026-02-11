# font-ai

**Few-Shot Font Completion using FontDiffuser**

AI-powered font generation system that learns to complete partial fonts. Given a subset of characters (A-M, a-m, g, y, q), the model generates the remaining characters (N-Z, n-z, 0-9, punctuation) in the same style using diffusion models.

## Features

### Font Collection
- 🤖 Automated scraping of DaFont category pages
- 📦 Downloads and extracts font files (TTF, OTF)
- 📊 Progress tracking with resume capability
- 🗂️ Organized folder structure (1,000 serif + 1,000 sans-serif fonts)

### Font Generation
- 🎨 **Few-shot learning**: Generate full font from 29 reference characters
- 🔥 **State-of-the-art**: Uses FontDiffuser (AAAI 2024) diffusion model
- ⚡ **GPU-accelerated**: Optimized for RTX 4080 (16GB VRAM)
- 🎯 **High quality**: Maintains style consistency across generated characters
- 📝 Generates 85+ characters per font (uppercase, lowercase, digits, punctuation)

## Setup

### Prerequisites
- Python 3.9-3.10
- NVIDIA GPU with 12GB+ VRAM (RTX 3080/4070/4080 recommended)
- CUDA 11.7
- Windows/Linux

### 1. Font Collection Environment

```powershell
# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install font downloading dependencies
pip install -r requirements.txt
```

### 2. Download Fonts

```powershell
# Download sans-serif fonts (target: 1,000)
python download_fonts.py sans-serif

# Download serif fonts (target: 1,000)
python download_fonts.py serif

# Clean up variants (keep only regular fonts)
python cleanup_fonts.py
```

### 3. FontDiffuser Environment

```powershell
# Clone FontDiffuser (in parent directory)
cd ..\
git clone https://github.com/yeungchenwa/FontDiffuser.git
cd font-ai

# Install PyTorch with CUDA 11.7
pip install torch==1.13.1+cu117 torchvision==0.14.1+cu117 torchaudio==0.13.1 --extra-index-url https://download.pytorch.org/whl/cu117

# Install FontDiffuser dependencies
pip install transformers==4.33.1 accelerate==0.23.0 diffusers==0.22.0 pyyaml opencv-python info-nce-pytorch kornia fonttools
```

### 4. Download Pre-trained Weights

Download FontDiffuser checkpoints from:
- [Google Drive](https://drive.google.com/drive/folders/12hfuZ9MQvXqcteNuz7JQ2B_mUcTr-5jZ)
- [BaiduYun](https://pan.baidu.com/s/19t1B7le8x8L2yFGaOvyyBQ) (code: gexg)

Extract to `C:\Users\Josh\Documents\Github\FontDiffuser\ckpt\`:
```
FontDiffuser/
└── ckpt/
    ├── unet.pth
    ├── content_encoder.pth
    ├── style_encoder.pth
    └── scr.pth
```

## Usage

### Phase 1: Data Collection

Download fonts from DaFont:

```powershell
cd data_collection

# Download sans-serif fonts starting from page 1
python download_fonts.py sans-serif

# Download serif fonts starting from page 5
python download_fonts.py serif --start 5

# Clean up variant fonts (keep regular only)
python cleanup_fonts.py
```

### Phase 2: Model Training

#### Step 1: Extract Character Glyphs

Extract all characters from TTF/OTF fonts as 128x128 images:

```powershell
cd model

# Test with 5 fonts first
python extract_glyphs.py --category sans-serif --limit 5

# Extract all fonts (skips already extracted fonts)
python extract_glyphs.py --category both

# Force regenerate all fonts (overwrites existing)
python extract_glyphs.py --category both --overwrite
```

**Important:** The script automatically skips fonts that have already been extracted. This allows you to add new fonts to your collection and only extract the new ones. Use `--overwrite` flag only if you need to regenerate everything from scratch.

Output: `dataset/{serif|sans-serif}/{font_name}/{character}.png`

#### Step 2: Prepare Training Data

Organize extracted glyphs into FontDiffuser's expected format:

```powershell
# Quick test with 50 fonts per category
python prepare_dataset.py --quick-test

# Test with specific number
python prepare_dataset.py --limit 10

# Prepare all fonts
python prepare_dataset.py --category both
```

Output structure:
```
training_data/
├── sans-serif/
│   ├── ContentImage/          # 29 reference chars (A-M, a-m, g, y, q)
│   │   ├── A.png
│   │   ├── B.png
│   │   └── ...
│   └── TargetImage/           # All chars per font
│       ├── font_001/
│       │   ├── font_001+A.png
│       │   ├── font_001+B.png
│       │   └── ...
│       └── ...
└── serif/
    └── (same structure)
```

### Phase 2: Model Training
# Step 3: Train the Model

**See [model/TRAINING.md](model/TRAINING.md) for detailed training instructions.**

Quick reference:

```powershell
# Download pre-trained weights first (see TRAINING.md)
# Then configure and run Phase 1 & Phase 2 training
cd ..\FontDiffuser
accelerate config
accelerate launch scripts/train.py --phase 1 --config scripts/train_phase1.yaml
```

###
#### Configure Accelerate

```powershell
cd ..\FontDiffuser
accelerate config
```

Choose:
- Single machine
- GPU count: 1
- Mixed precision: fp16

#### Phase 1 Training (Content + Style Encoders)

Edit `FontDiffuser/scripts/train_phase_1.sh`:

```bash
# Update these paths:
data_root="C:/Users/Josh/Documents/Github/font-ai/training_data/sans-serif"
output_dir="./output/sans-serif_phase1"
```

Train:

```powershell
# Sans-serif model (2-3 days on RTX 4080)
sh scripts/train_phase_1.sh

# Copy checkpoints for phase 2
mkdir phase_1_ckpt
cp output/sans-serif_phase1/*.pth phase_1_ckpt/
```

#### Phase 2 Training (Style Contrastive Learning)

Edit `FontDiffuser/scripts/train_phase_2.sh`:

```bash
data_root="C:/Users/Josh/Documents/Github/font-ai/training_data/sans-serif"
output_dir="./output/sans-serif_phase2"
phase_1_ckpt_dir="./phase_1_ckpt"
scr_ckpt_path="./ckpt/scr.pth"
```

Train:

```powershell
# Continue training (1-2 days)
sh scripts/train_phase_2.sh
```

#### Repeat for Serif Fonts

```powershell
# Change data_root to serif in both training scripts
# Train separate serif model
sh scripts/train_phase_1.sh
sh scripts/train_phase_2.sh
```

### Phase 3: Font Completion (Inference)

Generate missing characters from partial font:

```powershell
cd ..\font-ai

# Complete a font from reference characters
python inference.py \
  --reference-dir "path/to/reference/chars" \
  --output-dir "path/to/output" \
  --ckpt-dir "..\FontDiffuser\output\sans-serif_phase2" \
  --guidance-scale 7.5 \
  --steps 50
```

This will:
1. Load 29 reference characters (A-M, a-m, g, y, q)
2. Generate 56+ missing characters (N-Z, n-z excluding g/y/q, 0-9, punctuation)
3. Save complete font with 85+ characters

### Quick Test Inference

```powershell
# Create test reference directory
mkdir test_reference
# Copy 29 reference chars from any font in dataset/sans-serif/{font}/

# Run inference with pre-trained weights
python inference.py \
  --reference-dir test_reference \
  --output-dir test_output \
  --ckpt-dir ..\FontDiffuser\ckpt \
  --steps 25  # Faster test
```

## Character Sets

### Reference Characters (Input - 29 chars)
Used as style reference to generate missing characters:
- **Uppercase**: A B C D E F G H I J K L M (13 chars)
- **Lowercase**: a b c d e f g h i j k l m (13 chars)
- **Special**: g, y, q (3 chars for descenders/curves)

**Coverage**: Covers vertical lines, curves, bowls, diagonals, and descenders needed to capture font style.

### Target Characters (Generated - 56+ chars)
- **Uppercase**: N O P Q R S T U V W X Y Z (13 chars)
- **Lowercase**: n o p r s t u v w x z (11 chars, excludes g/y/q)
- **Digits**: 0 1 2 3 4 5 6 7 8 9 (10 chars)
- **Punctuation**: ! @ # $ % & * ( ) , . ? ; : " - ' _ + = (22 chars)

**Total Font**: 85+ characters (29 reference + 56+ generated)

## Project Structure

```
font-ai/
├── fonts/                          # Downloaded fonts
│   ├── sans-serif/                # 1,000 sans-serif TTF fonts
│   ├── serif/                     # 1,000 serif TTF fonts
│   └── temp/                      # Temporary extraction
│
├── data_collection/               # Step 1: Font Collection Scripts
│   ├── download_fonts.py          # Single category downloader (CLI)
│   ├── parallel_downloader.py     # Parallel downloader (both categories)
│   ├── quick_downloader.py        # Fast downloader
│   ├── font_downloader.py         # Main comprehensive downloader
│   ├── cleanup_fonts.py           # Remove bold/italic variants
│   ├── test_download.py           # Download testing
│   └── README.md
│
├── model/                         # Step 2: Model Training & Inference
│   ├── extract_glyphs.py          # Render characters to images
│   ├── prepare_dataset.py         # Format for FontDiffuser (TODO)
│   ├── train_phase1.sh            # Phase 1 training config (TODO)
│   ├── train_phase2.sh            # Phase 2 training config (TODO)
│   ├── inference.py               # Font completion inference (TODO)
│   ├── dataset/                   # Extracted character images
│   │   ├── sans-serif/           # Rendered glyphs per font
│   │   └── serif/
│   ├── training_data/             # FontDiffuser training format
│   │   ├── sans-serif/
│   │   │   ├── ContentImage/     # Reference characters
│   │   │   └── TargetImage/      # Per-font character sets
│   │   └── serif/
│   ├── checkpoints/               # Trained model weights
│   └── README.md
│
├── requirements.txt               # Data collection dependencies
└── README.md

../FontDiffuser/                   # Clone of FontDiffuser repo (sibling directory)
├── ckpt/                          # Pre-trained weights
├── output/                        # Training checkpoints
├── scripts/                       # Training scripts
└── src/                           # Model source code
```

## Performance & Requirements

### Hardware Requirements
- **Minimum**: RTX 3080 (10GB VRAM)
- **Recommended**: RTX 4080/4090 (16GB VRAM)
- **CPU**: Multi-core for data preprocessing
- **RAM**: 32GB recommended
- **Storage**: 50GB+ (fonts + datasets + checkpoints)

### Training Time (RTX 4080)
- **Glyph Extraction**: 2-4 hours for 2,000 fonts
- **Phase 1 Training**: 2-3 days per category
- **Phase 2 Training**: 1-2 days per category
- **Total**: ~1 week for both serif and sans-serif models

### Inference Time
- **Per Character**: 5-10 seconds with 50 steps
- **Full Font (56 chars)**: ~5-10 minutes
- **Faster**: Use 25 steps for quicker results (slightly lower quality)

## Model Details

**Architecture**: FontDiffuser (AAAI 2024)
- **Base**: Denoising Diffusion Probabilistic Model
- **Features**: Multi-Scale Content Aggregation (MCA)
- **Training**: Two-phase with Style Contrastive Learning
- **Input**: 29 reference character images (128x128)
- **Output**: Generated characters in matching style

**Training Strategy**:
1. **Phase 1**: Train UNet + Content/Style Encoders
2. **Phase 2**: Add Style Contrastive Regularization (SCR)
3. **Separate Models**: Train serif and sans-serif independently

**Character Selection Rationale**:
- A-M provides structural diversity (curves, verticals, diagonals)
- Lowercase a-m covers different x-heights and shapes
- g, y, q add critical descenders absent in A-M
- 29 chars capture enough style information while leaving 56+ for generation

## Troubleshooting

### GPU Out of Memory
- Reduce batch size in training config
- Use gradient checkpointing
- Close other GPU applications

### Poor Generation Quality
- Increase training steps
- Try higher guidance scale (8.0-10.0)
- Verify reference characters are high quality
- Check if font has unusual style (may need more reference chars)

### Slow Training
- Enable mixed precision (fp16)
- Use DataLoader num_workers
- Check GPU utilization (should be >90%)

## References

- **FontDiffuser**: [Paper](https://arxiv.org/abs/2312.12142) | [Code](https://github.com/yeungchenwa/FontDiffuser)
- **Dataset Source**: [DaFont](https://www.dafont.com)

## Citation

```bibtex
@inproceedings{yang2024fontdiffuser,
  title={FontDiffuser: One-Shot Font Generation via Denoising Diffusion with Multi-Scale Content Aggregation and Style Contrastive Learning},
  author={Yang, Zhenhua and Peng, Dezhi and Kong, Yuxin and Zhang, Yuyi and Yao, Cong and Jin, Lianwen},
  booktitle={Proceedings of the AAAI conference on artificial intelligence},
  year={2024}
}
```

## License

MIT License - See LICENSE file for details.

---

**Note**: This tool scrapes DaFont which may have terms of service restrictions on automated access. Use responsibly and for research/educational purposes only.
