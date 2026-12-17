"""Convert generated raw pixel-art JPGs into clean transparent PNG sprites."""

import os
import cv2
import numpy as np
from PIL import Image

ARTIFACT_DIR = r"C:\Users\AmMeow\.gemini\antigravity\brain\8211c519-12c7-402d-82e0-d65745e226cc"
SPRITES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web", "assets", "sprites"))
os.makedirs(SPRITES_DIR, exist_ok=True)


def chroma_key_magenta(src_path: str, dst_path: str, target_size: int = 256):
    bgr = cv2.imread(src_path)
    if bgr is None:
        raise FileNotFoundError(src_path)
    h, w = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # Detect magenta background (hue ~ 140..170 in OpenCV 0..179 scale, high sat, high val)
    b, g, r = cv2.split(bgr)
    is_magenta = ((r.astype(int) > 150) & (b.astype(int) > 150) & (g.astype(int) < 135) &
                  ((r.astype(int) - g.astype(int)) > 60) & ((b.astype(int) - g.astype(int)) > 60))

    # Flood-fill connected magenta regions starting from image border so internal magenta/pink details stay intact
    mask_u8 = np.zeros((h + 2, w + 2), np.uint8)
    bg_seed = is_magenta.astype(np.uint8) * 255
    filled = bg_seed.copy()
    for x in range(w):
        if filled[0, x] == 255:
            cv2.floodFill(filled, mask_u8, (x, 0), 128)
        if filled[h - 1, x] == 255:
            cv2.floodFill(filled, mask_u8, (x, h - 1), 128)
    for y in range(h):
        if filled[y, 0] == 255:
            cv2.floodFill(filled, mask_u8, (0, y), 128)
        if filled[y, w - 1] == 255:
            cv2.floodFill(filled, mask_u8, (w - 1, y), 128)

    bg_mask = (filled == 128).astype(np.uint8) * 255
    # Slight dilation by 1px to clean JPEG magenta fringe
    bg_mask = cv2.dilate(bg_mask, np.ones((3, 3), np.uint8), iterations=1)
    alpha = 255 - bg_mask

    # Crop tightly around non-transparent sprite
    coords = cv2.findNonZero(alpha)
    if coords is not None:
        x, y, cw, ch = cv2.boundingRect(coords)
        pad = 6
        x1, y1 = max(0, x - pad), max(0, y - pad)
        x2, y2 = min(w, x + cw + pad), min(h, y + ch + pad)
        bgr = bgr[y1:y2, x1:x2]
        alpha = alpha[y1:y2, x1:x2]

    # Place centered on square transparent canvas
    sh, sw = bgr.shape[:2]
    side = max(sh, sw)
    sq_rgba = np.zeros((side, side, 4), dtype=np.uint8)
    ox = (side - sw) // 2
    oy = (side - sh) // 2
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    sq_rgba[oy:oy + sh, ox:ox + sw, :3] = rgb
    sq_rgba[oy:oy + sh, ox:ox + sw, 3] = alpha

    pil_img = Image.fromarray(sq_rgba, "RGBA").resize((target_size, target_size), Image.NEAREST)
    pil_img.save(dst_path)
    print(f"Saved transparent sprite: {dst_path}")


def draw_pixel_grid(grid, palette, scale=2, dst_path=""):
    h = len(grid)
    w = len(grid[0])
    img = np.zeros((h, w, 4), dtype=np.uint8)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette:
                img[y, x] = palette[ch]
    pil_img = Image.fromarray(img, "RGBA").resize((w * scale, h * scale), Image.NEAREST)
    pil_img.save(dst_path)
    print(f"Saved pixel sprite: {dst_path}")


