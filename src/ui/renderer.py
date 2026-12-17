"""Thai font rendering (PIL) and Christmas Arcade vector UI helpers (OpenCV)."""

import os
import cv2
import numpy as np
from PIL import ImageFont
from src.config import RGB_WHITE

THAI_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\leelawdb.ttf",
    r"C:\Windows\Fonts\leelawad.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]
THAI_FONT_PATH = next((f for f in THAI_FONT_CANDIDATES if os.path.exists(f)), None)

_font_cache = {}


def get_font(size: int):
    if size not in _font_cache:
        if THAI_FONT_PATH:
            _font_cache[size] = ImageFont.truetype(THAI_FONT_PATH, size=size)
        else:
            _font_cache[size] = ImageFont.load_default()
    return _font_cache[size]


def draw_thai_text(draw, text, pos, font_size=24, color=RGB_WHITE, glow=(0, 0, 0), anchor="la"):
    font = get_font(font_size)
    x, y = pos
    if glow:
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
            draw.text((x + dx, y + dy), text, font=font, fill=glow, anchor=anchor)
    draw.text((x, y), text, font=font, fill=color, anchor=anchor)


def draw_thai_centered(draw, text, cx, cy, font_size=24, color=RGB_WHITE, glow=(0, 0, 0)):
    draw_thai_text(draw, text, (cx, cy), font_size=font_size, color=color, glow=glow, anchor="mm")


def draw_arcade_corners(img, x1, y1, x2, y2, color, length=24, thickness=3):
    """Festive gold/crimson arcade corner brackets."""
    cv2.line(img, (x1, y1), (x1 + length, y1), color, thickness)
    cv2.line(img, (x1, y1), (x1, y1 + length), color, thickness)
    cv2.line(img, (x2, y1), (x2 - length, y1), color, thickness)
    cv2.line(img, (x2, y1), (x2, y1 + length), color, thickness)
    cv2.line(img, (x1, y2), (x1 + length, y2), color, thickness)
    cv2.line(img, (x1, y2), (x1, y2 - length), color, thickness)
    cv2.line(img, (x2, y2), (x2 - length, y2), color, thickness)
    cv2.line(img, (x2, y2), (x2, y2 - length), color, thickness)


def draw_panel(img, x1, y1, x2, y2, bg_color, border_color, corner_color, alpha=0.82, corner_len=24):
    """High-contrast translucent panel for Open House booth readability."""
    overlay = img.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), bg_color, -1)
    cv2.addWeighted(overlay, alpha, img, 1.0 - alpha, 0, img)
    cv2.rectangle(img, (x1, y1), (x2, y2), border_color, 2)
    draw_arcade_corners(img, x1 - 3, y1 - 3, x2 + 3, y2 + 3, corner_color, length=corner_len, thickness=3)


def draw_element_crest(img, cx, cy, element_key: str):
    """Crisp vector elemental emblem (avoiding broken PIL emojis)."""
    if element_key == "FIRE":
        cv2.circle(img, (cx, cy), 13, (25, 65, 240), -1)
        cv2.circle(img, (cx, cy), 8, (20, 170, 255), -1)
        cv2.circle(img, (cx, cy - 2), 3, (255, 255, 255), -1)
    elif element_key == "ICE":
        pts = np.array([[cx, cy - 13], [cx + 10, cy], [cx, cy + 13], [cx - 10, cy]], np.int32)
        cv2.fillPoly(img, [pts], (255, 215, 50))
        cv2.polylines(img, [pts], True, (255, 255, 255), 2)
    elif element_key == "THUNDER":
        pts = np.array(
            [[cx - 4, cy - 13], [cx + 8, cy - 3], [cx - 1, cy], [cx + 5, cy + 13], [cx - 8, cy + 3], [cx + 1, cy]],
            np.int32,
        )
        cv2.fillPoly(img, [pts], (0, 235, 255))
        cv2.polylines(img, [pts], True, (255, 255, 255), 1)
    elif element_key == "TOXIC":
        # Holly berry & mistletoe leaf emblem
        cv2.circle(img, (cx, cy), 12, (60, 215, 85), -1)
        cv2.circle(img, (cx - 3, cy - 3), 4, (60, 60, 240), -1)
        cv2.circle(img, (cx + 4, cy + 2), 4, (60, 60, 240), -1)
        cv2.circle(img, (cx - 1, cy + 5), 3, (210, 255, 215), -1)
