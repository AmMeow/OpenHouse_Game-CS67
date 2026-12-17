"""Generate crisp 16x16 -> 32x32 8-bit Bonus Green Gift Box sprite."""

import os
import numpy as np
from PIL import Image

SPRITES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "sprites"))
os.makedirs(SPRITES_DIR, exist_ok=True)

grid = [
    "....YY....YY....",
    "...YWWY..YWWY...",
    "....YYYYYYYY....",
    ".KKKKKKYYKKKKKK.",
    ".KGGGGGYYGGGGGK.",
    ".KGLLGGYYGGGGGK.",
    ".KKKKKKYYKKKKKK.",
    "..KGGGGYYGGGGK..",
    "..KYYYYYYYYYYK..",
    "..KYYYYYYYYYYK..",
    "..KGGGGYYGGGGK..",
    "..KGGGGYYGGGGK..",
    "..KDDDDYYDDDDK..",
    "..KDDDDYYDDDDK..",
    "..KKKKKKKKKKKK..",
    "................",
]
palette = {
    "K": (16, 14, 22, 255),
    "G": (46, 213, 98, 255),
    "L": (150, 255, 175, 255),
    "D": (22, 138, 62, 255),
    "Y": (255, 215, 55, 255),
    "W": (255, 245, 175, 255),
}

img = np.zeros((16, 16, 4), dtype=np.uint8)
for y, row in enumerate(grid):
    for x, ch in enumerate(row):
        if ch in palette:
            img[y, x] = palette[ch]

dst = os.path.join(SPRITES_DIR, "bonus_gift.png")
Image.fromarray(img, "RGBA").resize((32, 32), Image.NEAREST).save(dst)
print(f"Saved {dst}")