def build_projectile_sprites():
    # 1. Ornament Bomb (16x16 -> 32x32)
    ornament_grid = [
        "......GGGG......",
        "......GYYG......",
        ".....GGGGGG.....",
        "....KRRRRRRK....",
        "...KRRWWRRRRK...",
        "..KRRWWWRRRRRK..",
        "..KRRWWRRRRRRK..",
        "..KRRRRRRRRRRK..",
        "..KRRRRRRRRRRK..",
        "..KRRRRDDRRRRK..",
        "..KRRDDDDDDRRK..",
        "...KRDDDDDDRK...",
        "....KDDDDDDK....",
        ".....KKKKKK.....",
        "................",
        "................",
    ]
    draw_pixel_grid(
        ornament_grid,
        {
            "K": (25, 15, 25, 255),
            "R": (235, 45, 55, 255),
            "D": (165, 20, 35, 255),
            "W": (255, 235, 235, 255),
            "G": (215, 165, 30, 255),
            "Y": (255, 230, 100, 255),
        },
        scale=2,
        dst_path=os.path.join(SPRITES_DIR, "ornament_bomb.png"),
    )

    # 2. Cursed Homing Snow Orb (16x16 -> 32x32)
    orb_grid = [
        ".......C........",
        "......CCC.......",
        "....MMPPPMM.....",
        "...MPPPPPPPPM...",
        "..MPPPWWWWPPPM..",
        "..MPPWWCCWWPPM..",
        ".CMPPWCWWCWPPMP.",
        "CCMPPWWWWWWPPMCC",
        ".CMPPWCWWCWPPMP.",
        "..MPPWWCCWWPPM..",
        "..MPPPWWWWPPPM..",
        "...MPPPPPPPPM...",
        "....MMPPPMM.....",
        "......CCC.......",
        ".......C........",
        "................",
    ]
    draw_pixel_grid(
        orb_grid,
        {
            "M": (130, 20, 180, 255),
            "P": (225, 65, 240, 255),
            "W": (255, 230, 255, 255),
            "C": (95, 235, 255, 255),
        },
        scale=2,
        dst_path=os.path.join(SPRITES_DIR, "cursed_orb.png"),
    )

    # 3. Explosive Gift Box Meteor (16x16 -> 32x32)
    gift_grid = [
        "....YY....YY....",
        "...YGGY..YGGY...",
        "....YYYYYYYY....",
        ".KKKKKKYYKKKKKK.",
        ".KRRRRRYYRRRRRK.",
        ".KRRRRRYYRRRRRK.",
        ".KKKKKKYYKKKKKK.",
        "..KRRRRYYRRRRK..",
        "..KYYYYYYYYYYK..",
        "..KYYYYYYYYYYK..",
        "..KRRRRYYRRRRK..",
        "..KRRRRYYRRRRK..",
        "..KDDDDYYDDDDK..",
        "..KDDDDYYDDDDK..",
        "..KKKKKKKKKKKK..",
        "................",
    ]
    draw_pixel_grid(
        gift_grid,
        {
            "K": (25, 15, 25, 255),
            "R": (230, 40, 50, 255),
            "D": (165, 22, 34, 255),
            "Y": (255, 215, 55, 255),
            "G": (210, 155, 20, 255),
        },
        scale=2,
        dst_path=os.path.join(SPRITES_DIR, "gift_meteor.png"),
    )


def main():
    # Convert background
    bg_src = os.path.join(ARTIFACT_DIR, "bg_winter_night_1797519197195.jpg")
    bg_dst = os.path.join(SPRITES_DIR, "bg_winter_night.png")
    Image.open(bg_src).convert("RGB").resize((640, 360), Image.NEAREST).save(bg_dst)
    print(f"Saved background: {bg_dst}")

    # Chroma-key both Santa bosses
    chroma_key_magenta(
        os.path.join(ARTIFACT_DIR, "santa_stage1_raw_1797519193602.jpg"),
        os.path.join(SPRITES_DIR, "santa_stage1.png"),
        target_size=256,
    )
    chroma_key_magenta(
        os.path.join(ARTIFACT_DIR, "santa_stage2_raw_clean_1797519215737.jpg"),
        os.path.join(SPRITES_DIR, "santa_stage2.png"),
        target_size=256,
    )

    build_projectile_sprites()


if __name__ == "__main__":
    main()
