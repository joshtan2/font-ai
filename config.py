"""
Shared configuration for font-ai.

Loads settings from a .env file in this directory (if present), then falls
back to OS-aware defaults so the project works out-of-the-box on Windows,
Mac, and Linux without any setup.

To customise: copy .env.example to .env and edit the values there.
"""
import os
import platform
from pathlib import Path

# ── Locate the repo root (this file lives there) ─────────────────────────────
_ROOT = Path(__file__).parent


# ── Load .env (simple key=value parser, no external deps) ────────────────────
_env_file = _ROOT / ".env"
if _env_file.exists():
    with open(_env_file) as _f:
        for _line in _f:
            _line = _line.strip()
            if not _line or _line.startswith("#"):
                continue
            if "=" in _line:
                _key, _, _val = _line.partition("=")
                # Strip inline comments and surrounding whitespace/quotes
                _val = _val.split("#")[0].strip().strip("'\"")
                os.environ.setdefault(_key.strip(), _val)


# ── OS-aware default helpers ──────────────────────────────────────────────────
def _default_reference_font() -> str:
    """Return the best available reference font path for the current OS."""
    system = platform.system()
    if system == "Windows":
        return "C:/Windows/Fonts/arial.ttf"
    if system == "Darwin":  # macOS
        candidates = [
            "/Library/Fonts/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/Library/Fonts/Microsoft/Arial.ttf",
        ]
    else:  # Linux
        candidates = [
            "/usr/share/fonts/truetype/msttcorefonts/Arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            return path
    # Return first candidate as a best-guess even if it doesn't exist yet
    return candidates[0]


def _default_fontdiffuser_dir() -> str:
    """Return the conventional FontDiffuser location for the current OS."""
    if platform.system() == "Windows":
        return "C:/Users/Josh/Documents/Github/FontDiffuser"
    # Mac/Linux: sibling directory next to this repo
    return str(_ROOT.parent / "FontDiffuser")


# ── Public configuration values ───────────────────────────────────────────────

# Path to the cloned FontDiffuser repository (needed for training & inference)
FONTDIFFUSER_DIR = Path(
    os.environ.get("FONTDIFFUSER_DIR", _default_fontdiffuser_dir())
)

# Font used to render the neutral "content" reference images
REFERENCE_FONT = os.environ.get("REFERENCE_FONT", _default_reference_font())

# Font category being worked on
FONT_CATEGORY = os.environ.get("FONT_CATEGORY", "sans-serif")

# Sub-directory name under FontDiffuser/outputs/font-ai/ for this training run
TRAINING_RUN_NAME = os.environ.get("TRAINING_RUN_NAME", "sans-serif_phase1_v3")

# Full path to the checkpoint directory for the current training run
CKPT_BASE = FONTDIFFUSER_DIR / "outputs" / "font-ai" / TRAINING_RUN_NAME

# Default checkpoint step used when no --ckpt_step flag is given
DEFAULT_CKPT_STEP = int(os.environ.get("DEFAULT_CKPT_STEP", "6000"))

# PyTorch device for inference/evaluation ("cuda:0", "cuda:1", "cpu", …)
CUDA_DEVICE = os.environ.get("CUDA_DEVICE", "cuda:0")
