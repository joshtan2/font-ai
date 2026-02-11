"""
Font Completion Inference
Uses trained FontDiffuser model to generate missing characters from reference characters.
"""
import sys
import torch
from pathlib import Path
from PIL import Image
import argparse

# Add FontDiffuser to path
FONTDIFFUSER_PATH = Path(__file__).parent.parent / "FontDiffuser"
sys.path.insert(0, str(FONTDIFFUSER_PATH))

from src.model import FontDiffuserModelDPMPipeline
from src.criterion import ContentPerceptualLoss
import numpy as np


# Reference characters that will be provided as input
REFERENCE_CHARS = "ABCDEFGHIJKLMabcdefghijklm"
SPECIAL_REFERENCE = "gyq"
ALL_REFERENCE = REFERENCE_CHARS + SPECIAL_REFERENCE

# Characters to generate
TARGET_UPPERCASE = "NOPQRSTUVWXYZ"
TARGET_LOWERCASE = "noprstuvwxz"
DIGITS = "0123456789"
PUNCTUATION = "!@#$%&*(),.?;:\"-'_+="
ALL_TARGET = TARGET_UPPERCASE + TARGET_LOWERCASE + DIGITS + PUNCTUATION


def get_char_filename(char):
    """Get filename for a character (handle special chars)."""
    if char.isalnum():
        return f"{char}.png"
    else:
        return f"U{ord(char):04X}.png"


def load_reference_images(reference_dir, device='cuda'):
    """
    Load reference character images.
    
    Args:
        reference_dir: Directory containing reference character images
        device: cuda or cpu
        
    Returns:
        Tensor of reference images
    """
    reference_images = []
    
    for char in ALL_REFERENCE:
        img_path = reference_dir / get_char_filename(char)
        
        if not img_path.exists():
            print(f"Warning: Missing reference character '{char}'")
            # Create blank image
            img = Image.new('L', (128, 128), 255)
        else:
            img = Image.open(img_path).convert('L')
        
        # Convert to tensor [0, 1]
        img_array = np.array(img) / 255.0
        reference_images.append(img_array)
    
    # Stack to [N, H, W] then add channel dim [N, 1, H, W]
    reference_tensor = torch.FloatTensor(np.stack(reference_images))
    reference_tensor = reference_tensor.unsqueeze(1)  # Add channel dimension
    
    return reference_tensor.to(device)


def load_model(ckpt_dir, device='cuda'):
    """
    Load trained FontDiffuser model.
    
    Args:
        ckpt_dir: Directory containing model checkpoints
        device: cuda or cpu
        
    Returns:
        Loaded pipeline
    """
    print(f"Loading model from {ckpt_dir}...")
    
    # Initialize pipeline
    pipe = FontDiffuserModelDPMPipeline(
        unet_path=str(ckpt_dir / "unet.pth"),
        content_encoder_path=str(ckpt_dir / "content_encoder.pth"),
        style_encoder_path=str(ckpt_dir / "style_encoder.pth"),
        device=device
    )
    
    print("✓ Model loaded successfully")
    return pipe


def generate_character(pipe, content_img, style_imgs, guidance_scale=7.5, num_steps=50):
    """
    Generate a single character.
    
    Args:
        pipe: FontDiffuser pipeline
        content_img: Content character image tensor [1, 1, H, W]
        style_imgs: Style reference images tensor [N, 1, H, W]
        guidance_scale: Classifier-free guidance scale
        num_steps: Number of denoising steps
        
    Returns:
        Generated image as PIL Image
    """
    with torch.no_grad():
        # Generate
        output = pipe(
            content_images=content_img,
            style_images=style_imgs,
            guidance_scale=guidance_scale,
            num_inference_steps=num_steps
        )
        
        # Convert to PIL Image
        output_array = output.cpu().numpy()[0, 0]  # Remove batch and channel dims
        output_array = (output_array * 255).clip(0, 255).astype(np.uint8)
        img = Image.fromarray(output_array, mode='L')
        
    return img


def complete_font(reference_dir, output_dir, ckpt_dir, device='cuda', 
                 guidance_scale=7.5, num_steps=50):
    """
    Complete a font by generating missing characters.
    
    Args:
        reference_dir: Directory with reference character images
        output_dir: Directory to save generated characters
        ckpt_dir: Model checkpoint directory
        device: cuda or cpu
        guidance_scale: Classifier-free guidance scale
        num_steps: Number of inference steps
    """
    # Create output directory
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load model
    pipe = load_model(ckpt_dir, device)
    
    # Load reference (style) images
    print(f"Loading {len(ALL_REFERENCE)} reference characters...")
    style_imgs = load_reference_images(reference_dir, device)
    print(f"✓ Reference images loaded: {style_imgs.shape}")
    
    # Copy reference characters to output
    print("\nCopying reference characters to output...")
    for char in ALL_REFERENCE:
        src = reference_dir / get_char_filename(char)
        if src.exists():
            dst = output_dir / get_char_filename(char)
            Image.open(src).save(dst)
    
    # Generate target characters
    print(f"\nGenerating {len(ALL_TARGET)} characters...")
    print(f"Settings: guidance_scale={guidance_scale}, steps={num_steps}")
    print(f"{'='*60}")
    
    for i, char in enumerate(ALL_TARGET, 1):
        print(f"[{i}/{len(ALL_TARGET)}] Generating '{char}'...", end=' ', flush=True)
        
        # For content, we can use a reference character with similar structure
        # Simple heuristic: use first reference char
        content_img = style_imgs[0:1]  # Use first reference as content template
        
        # Generate
        generated = generate_character(
            pipe, content_img, style_imgs,
            guidance_scale=guidance_scale,
            num_steps=num_steps
        )
        
        # Save
        output_path = output_dir / get_char_filename(char)
        generated.save(output_path)
        
        print(f"✓ Saved to {output_path.name}")
    
    print(f"\n{'='*60}")
    print("FONT COMPLETION COMPLETE")
    print(f"{'='*60}")
    print(f"Generated {len(ALL_TARGET)} characters")
    print(f"Total font: {len(ALL_REFERENCE) + len(ALL_TARGET)} characters")
    print(f"Output directory: {output_dir}")
    print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(description='Complete font with FontDiffuser')
    parser.add_argument('--reference-dir', required=True,
                       help='Directory containing reference character images')
    parser.add_argument('--output-dir', required=True,
                       help='Directory to save completed font')
    parser.add_argument('--ckpt-dir', required=True,
                       help='Model checkpoint directory')
    parser.add_argument('--device', default='cuda', choices=['cuda', 'cpu'],
                       help='Device to use')
    parser.add_argument('--guidance-scale', type=float, default=7.5,
                       help='Classifier-free guidance scale (default: 7.5)')
    parser.add_argument('--steps', type=int, default=50,
                       help='Number of inference steps (default: 50)')
    args = parser.parse_args()
    
    # Check CUDA availability
    if args.device == 'cuda' and not torch.cuda.is_available():
        print("Warning: CUDA not available, using CPU")
        args.device = 'cpu'
    
    complete_font(
        reference_dir=Path(args.reference_dir),
        output_dir=Path(args.output_dir),
        ckpt_dir=Path(args.ckpt_dir),
        device=args.device,
        guidance_scale=args.guidance_scale,
        num_steps=args.steps
    )


if __name__ == "__main__":
    main()
