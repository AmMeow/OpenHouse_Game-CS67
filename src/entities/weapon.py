"""Custom drawn weapon extraction, stats calculation, and sprite overlay."""

import math
import random
import cv2
import numpy as np
from src.config import CANVAS_WIDTH, CANVAS_HEIGHT, ELEMENTS


class CustomWeapon:
    def __init__(self, sprite_rgba, element_key="FIRE", stroke_count=100, length_px=180):
        self.sprite_rgba = sprite_rgba
        self.element_key = element_key if element_key in ELEMENTS else "FIRE"
        self.element_data = ELEMENTS[self.element_key]
        self.stroke_count = stroke_count
        self.length_px = length_px

        base_atk = 24 + int(min(stroke_count, 1500) / 45) + self.element_data.get("atk_bonus", 0)
        calc_atk = (base_atk * 0.80 if self.element_key == "TOXIC" else base_atk) * 0.85
        self.atk = max(14 if self.element_key == "TOXIC" else 18, min(int(calc_atk), 55))
        self.crit_chance = round(0.18 + self.element_data.get("crit_bonus", 0.0), 4)
        self.reach = max(85, min(int(length_px * 0.75), 185))
        self.max_hp = self.element_data.get("max_hp", 100)
        self.name = self._generate_weapon_name()

    def _generate_weapon_name(self):
        prefixes = {
            "FIRE": ["ดาบเพลิงเตาผิง", "หอกดาวเหนือ", "เคียวอัคคีคริสต์มาส", "กระบี่ปล่องไฟ"],
            "ICE": ["ดาบหิมะเหมันต์", "หอกน้ำแข็งขั้วโลก", "เคียวเกล็ดหิมะ", "ไม้เท้าซานต้าขาว"],
            "THUNDER": ["หอกแสงเหนือ", "ดาบอัสนีคริสต์มาส", "กระบี่สายฟ้าฤดูหนาว", "ศาสตราออโรร่า"],
            "TOXIC": ["เคียวมิสเซิลโท", "มีดใบฮอลลี่", "ดาบสนมรกต", "เข็มพิษคืนศักดิ์สิทธิ์"],
        }
        suffixes = ["พิฆาตซานต้า", "แห่งคืนศักดิ์สิทธิ์", "ผู้พิทักษ์ของขวัญ", "ราชันย์เหมันต์", "ทะลวงภพ"]
        return f"{random.choice(prefixes[self.element_key])}{random.choice(suffixes)}"


def extract_weapon_from_canvas(draw_canvas, element_key: str) -> CustomWeapon:
    gray = cv2.cvtColor(draw_canvas, cv2.COLOR_BGR2GRAY)
    thresh = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)[1]
    coords = cv2.findNonZero(thresh)

    if coords is None or len(coords) < 30:
        # Default Candy-Cane / Holiday Blade if player skips drawing
        w_size, h_size = 180, 320
        default_canvas = np.zeros((h_size, w_size, 4), dtype=np.uint8)
        color_bgr = ELEMENTS[element_key]["color_bgr"]
        cv2.line(default_canvas, (w_size // 2, 275), (w_size // 2, 42), (*color_bgr, 255), 18)
        cv2.line(default_canvas, (w_size // 2, 275), (w_size // 2, 42), (255, 255, 255, 255), 7)
        cv2.circle(default_canvas, (w_size // 2, 42), 12, (40, 215, 255, 255), -1)
        cv2.line(default_canvas, (w_size // 2 - 42, 255), (w_size // 2 + 42, 255), (40, 210, 255, 255), 10)
        cv2.line(default_canvas, (w_size // 2, 255), (w_size // 2, 308), (50, 40, 200, 255), 12)
        return CustomWeapon(default_canvas, element_key=element_key, stroke_count=150, length_px=220)

    x, y, w, h = cv2.boundingRect(coords)
    pad = 18
    x1 = max(0, x - pad)
    y1 = max(0, y - pad)
    x2 = min(CANVAS_WIDTH, x + w + pad)
    y2 = min(CANVAS_HEIGHT, y + h + pad)

    crop = draw_canvas[y1:y2, x1:x2]
    crop_gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(crop_gray, 10, 255, cv2.THRESH_BINARY)

    glow_kernel = cv2.GaussianBlur(mask, (21, 21), 0)
    glow_bgr = ELEMENTS[element_key]["color_bgr"]
    h_c, w_c = crop.shape[:2]
    final_rgba = np.zeros((h_c, w_c, 4), dtype=np.uint8)

    glow_norm = glow_kernel.astype(np.float32) / 255.0
    for c in range(3):
        final_rgba[:, :, c] = np.clip(
            crop[:, :, c].astype(np.float32) + glow_norm * glow_bgr[c] * 0.45, 0, 255
        ).astype(np.uint8)
    final_rgba[:, :, 3] = np.clip(
        mask.astype(np.float32) + glow_kernel.astype(np.float32) * 0.5, 0, 255
    ).astype(np.uint8)

    diag_len = int(math.hypot(w, h))
    return CustomWeapon(final_rgba, element_key=element_key, stroke_count=len(coords), length_px=diag_len)


def overlay_weapon_on_frame(frame, weapon_rgba, center_x, center_y, angle_deg, scale=0.72, anchor_bottom=True):
    if weapon_rgba is None:
        return
    h, w = weapon_rgba.shape[:2]
    if h == 0 or w == 0:
        return

    new_w = max(10, int(w * scale))
    new_h = max(10, int(h * scale))
    resized = cv2.resize(weapon_rgba, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

    diag = int(math.hypot(new_w, new_h)) + 14
    pad_img = np.zeros((diag, diag, 4), dtype=np.uint8)

    off_x = (diag - new_w) // 2
    off_y = diag - new_h - 6 if anchor_bottom else (diag - new_h) // 2
    pad_img[off_y:off_y + new_h, off_x:off_x + new_w] = resized

    center_pivot = (diag // 2, diag - 6) if anchor_bottom else (diag // 2, diag // 2)
    M = cv2.getRotationMatrix2D(center_pivot, angle_deg, 1.0)
    rotated = cv2.warpAffine(
        pad_img, M, (diag, diag), flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)
    )

    top_left_x = int(center_x - center_pivot[0])
    top_left_y = int(center_y - center_pivot[1])

    f_h, f_w = frame.shape[:2]
    x1 = max(0, top_left_x)
    y1 = max(0, top_left_y)
    x2 = min(f_w, top_left_x + diag)
    y2 = min(f_h, top_left_y + diag)
    if x2 <= x1 or y2 <= y1:
        return

    ox1, oy1 = x1 - top_left_x, y1 - top_left_y
    ox2, oy2 = ox1 + (x2 - x1), oy1 + (y2 - y1)

    overlay_crop = rotated[oy1:oy2, ox1:ox2]
    alpha = (overlay_crop[:, :, 3:4].astype(np.float32)) / 255.0
    bg = frame[y1:y2, x1:x2].astype(np.float32)
    fg = overlay_crop[:, :, :3].astype(np.float32)
    frame[y1:y2, x1:x2] = (alpha * fg + (1.0 - alpha) * bg).astype(np.uint8)
