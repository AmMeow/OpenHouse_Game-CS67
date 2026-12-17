"""Convert Santa Boss sprites into crisp, vibrant 8-bit NES pixel art (64x64) with zero fringe."""

import os
import numpy as np
from PIL import Image, ImageEnhance

SPRITES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "sprites"))


def pixelate_to_8bit(filename: str, grid_size: int = 64, colors: int = 24, out_size: int = 256):
    path = os.path.join(SPRITES_DIR, filename)
    img = Image.open(path).convert("RGBA")
    arr = np.array(img)

    # Zero out RGB of transparent pixels and strip any magenta fringe pixels before resizing
    r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    is_magenta_fringe = (r.astype(int) > 130) & (b.astype(int) > 130) & (g.astype(int) < 110)
    a = np.where(is_magenta_fringe, 0, a)
    arr[:, :, 3] = a
    arr[a < 180, :3] = 0

    clean_img = Image.fromarray(arr, "RGBA")
    # Downscale with NEAREST so transparent pixels never bleed into opaque edges!
    small = clean_img.resize((grid_size, grid_size), Image.NEAREST)
    small_arr = np.array(small)
    small_a = np.where(small_arr[:, :, 3] > 128, 255, 0).astype(np.uint8)

    # Boost vibrancy slightly for classic punchy NES colors
    rgb_img = Image.fromarray(small_arr[:, :, :3], "RGB")
    rgb_img = ImageEnhance.Color(rgb_img).enhance(1.35)
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(1.15)
    rgb_8bit = rgb_img.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")

    # Add crisp 1-pixel dark outline around the 8-bit sprite for readability
    out_arr = np.zeros((grid_size, grid_size, 4), dtype=np.uint8)
    out_arr[:, :, :3] = np.array(rgb_8bit)
    out_arr[:, :, 3] = small_a

    # Subtle 1px dark outline on transparent neighbors of opaque pixels
    padded = np.pad(small_a > 0, 1, mode="constant", constant_values=False)
    neighbor = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    outline = neighbor & (small_a == 0)
    out_arr[outline] = (14, 10, 20, 255)

    out = Image.fromarray(out_arr, "RGBA").resize((out_size, out_size), Image.NEAREST)
    out.save(path)
    print(f"Converted {filename} -> vibrant 8-bit ({grid_size}x{grid_size}, {colors} colors)")


def main():
    pixelate_to_8bit("santa_stage1.png", grid_size=64, colors=20, out_size=256)
    pixelate_to_8bit("santa_stage2.png", grid_size=64, colors=22, out_size=256)


if __name__ == "__main__":
    main()
