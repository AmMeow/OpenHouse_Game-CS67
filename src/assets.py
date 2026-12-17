"""Manifest-driven Pixel Art Asset Manager for Pygame-CE (Art-Team ready)."""

import json
import os
import pygame
from src.config import CANVAS_WIDTH, CANVAS_HEIGHT

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST_PATH = os.path.join(PROJECT_ROOT, "assets", "manifest.json")


class AssetManager:
    def __init__(self, manifest_path: str = MANIFEST_PATH):
        self.manifest_path = manifest_path
        self.manifest = {}
        self.pixel_art_mode = True
        self.surfaces = {}

    def load(self):
        if os.path.exists(self.manifest_path):
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                self.manifest = json.load(f)
        self.pixel_art_mode = bool(self.manifest.get("pixel_art_mode", True))
        scale_fn = pygame.transform.scale if self.pixel_art_mode else pygame.transform.smoothscale

        # Background
        bg_cfg = self.manifest.get("background", {}).get("winter_night")
        if bg_cfg:
            surf = self._load_image(bg_cfg["src"], alpha=False)
            if surf is not None:
                self.surfaces["bg"] = scale_fn(surf, (CANVAS_WIDTH, CANVAS_HEIGHT))

        # Boss sprites
        for key, name in (("stage1", "santa1"), ("stage2", "santa2")):
            cfg = self.manifest.get("bosses", {}).get(key)
            if cfg:
                surf = self._load_image(cfg["src"], alpha=True)
                if surf is not None:
                    sz = int(cfg.get("display_size", 240))
                    self.surfaces[name] = scale_fn(surf, (sz, sz))
                    # Pre-generate white hurt-flash tint copy
                    flash = self.surfaces[name].copy()
                    flash.fill((95, 95, 95, 0), special_flags=pygame.BLEND_RGBA_ADD)
                    self.surfaces[f"{name}_hurt"] = flash

        # Projectile & Bonus sprites
        for kind in ("ornament", "homing", "gift", "bonus_gift"):
            cfg = self.manifest.get("projectiles", {}).get(kind)
            if cfg:
                surf = self._load_image(cfg["src"], alpha=True)
                if surf is not None:
                    sz = int(cfg.get("display_size", 42))
                    self.surfaces[kind] = scale_fn(surf, (sz, sz))

    def _load_image(self, rel_path: str, alpha: bool = True):
        full = os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
        if not os.path.exists(full):
            return None
        try:
            img = pygame.image.load(full)
            return img.convert_alpha() if alpha else img.convert()
        except Exception:
            return None

    def get(self, key: str):
        return self.surfaces.get(key)
