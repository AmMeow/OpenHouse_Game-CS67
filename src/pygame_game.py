"""60 FPS Pygame-CE Pixel-Art Renderer & Controller for Doodle Blade: Christmas Boss Battle.

- Single-process Zero-Hop latency with MediaPipe (no WebSocket jitter!)
- Manifest-driven Pixel Art Sprites (`assets/manifest.json`)
- Optional translucent webcam overlay behind the snowy night scene (toggle with [V])
- Full headless screenshot support (`SDL_VIDEODRIVER=dummy`) for Automated Visual QA
"""

import math
import os
import random
import time
import cv2
import numpy as np
import pygame

from src.config import (
    CANVAS_WIDTH,
    CANVAS_HEIGHT,
    WINDOW_TITLE,
    MAX_BATTLE_TIME,
    STATE_TITLE,
    STATE_FORGE,
    STATE_GRIP,
    STATE_AWAKEN,
    STATE_BATTLE,
    STATE_PHOTO,
    STATE_VICTORY,
    STATE_GAMEOVER,
    STATE_ADMIN_LB,
    ELEMENTS,
    FORGE_PALETTE,
    RGB_WHITE,
    RGB_GOLD,
    RGB_YELLOW,
    RGB_CYAN,
    RGB_CRIMSON,
    RGB_RED,
    RGB_GREEN,
    RGB_GRAY,
    RGB_ORANGE,
    RGB_PURPLE,
)
from src.assets import AssetManager
from src.audio import MusicManager
from src.entities.boss import BonusGift
from src.entities.effects import Particle, FloatingText
from src.game import DoodleBladeGame
from src.leaderboard import DEFAULT_SCORES_PATH
from src.physics import compute_weapon_center_for_grip, transform_shape_points, swept_shape_hits_circle
from src.tracking.base import TrackingFrame
from src.ui.pygame_ui import (
    RANK_COLORS,
    PROJECT_ROOT,
    load_cached_thumb,
    draw_text,
    draw_rank_badge_text,
    draw_arcade_panel,
    draw_pixel_button,
    draw_bar,
    draw_leaderboard_panel,
    format_mmss,
)


def bgra_to_pygame_surface(bgra: np.ndarray, pixel_block: int = 4) -> pygame.Surface:
    """Convert BGRA weapon sprite to authentic chunky 8-bit pixel-art Pygame surface."""
    rgba = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGBA)
    h, w = rgba.shape[:2]
    # Pixelate drawn weapon onto crisp 8-bit grid with hard 1-bit alpha!
    gw = max(8, w // pixel_block)
    gh = max(8, h // pixel_block)
    small = cv2.resize(rgba, (gw, gh), interpolation=cv2.INTER_NEAREST)
    small[:, :, 3] = np.where(small[:, :, 3] > 90, 255, 0).astype(np.uint8)
    pix = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    return pygame.image.frombuffer(pix.tobytes(), (w, h), "RGBA").convert_alpha()


def bgr_to_pygame_surface(bgr: np.ndarray, alpha: int = 255) -> pygame.Surface:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    surf = pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB").convert()
    if alpha < 255:
        surf.set_alpha(alpha)
    return surf


class PygameDoodleBlade:
    def __init__(self, sound_enabled: bool = True, leaderboard_path: str = DEFAULT_SCORES_PATH, headless: bool = False):
        if not pygame.get_init():
            pygame.init()
        if headless:
            self.screen = pygame.display.set_mode((CANVAS_WIDTH, CANVAS_HEIGHT))
        else:
            self.screen = pygame.display.set_mode((CANVAS_WIDTH, CANVAS_HEIGHT))
            pygame.display.set_caption(WINDOW_TITLE)

        self.canvas = pygame.Surface((CANVAS_WIDTH, CANVAS_HEIGHT))
        self.assets = AssetManager()
        self.assets.load()

        self.headless = headless
        self.fullscreen = False
        self.show_hitboxes = False
        self.master_volume = 0.70
        self.game = DoodleBladeGame(sound_enabled=sound_enabled, leaderboard_path=leaderboard_path)
        self.music = MusicManager(enabled=(sound_enabled and not headless))
        self.set_master_volume(self.master_volume)
        self.music.play_track("bgm_menu")
        # bg_mode: 0 = Clear Camera Only (Default, crisp like original), 1 = Camera + Soft Winter Scene, 2 = Winter Scene Only
        self.bg_mode = 0
        self._last_ui_click = -10.0
        self._last_hand_angle = 0.0
        self._prev_weapon_world_pts = None
        self._cached_weapon_ref = None
        self._weapon_surface = None
        self._snap_requested = False
        self._photo_is_victory = True
        self._victory_photo_surface = None
        self.confirm_clear_open = False
        self.lb_scroll_offset = 0
        # Hidden F3 Admin Leaderboard Manager state
        self.admin_selected_idx = 0
        self.admin_scroll = 0
        self.admin_active_field = "name"
        self.admin_form = {}
        self.admin_status_msg = ""
        self.admin_confirm_delete = False
        bg = self.assets.get("bg")
        if bg is not None:
            self._soft_bg = bg.copy()
            self._soft_bg.set_alpha(80)
        else:
            self._soft_bg = None
        self._dim_overlay = pygame.Surface((CANVAS_WIDTH, CANVAS_HEIGHT), pygame.SRCALPHA)
        self._dim_overlay.fill((16, 14, 24, 115))

    def set_master_volume(self, vol: float):
        self.master_volume = round(max(0.0, min(1.0, float(vol))), 2)
        self.music.set_volume(self.master_volume)
        self.game.sound.set_volume(self.master_volume)

    def _ensure_weapon_surface(self):
        w = self.game.custom_weapon
        if w is None:
            self._weapon_surface = None
            self._cached_weapon_ref = None
            return
        if w is not self._cached_weapon_ref:
            self._weapon_surface = bgra_to_pygame_surface(w.sprite_rgba)
            self._cached_weapon_ref = w

    def _admin_load_selected(self):
        entries = self.game.leaderboard.entries
        if not entries:
            self.admin_selected_idx = -1
            self.admin_form = {}
            return
        self.admin_selected_idx = max(0, min(self.admin_selected_idx, len(entries) - 1))
        e = entries[self.admin_selected_idx]
        self.admin_form = {
            "name": str(e.get("name", "PLAYER")),
            "score": str(int(e.get("score", 0))),
            "time": str(e.get("time_sec", 0.0)),
            "element": str(e.get("element", "FIRE")),
            "stage": int(e.get("stage", 1)),
            "hide_photo": bool(e.get("hide_photo", False)),
            "hide_weapon": bool(e.get("hide_weapon", False)),
        }

    def _open_admin_lb(self):
        self.confirm_clear_open = False
        self.admin_scroll = 0
        self.admin_selected_idx = 0
        self.admin_active_field = "name"
        self.admin_status_msg = ""
        self.admin_confirm_delete = False
        self._admin_load_selected()
        self.game.state = STATE_ADMIN_LB
        self.game.state_elapsed = 0.0

    def _admin_handle_click(self, pos):
        px, py = pos
        entries = self.game.leaderboard.entries
        # If Delete Confirmation Modal is open, ONLY handle Confirm / Cancel!
        if self.admin_confirm_delete:
            if 440 <= px <= 625 and 392 <= py <= 444:
                if self.game.leaderboard.delete_entry(self.admin_selected_idx):
                    self.admin_status_msg = "ลบรายการแล้ว!"
                    self._admin_load_selected()
                self.admin_confirm_delete = False
            elif 655 <= px <= 840 and 392 <= py <= 444:
                self.admin_confirm_delete = False
            return
        # Left list rows: x=68..580, y=140 + i*66 (7 rows visible)
        if 68 <= px <= 580 and 140 <= py <= 602:
            row_i = (py - 140) // 66
            idx = self.admin_scroll + row_i
            if 0 <= idx < len(entries):
                self.admin_selected_idx = idx
                self._admin_load_selected()
                self.admin_status_msg = ""
            return
        # Left list scroll Up/Down: y=608..642
        if 68 <= px <= 168 and 606 <= py <= 642:
            self.admin_scroll = max(0, self.admin_scroll - 1)
            return
        if 480 <= px <= 580 and 606 <= py <= 642:
            self.admin_scroll = min(max(0, len(entries) - 7), self.admin_scroll + 1)
            return

        # Right column Close button (always clickable): x=1040..1208, y=584..634
        if 1040 <= px <= 1208 and 584 <= py <= 634:
            self.game.return_to_title()
            return

        if not self.admin_form or self.admin_selected_idx < 0:
            return

        # Editable text fields (x=660..1200)
        if 660 <= px <= 1200 and 164 <= py <= 206:
            self.admin_active_field = "name"
        elif 660 <= px <= 920 and 246 <= py <= 288:
            self.admin_active_field = "score"
        elif 940 <= px <= 1200 and 246 <= py <= 288:
            self.admin_active_field = "time"
        # Element cycle button: (660, 326, 260, 44)
        elif 660 <= px <= 920 and 326 <= py <= 370:
            order = ["FIRE", "ICE", "THUNDER", "TOXIC"]
            cur = self.admin_form.get("element", "FIRE")
            self.admin_form["element"] = order[(order.index(cur) + 1) % len(order)] if cur in order else "FIRE"
        # Stage toggle button: (940, 326, 260, 44)
        elif 940 <= px <= 1200 and 326 <= py <= 370:
            self.admin_form["stage"] = 2 if self.admin_form.get("stage", 1) == 1 else 1
        # Hide Photo toggle: (660, 404, 260, 48)
        elif 660 <= px <= 920 and 404 <= py <= 452:
            self.admin_form["hide_photo"] = not self.admin_form.get("hide_photo", False)
        # Hide Weapon toggle: (940, 404, 260, 48)
        elif 940 <= px <= 1200 and 404 <= py <= 452:
            self.admin_form["hide_weapon"] = not self.admin_form.get("hide_weapon", False)
        # Save button: (660, 584, 185, 50)
        elif 660 <= px <= 845 and 584 <= py <= 634:
            self._admin_save_form()
        # Delete button: (860, 584, 165, 50) -> open confirmation modal!
        elif 860 <= px <= 1025 and 584 <= py <= 634:
            if 0 <= self.admin_selected_idx < len(entries):
                self.admin_confirm_delete = True

    def _admin_save_form(self):
        if not self.admin_form or self.admin_selected_idx < 0:
            return
        try:
            score_val = int(self.admin_form.get("score", "0") or "0")
        except ValueError:
            score_val = 0
        try:
            time_val = float(self.admin_form.get("time", "0") or "0")
        except ValueError:
            time_val = 0.0
        ok = self.game.leaderboard.update_entry(
            index=self.admin_selected_idx,
            name=self.admin_form.get("name", "PLAYER"),
            score=score_val,
            element=self.admin_form.get("element", "FIRE"),
            stage=self.admin_form.get("stage", 1),
            time_sec=time_val,
            hide_photo=self.admin_form.get("hide_photo", False),
            hide_weapon=self.admin_form.get("hide_weapon", False),
        )
        if ok:
            self.admin_status_msg = "บันทึกการแก้ไขแล้ว!"
            self._admin_load_selected()

    def handle_pygame_event(self, event) -> bool:
        """Translate Pygame events to game state. Returns False on quit."""
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.game.mouse_pos = event.pos
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.game.mouse_pos = event.pos
            self.game.mouse_down = True
            if self.game.state == STATE_ADMIN_LB:
                self._admin_handle_click(event.pos)
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.game.mouse_down = False
        elif event.type == pygame.MOUSEWHEEL:
            if self.game.state == STATE_TITLE:
                max_off = max(0, len(self.game.leaderboard.entries) - 5)
                self.lb_scroll_offset = max(0, min(max_off, self.lb_scroll_offset - event.y))
            elif self.game.state == STATE_ADMIN_LB:
                max_off = max(0, len(self.game.leaderboard.entries) - 7)
                self.admin_scroll = max(0, min(max_off, self.admin_scroll - event.y))
        elif event.type == pygame.KEYDOWN:
            # --- Hidden Admin Hotkeys (work from ANY state!) ---
            if event.key == pygame.K_F1:
                self.confirm_clear_open = False
                self.admin_confirm_delete = False
                self.lb_scroll_offset = 0
                self.game.return_to_title()
                return True
            if event.key == pygame.K_F2:
                self.show_hitboxes = not self.show_hitboxes
                return True
            if event.key == pygame.K_F3:
                self.admin_confirm_delete = False
                if self.game.state == STATE_ADMIN_LB:
                    self.game.return_to_title()
                else:
                    self._open_admin_lb()
                return True

            # Handle Admin Leaderboard Manager keyboard input
            if self.game.state == STATE_ADMIN_LB:
                if self.admin_confirm_delete:
                    if event.key in (pygame.K_y, pygame.K_RETURN, pygame.K_KP_ENTER):
                        if self.game.leaderboard.delete_entry(self.admin_selected_idx):
                            self.admin_status_msg = "ลบรายการแล้ว!"
                            self._admin_load_selected()
                        self.admin_confirm_delete = False
                    elif event.key in (pygame.K_n, pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        self.admin_confirm_delete = False
                    return True
                if event.key == pygame.K_ESCAPE:
                    self.game.return_to_title()
                elif event.key == pygame.K_TAB:
                    fields = ["name", "score", "time"]
                    self.admin_active_field = fields[(fields.index(self.admin_active_field) + 1) % len(fields)]
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._admin_save_form()
                elif event.key == pygame.K_UP and self.game.leaderboard.entries:
                    self.admin_selected_idx = max(0, self.admin_selected_idx - 1)
                    self.admin_scroll = min(self.admin_scroll, self.admin_selected_idx)
                    self._admin_load_selected()
                elif event.key == pygame.K_DOWN and self.game.leaderboard.entries:
                    self.admin_selected_idx = min(len(self.game.leaderboard.entries) - 1, self.admin_selected_idx + 1)
                    if self.admin_selected_idx >= self.admin_scroll + 7:
                        self.admin_scroll = self.admin_selected_idx - 6
                    self._admin_load_selected()
                elif event.key == pygame.K_BACKSPACE and self.admin_form:
                    f = self.admin_active_field
                    self.admin_form[f] = self.admin_form.get(f, "")[:-1]
                elif event.unicode and len(event.unicode) == 1 and self.admin_form:
                    ch = event.unicode
                    f = self.admin_active_field
                    if f == "name" and (ch.isalnum() or ch in (" ", "_", "-")) and len(self.admin_form["name"]) < 10:
                        self.admin_form["name"] += ch.upper()
                    elif f == "score" and ch.isdigit() and len(self.admin_form["score"]) < 7:
                        self.admin_form["score"] += ch
                    elif f == "time" and (ch.isdigit() or (ch == "." and "." not in self.admin_form["time"])) and len(self.admin_form["time"]) < 6:
                        self.admin_form["time"] += ch
                return True

            # Handle Forge Clear Confirmation Dialog keys first
            if self.game.state == STATE_FORGE and self.confirm_clear_open:
                if event.key in (pygame.K_y, pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.game.reset_forge()
                    self.confirm_clear_open = False
                elif event.key in (pygame.K_n, pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self.confirm_clear_open = False
                return True
            if self.game.state == STATE_FORGE and event.key == pygame.K_c:
                self.confirm_clear_open = True
                return True
            if self.game.state == STATE_TITLE:
                max_off = max(0, len(self.game.leaderboard.entries) - 5)
                if event.key == pygame.K_UP:
                    self.lb_scroll_offset = max(0, self.lb_scroll_offset - 1)
                    return True
                if event.key == pygame.K_DOWN:
                    self.lb_scroll_offset = min(max_off, self.lb_scroll_offset + 1)
                    return True
            if event.key == pygame.K_ESCAPE:
                return False
            # Master Volume shortcuts: [-] and [=]/[+] (outside name entry)
            if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS) and not (
                self.game.state in (STATE_VICTORY, STATE_GAMEOVER) and not self.game.score_submitted
            ):
                self.set_master_volume(self.master_volume - 0.10)
                return True
            if event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS) and not (
                self.game.state in (STATE_VICTORY, STATE_GAMEOVER) and not self.game.score_submitted
            ):
                self.set_master_volume(self.master_volume + 0.10)
                return True
            # Toggle Fullscreen with [F] (outside name entry)
            if event.key == pygame.K_f and not self.headless and not (
                self.game.state in (STATE_VICTORY, STATE_GAMEOVER) and not self.game.score_submitted
            ):
                self.fullscreen = not self.fullscreen
                flags = (pygame.FULLSCREEN | pygame.SCALED) if self.fullscreen else 0
                self.screen = pygame.display.set_mode((CANVAS_WIDTH, CANVAS_HEIGHT), flags)
                return True
            if event.key == pygame.K_TAB:
                return self.game.handle_key(9)
            # Toggle BGM mute with [M] (outside name entry)
            if event.key == pygame.K_m and not (
                self.game.state in (STATE_VICTORY, STATE_GAMEOVER) and not self.game.score_submitted
            ):
                self.music.toggle_mute()
                return True
            # Cycle background camera mode with [V] (outside name entry)
            if event.key == pygame.K_v and not (
                self.game.state in (STATE_VICTORY, STATE_GAMEOVER) and not self.game.score_submitted
            ):
                self.bg_mode = (self.bg_mode + 1) % 3
                return True
            if event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER:
                return self.game.handle_key(13)
            if event.key == pygame.K_BACKSPACE:
                return self.game.handle_key(8)
            if event.key == pygame.K_SPACE:
                if self.game.state == STATE_PHOTO:
                    self._snap_requested = True
                    return True
                return self.game.handle_key(ord(" "))
            if event.unicode and len(event.unicode) == 1 and 32 <= ord(event.unicode) <= 126:
                return self.game.handle_key(ord(event.unicode))
        return True

    def update_and_render(self, raw_bgr_frame, tracking: TrackingFrame, dt: float) -> pygame.Surface:
        """Advance core logic (without OpenCV rendering overhead) and render crisp 60 FPS Pygame-CE frame."""
        dt = max(0.001, min(float(dt), 0.1))
        g = self.game
        g.elapsed_time += dt
        g.state_elapsed += dt
        now = g.elapsed_time

        for flake in g.snowflakes:
            flake.update(dt)

        index_pos, is_pinching, hand_angle = g._resolve_input(tracking)
        self._last_hand_angle = hand_angle

        # Check Top-Left Master Volume Slider interaction (everywhere except FORGE)
        if g.state != STATE_FORGE:
            self._update_volume_slider(index_pos, is_pinching, now)

        # --- State Logic Updates ---
        if g.state == STATE_TITLE:
            self._update_title_buttons(index_pos, is_pinching, now)
        elif g.state == STATE_FORGE:
            self._update_forge(index_pos, is_pinching, now)
        elif g.state == STATE_GRIP:
            self._update_grip(index_pos, is_pinching, now)
        elif g.state == STATE_AWAKEN:
            if g.state_elapsed >= 2.6:
                g.state = STATE_BATTLE
                g.state_elapsed = 0.0
                g.last_boss_attack_time = now
                g.next_gift_time = now + 6.5
        elif g.state == STATE_BATTLE:
            g.battle_time += dt
            self._update_battle(index_pos, hand_angle, dt, now)
        elif g.state == STATE_PHOTO:
            g.photo_countdown = max(0.0, g.photo_countdown - dt)
            # 0.5s grace period so accidental clicks/pinches right as battle ends don't skip Photo Booth!
            if g.state_elapsed >= 0.50 and g.hand_detected and index_pos and (is_pinching or g.mouse_down):
                px, py = index_pos
                if 500 <= px <= 780 and 624 <= py <= 676:
                    self._snap_requested = True
        elif g.state in (STATE_VICTORY, STATE_GAMEOVER):
            self._update_end_buttons(index_pos, is_pinching, now)

        # Particles & FloatingText updates
        g.particles = [p for p in g.particles if p.update(dt)]
        alive_ft = []
        for ft in g.floating_texts:
            if ft.update(dt):
                if g.state == STATE_BATTLE and ft.y < 145:
                    ft.y = 145
                alive_ft.append(ft)
        g.floating_texts = alive_ft
        g.thunder_bolts = [(pts, exp) for (pts, exp) in g.thunder_bolts if now < exp]

        # Auto-switch BGM track based on current state & boss stage
        if g.state == STATE_BATTLE:
            self.music.play_track("bgm_boss2" if g.boss.form == 2 else "bgm_boss1")
        elif g.state in (STATE_VICTORY, STATE_PHOTO):
            self.music.play_track("bgm_victory")
        else:
            self.music.play_track("bgm_menu")

        # --- Render to Pygame Surface ---
        surf = self.canvas
        bg_surf = self.assets.get("bg")

        if raw_bgr_frame is not None and self.bg_mode in (0, 1):
            # Crisp, clear webcam feed (just like the original!)
            cam_resized = cv2.resize(raw_bgr_frame, (CANVAS_WIDTH, CANVAS_HEIGHT))
            surf.blit(bgr_to_pygame_surface(cam_resized, alpha=255), (0, 0))
            if self.bg_mode == 0:
                surf.blit(self._dim_overlay, (0, 0))
            elif self._soft_bg is not None:
                surf.blit(self._soft_bg, (0, 0))
        elif bg_surf is not None:
            surf.blit(bg_surf, (0, 0))
            surf.blit(self._dim_overlay, (0, 0))
        else:
            surf.fill((16, 19, 34))

        # Fine Pixel Snowflakes (2-3px)
        for flake in g.snowflakes:
            sz = max(2, min(3, flake.radius))
            pygame.draw.rect(surf, (250, 248, 240), (int(flake.x), int(flake.y), sz, sz))

        # 8-Bit Blinking Christmas String Lights across top edge
        self._render_christmas_lights(surf, now)

        if g.state == STATE_TITLE:
            self._render_title(surf, index_pos)
        elif g.state == STATE_FORGE:
            self._render_forge(surf, index_pos, is_pinching)
        elif g.state == STATE_GRIP:
            self._render_grip(surf, index_pos, is_pinching, now)
        elif g.state == STATE_AWAKEN:
            self._render_awaken(surf)
        elif g.state == STATE_BATTLE:
            self._render_battle(surf, index_pos, hand_angle, now)
        elif g.state == STATE_PHOTO:
            self._render_photo_booth(surf, raw_bgr_frame, index_pos, hand_angle, now)
        elif g.state in (STATE_VICTORY, STATE_GAMEOVER):
            self._render_end_screen(surf)
        elif g.state == STATE_ADMIN_LB:
            self._render_admin_lb(surf)

        # Pixel Particles
        for p in g.particles:
            alpha = max(0.0, p.life / p.max_life)
            sz = max(2, int(p.radius * 2 * alpha))
            rgb = (p.color[2], p.color[1], p.color[0])
            pygame.draw.rect(surf, rgb, (int(p.x - sz // 2), int(p.y - sz // 2), sz, sz))

        # Floating Damage Texts
        for ft in g.floating_texts:
            alpha = max(0.0, 1.0 - (ft.elapsed / ft.duration))
            r, gr, b = ft.color
            col = (int(r * alpha), int(gr * alpha), int(b * alpha))
            draw_text(surf, ft.text, (ft.x, ft.y), size=ft.font_size, color=col, align="center")

        # Top-Left 8-Bit Master Volume Slider (shown on TITLE, BATTLE, VICTORY, GAMEOVER)
        if g.state not in (STATE_FORGE, STATE_PHOTO, STATE_ADMIN_LB):
            self._render_volume_slider(surf)

        # Gentle Screen Shake (battle only)
        ox, oy = 0, 0
        if g.shake_timer > 0 and g.state == STATE_BATTLE:
            g.shake_timer = max(0.0, g.shake_timer - dt)
            ox = random.randint(-g.shake_intensity, g.shake_intensity)
            oy = random.randint(-g.shake_intensity, g.shake_intensity)

        self.screen.fill((8, 10, 18))
        self.screen.blit(surf, (ox, oy))
        return self.screen

    # -------------------- LOGIC HELPERS --------------------
    def _can_ui_click(self, now: float) -> bool:
        if now - self._last_ui_click >= 0.35:
            self._last_ui_click = now
            return True
        return False

    def _update_volume_slider(self, index_pos, is_pinching, now: float):
        """Interactive 8-bit Master Volume widget at top-left (18, 18, 226, 36)."""
        g = self.game
        if not (g.hand_detected and index_pos and (is_pinching or g.mouse_down)):
            return
        px, py = index_pos
        if not (18 <= px <= 244 and 18 <= py <= 54):
            return
        # [-] button: x=68..92
        if 66 <= px <= 94:
            if self._can_ui_click(now):
                self.set_master_volume(self.master_volume - 0.10)
        # [+] button: x=212..238
        elif 210 <= px <= 240:
            if self._can_ui_click(now):
                self.set_master_volume(self.master_volume + 0.10)
        # Slider bar drag/click: x=98..206
        elif 96 <= px <= 208:
            ratio = (px - 98.0) / 108.0
            self.set_master_volume(round(ratio * 10) / 10.0)

    def _render_volume_slider(self, surf):
        """Compact 8-bit Master Volume bar in top-left corner."""
        x, y, w, h = 18, 18, 226, 36
        draw_arcade_panel(surf, (x, y, w, h), bg_rgba=(14, 16, 30, 220), border_col=(90, 100, 130), corner_col=RGB_GOLD, corner_len=6)
        vol_col = RGB_GRAY if (self.music.muted or self.master_volume <= 0.01) else RGB_GOLD
        draw_text(surf, "VOL", (x + 12, y + h // 2), size=15, color=vol_col, align="midleft")
        # [-] button
        pygame.draw.rect(surf, (38, 44, 68), (x + 50, y + 7, 22, 22))
        pygame.draw.rect(surf, RGB_GOLD, (x + 50, y + 7, 22, 22), width=2)
        draw_text(surf, "-", (x + 61, y + 18), size=16, color=RGB_WHITE, align="center", shadow=False)
        # 10 segmented volume blocks (x+78 .. x+186)
        filled = 0 if self.music.muted else int(round(self.master_volume * 10))
        for i in range(10):
            bx = x + 78 + i * 11
            col = (74, 222, 128) if i < 7 else ((255, 209, 102) if i < 9 else (239, 68, 68))
            pygame.draw.rect(surf, col if i < filled else (28, 32, 48), (bx, y + 10, 8, 16))
        # [+] button
        pygame.draw.rect(surf, (38, 44, 68), (x + 194, y + 7, 22, 22))
        pygame.draw.rect(surf, RGB_GOLD, (x + 194, y + 7, 22, 22), width=2)
        draw_text(surf, "+", (x + 205, y + 18), size=16, color=RGB_WHITE, align="center", shadow=False)

    def _update_title_buttons(self, index_pos, is_pinching, now):
        g = self.game
        if not (g.hand_detected and index_pos and (is_pinching or g.mouse_down)):
            return
        cx = 48 + 350
        px, py = index_pos
        # Difficulty toggle button rect: (cx - 160, 466, 320, 42)
        if cx - 160 <= px <= cx + 160 and 466 <= py <= 508:
            if self._can_ui_click(now):
                g.toggle_difficulty()
                g.sound.play("shield")
        # Start button rect: (cx - 180, 524, 360, 54)
        elif cx - 180 <= px <= cx + 180 and 524 <= py <= 578:
            if self._can_ui_click(now):
                self.lb_scroll_offset = 0
                g.reset_run()
        # Leaderboard Scroll Up/Down buttons on right panel (x=770..1232, y=76..644 -> ctrl_y=582)
        elif 794 <= px <= 886 and 582 <= py <= 618:
            if self._can_ui_click(now):
                self.lb_scroll_offset = max(0, self.lb_scroll_offset - 1)
        elif 1116 <= px <= 1208 and 582 <= py <= 618:
            if self._can_ui_click(now):
                max_off = max(0, len(g.leaderboard.entries) - 5)
                self.lb_scroll_offset = min(max_off, self.lb_scroll_offset + 1)

    def _update_end_buttons(self, index_pos, is_pinching, now):
        g = self.game
        if not g.score_submitted:
            return
        if not (g.hand_detected and index_pos and (is_pinching or g.mouse_down)):
            return
        cx = 48 + 336
        px, py = index_pos
        if cx - 180 <= px <= cx + 180 and 524 <= py <= 578:
            if self._can_ui_click(now):
                g.return_to_title()

    def _update_forge(self, index_pos, is_pinching, now: float):
        g = self.game
        # If Clear Confirmation Modal is open, only handle Confirm / Cancel buttons!
        if self.confirm_clear_open:
            g.prev_finger_pos = None
            if g.hand_detected and index_pos and (is_pinching or g.mouse_down):
                px, py = index_pos
                # Yes button: (430, 382, 195, 52) | Cancel button: (655, 382, 195, 52)
                if 430 <= px <= 625 and 382 <= py <= 434:
                    if self._can_ui_click(now):
                        g.reset_forge()
                        self.confirm_clear_open = False
                elif 655 <= px <= 850 and 382 <= py <= 434:
                    if self._can_ui_click(now):
                        self.confirm_clear_open = False
            return

        elem_keys = list(ELEMENTS.keys())
        btn_w, btn_h, spacing = 250, 54, 16
        total_btn_w = len(elem_keys) * btn_w + (len(elem_keys) - 1) * spacing
        start_x = (CANVAS_WIDTH - total_btn_w) // 2
        btn_y = 20

        if g.hand_detected and index_pos and (is_pinching or g.mouse_down):
            for i, k in enumerate(elem_keys):
                bx = start_x + i * (btn_w + spacing)
                if bx <= index_pos[0] <= bx + btn_w and btn_y <= index_pos[1] <= btn_y + btn_h:
                    g.current_element = k
                    g.player_max_hp = ELEMENTS[k]["max_hp"]
                    g.player_hp = g.player_max_hp
                    g.set_brush_color(ELEMENTS[k]["color_rgb"], ELEMENTS[k]["color_bgr"])

        gx, gy, guide_w, guide_h = start_x, 86, total_btn_w, 502
        finish_w, finish_h = 224, 52
        finish_x = gx + guide_w - finish_w - 18
        finish_y = gy + guide_h - finish_h - 18
        clear_w, clear_h = 148, 52
        clear_x = finish_x - clear_w - 12
        clear_y = finish_y
        eraser_x, eraser_y, eraser_w, eraser_h = gx + 394, finish_y, 136, 52

        # Check 8-Color Palette Swatches (x = gx + 18, y = 524, 38x38 each)
        in_toolbar = bool(g.hand_detected and index_pos and index_pos[1] >= 510)
        if in_toolbar and (is_pinching or g.mouse_down):
            px, py = index_pos
            for idx, (_cname, c_rgb, c_bgr) in enumerate(FORGE_PALETTE):
                sx = gx + 18 + idx * 46
                sy = 524
                if sx <= px <= sx + 38 and sy <= py <= sy + 38:
                    g.set_brush_color(c_rgb, c_bgr)
            if eraser_x <= px <= eraser_x + eraser_w and eraser_y <= py <= eraser_y + eraser_h:
                if self._can_ui_click(now):
                    g.eraser_mode = not g.eraser_mode

        is_hover_finish = bool(
            g.hand_detected
            and index_pos
            and finish_x <= index_pos[0] <= finish_x + finish_w
            and finish_y <= index_pos[1] <= finish_y + finish_h
        )
        is_hover_clear = bool(
            g.hand_detected
            and index_pos
            and clear_x <= index_pos[0] <= clear_x + clear_w
            and clear_y <= index_pos[1] <= clear_y + clear_h
        )

        if g.hand_detected and index_pos:
            in_canvas = gx + 6 <= index_pos[0] <= gx + guide_w - 6 and gy + 6 <= index_pos[1] <= 508
            if is_pinching and in_canvas and not is_hover_finish and not is_hover_clear:
                if g.prev_finger_pos is not None:
                    if g.eraser_mode:
                        cv2.line(g.draw_canvas, g.prev_finger_pos, index_pos, (0, 0, 0), 34)
                        cv2.circle(g.draw_canvas, index_pos, 17, (0, 0, 0), -1)
                    else:
                        cv2.line(g.draw_canvas, g.prev_finger_pos, index_pos, g.brush_color_bgr, 14)
                        cv2.circle(g.draw_canvas, index_pos, 7, g.brush_color_bgr, -1)
                g.prev_finger_pos = index_pos
            else:
                g.prev_finger_pos = None
        else:
            g.prev_finger_pos = None

        if is_hover_clear and (is_pinching or g.mouse_down):
            if self._can_ui_click(now):
                self.confirm_clear_open = True
        elif is_hover_finish and (is_pinching or g.mouse_down):
            if self._can_ui_click(now):
                g.enter_grip_select()

    def _get_grip_preview_scale(self) -> float:
        w = self.game.custom_weapon
        if w is None:
            return 1.0
        sh, sw = w.sprite_rgba.shape[:2]
        return min(430.0 / max(1, sw), 350.0 / max(1, sh), 1.35)

    def _update_grip(self, index_pos, is_pinching, now: float):
        g = self.game
        if g.custom_weapon is None:
            g.enter_grip_select()
            return
        if not (g.hand_detected and index_pos and (is_pinching or g.mouse_down)):
            return
        px, py = index_pos
        # Pedestal box: (390, 125, 500, 420), center=(640, 335)
        if 398 <= px <= 882 and 133 <= py <= 537:
            sc = self._get_grip_preview_scale()
            sh, sw = g.custom_weapon.sprite_rgba.shape[:2]
            lx = max(-sw / 2.0, min(sw / 2.0, (px - 640.0) / sc))
            ly = max(-sh / 2.0, min(sh / 2.0, (py - 335.0) / sc))
            g.custom_weapon.grip_local = (float(lx), float(ly))
        # Back button: (390, 572, 205, 52)
        elif 390 <= px <= 595 and 572 <= py <= 624:
            if self._can_ui_click(now):
                g.state = STATE_FORGE
                g.state_elapsed = 0.0
        # Confirm button: (615, 572, 275, 52)
        elif 615 <= px <= 890 and 572 <= py <= 624:
            if self._can_ui_click(now):
                g.activate_weapon_and_stats()

    def _update_battle(self, index_pos, hand_angle, dt, now):
        g = self.game
        aim_x, aim_y = g.last_valid_hand_pos
        if g.hand_detected and index_pos:
            aim_x, aim_y = index_pos

        is_hc = g.difficulty == "HARDCORE"
        slow_mod = 0.50 if (g.custom_weapon.element_key == "ICE" and (now - g.last_hit_time) < 2.0) else 1.0
        speed_scale = slow_mod * (1.18 if is_hc else 1.0)
        boss_event = g.boss.update(dt=dt, slow_factor=speed_scale, player_pos=(aim_x, aim_y))
        if boss_event == "LASER_FIRED":
            g.sound.play("laser")
            g.trigger_shake(0.12, 3)

        # Spawn & update floating Bonus Green Gifts!
        if now >= g.next_gift_time and len(g.bonus_gifts) < 1:
            g.bonus_gifts.append(BonusGift())
            g.next_gift_time = now + random.uniform(8.5, 11.5)
        for gift in g.bonus_gifts:
            gift.update(dt)
        g.bonus_gifts = [gf for gf in g.bonus_gifts if gf.alive]

        if g.custom_weapon.element_key == "FIRE" and g.boss_burn_timer > 0:
            g.boss_burn_timer = max(0.0, g.boss_burn_timer - dt)
            if now - g.last_burn_tick >= 0.50:
                g.last_burn_tick = now
                g.boss.take_damage(25)
                g.total_damage_dealt += 25
                g.floating_texts.append(FloatingText("BURN -25", g.boss.cx + random.randint(-45, 45), max(175, g.boss.cy), color=RGB_ORANGE, font_size=20))

        if g.custom_weapon.element_key == "TOXIC" and g.boss_poison_stacks > 0 and now - g.last_poison_tick >= 0.50:
            g.last_poison_tick = now
            p_dmg = g.boss_poison_stacks * 3
            g.boss.take_damage(p_dmg)
            g.total_damage_dealt += p_dmg
            g.floating_texts.append(FloatingText(f"POISON -{p_dmg}", g.boss.cx + random.randint(-35, 35), max(180, g.boss.cy + 30), color=RGB_GREEN, font_size=20))

        if g.custom_weapon.element_key == "ICE" and not g.ice_shield_ready and now - g.last_player_hurt_time >= 3.8:
            g.ice_shield_ready = True
            g.sound.play("shield")

        attack_interval = (1.35 if g.boss.form == 2 else 1.70) * (0.78 if is_hc else 1.0)
        if now - g.last_boss_attack_time >= attack_interval:
            atk_roll = random.random()
            if g.boss.form == 1:
                if atk_roll < 0.35:
                    g.boss.charge_laser(target_x=aim_x)
                elif atk_roll < 0.70:
                    g.boss.shoot_spread(aim_x, aim_y)
                else:
                    g.boss.shoot_homing(aim_x, aim_y)
            else:
                if atk_roll < 0.25:
                    g.boss.shoot_meteor_rain()
                elif atk_roll < 0.45:
                    g.boss.charge_laser(target_x=aim_x)
                elif atk_roll < 0.65:
                    g.boss.shoot_spiral_nova()
                elif atk_roll < 0.85:
                    g.boss.shoot_spread(aim_x, aim_y)
                else:
                    g.boss.shoot_homing(aim_x, aim_y)
            g.last_boss_attack_time = now

        if g.invuln_timer > 0.0:
            g.invuln_timer = max(0.0, g.invuln_timer - dt)

        if g.hand_detected and index_pos:
            hand_center = index_pos
            prev_hand = g.slash_trail[-1] if g.slash_trail else hand_center
            speed = math.hypot(hand_center[0] - prev_hand[0], hand_center[1] - prev_hand[1]) / dt if g.slash_trail else 0.0
            g.slash_trail.append(hand_center)
            if len(g.slash_trail) > 9:
                g.slash_trail.pop(0)

            # Transform exact drawn weapon contour points around player's chosen GRIP point!
            w_cx, w_cy = compute_weapon_center_for_grip(
                hand_center, g.custom_weapon.grip_local, hand_angle, scale=0.72
            )
            cur_world_pts = transform_shape_points(g.custom_weapon.shape_points, w_cx, w_cy, hand_angle, scale=0.72)

            # Exact Drawn-Shape Swept Hitbox vs Boss (anti-tunneling!)
            boss_hit = swept_shape_hits_circle(
                self._prev_weapon_world_pts, cur_world_pts, g.boss.cx, g.boss.cy, g.boss.hitbox_radius, point_pad=10.0
            )
            if boss_hit and speed > 420.0 and (now - g.last_hit_time) >= 0.16:
                g._apply_player_slash(hand_center, g.custom_weapon.element_data["color_bgr"], now)

            # Exact Drawn-Shape Swept Hitbox vs Bonus Green Gift (+15 HP + 500 Score + +1 Combo!)
            for gift in g.bonus_gifts:
                if gift.alive and speed > 260.0 and swept_shape_hits_circle(
                    self._prev_weapon_world_pts, cur_world_pts, gift.x, gift.y, gift.radius + 10.0, point_pad=8.0
                ):
                    gift.alive = False
                    heal_amt = 15
                    g.player_hp = min(g.player_max_hp, g.player_hp + heal_amt)
                    g.bonus_score += 500
                    g.combo_count += 1
                    g.max_combo = max(g.max_combo, g.combo_count)
                    g.sound.play("bonus")
                    g.floating_texts.append(FloatingText("BONUS +500  +15 HP!", gift.x, gift.y - 20, color=RGB_GREEN, font_size=22))
                    for _ in range(14):
                        g.particles.append(Particle(gift.x, gift.y, random.uniform(-220, 220), random.uniform(-220, 220), (80, 240, 90), radius=5, life=0.5))

            self._prev_weapon_world_pts = cur_world_pts

            # Fair Bullet-Hell Core Hurtbox (6px) + i-frames (0.8s) + GRAZE (+50)
            core_r = 6
            dmg_mult = 1.25 if is_hc else 1.0
            for proj in g.boss.projectiles:
                if not proj.alive:
                    continue
                p_dist = math.hypot(hand_center[0] - proj.x, hand_center[1] - proj.y)
                if p_dist < (proj.radius + core_r):
                    proj.alive = False
                    base_d = 14 if proj.is_homing else (16 if proj.is_meteor else 10)
                    p_dmg = int(round(base_d * dmg_mult))
                    g._apply_player_damage(p_dmg, hand_center, now, label=f"-{p_dmg} HP")
                elif not proj.grazed and p_dist < (proj.radius + 36):
                    proj.grazed = True
                    g.bonus_score += 50
                    g.graze_count += 1
                    g.sound.play("graze")
                    g.floating_texts.append(FloatingText("GRAZE +50", hand_center[0], hand_center[1] - 34, color=RGB_CYAN, font_size=18, duration=0.55))
                    for _ in range(5):
                        g.particles.append(Particle(hand_center[0], hand_center[1], random.uniform(-160, 160), random.uniform(-160, 160), (245, 215, 0), radius=4, life=0.3))

            if g.boss.laser_state == "FIRING":
                for lx in g.boss.laser_targets:
                    if abs(hand_center[0] - lx) < (g.boss.laser_beam_w // 2) and now - g.last_laser_tick >= 0.35:
                        g.last_laser_tick = now
                        l_dmg = int(round(16 * dmg_mult))
                        g._apply_player_damage(l_dmg, hand_center, now, label=f"LASER -{l_dmg}")
        else:
            g.slash_trail.clear()
            self._prev_weapon_world_pts = None

        if g.boss.hp <= 0:
            if g.boss.form == 1:
                g.boss.transform_to_form2()
                heal = int(g.player_max_hp * 0.45)
                g.player_hp = min(g.player_max_hp, g.player_hp + heal)
                g.sound.play("fanfare")
                g.trigger_shake(0.18, 5)
                g.floating_texts.append(FloatingText("STAGE 2! KRAMPUS SANTA", CANVAS_WIDTH // 2, 290, color=RGB_GOLD, font_size=28, duration=2.0))
                g.floating_texts.append(FloatingText(f"+{heal} HP", 180, CANVAS_HEIGHT - 105, color=RGB_GREEN, font_size=22, duration=1.5))
            else:
                # Save weapon thumbnail & enter Victory Photo Booth!
                self._save_weapon_thumbnail()
                self._victory_photo_surface = None
                self._snap_requested = False
                self._photo_is_victory = True
                g.floating_texts.clear()
                g.particles.clear()
                g.photo_countdown = 5.0
                g.state = STATE_PHOTO
                g.state_elapsed = 0.0
                g.sound.play("fanfare")
        elif g.player_hp <= 0 or g.battle_time >= MAX_BATTLE_TIME:
            if g.battle_time >= MAX_BATTLE_TIME:
                g.time_up = True
            self._save_weapon_thumbnail()
            self._victory_photo_surface = None
            self._snap_requested = False
            self._photo_is_victory = False
            g.floating_texts.clear()
            g.particles.clear()
            g.photo_countdown = 5.0
            g.state = STATE_PHOTO
            g.state_elapsed = 0.0

    # -------------------- RENDERERS --------------------
    def _render_christmas_lights(self, surf, now: float):
        """8-Bit blinking holiday string lights across the very top edge."""
        pygame.draw.rect(surf, (30, 42, 34), (0, 2, CANVAS_WIDTH, 3))
        bulb_colors = [(239, 68, 68), (255, 209, 102), (74, 222, 128), (92, 225, 230)]
        phase = int(now * 2.5) % 2
        for idx, bx in enumerate(range(20, CANVAS_WIDTH, 44)):
            lit = (idx + phase) % 2 == 0
            base_c = bulb_colors[idx % len(bulb_colors)]
            col = base_c if lit else (base_c[0] // 3, base_c[1] // 3, base_c[2] // 3)
            pygame.draw.rect(surf, col, (bx, 5, 8, 8))
            if lit:
                pygame.draw.rect(surf, RGB_WHITE, (bx + 2, 7, 2, 2))

    def _render_title(self, surf, index_pos=None):
        g = self.game
        draw_arcade_panel(surf, (48, 76, 700, 568), border_col=(230, 57, 70), corner_col=RGB_GOLD)
        draw_arcade_panel(surf, (770, 76, 462, 568), border_col=RGB_GOLD, corner_col=(230, 57, 70))

        cx = 48 + 350
        draw_text(surf, "OPEN HOUSE CS67  •  8-BIT ARCADE", (cx, 118), size=16, color=RGB_GOLD, align="center")
        draw_text(surf, "DOODLE BLADE", (cx, 166), size=48, color=RGB_GOLD, align="center")
        draw_text(surf, "CHRISTMAS BOSS BATTLE", (cx, 214), size=24, color=RGB_CYAN, align="center")

        santa_preview = self.assets.get("santa1")
        if santa_preview is not None:
            bounce = int(math.sin(g.elapsed_time * 5.0) * 4)
            mini = pygame.transform.scale(santa_preview, (112, 112))
            surf.blit(mini, mini.get_rect(center=(cx, 294 + bounce)))

        tips = [
            "1. วาดอาวุธกลางอากาศ + ฟันกล่องเขียวโบนัสฮีล +15 HP",
            "2. หลบเฉียดกระสุนได้ GRAZE +50 • สะสม COMBO คะแนนพุ่ง",
            "3. แตะปุ่มด้วยมือ/เมาส์ หรือกดคีย์บอร์ดเล่นได้ทันที",
        ]
        for i, line in enumerate(tips):
            draw_text(surf, line, (92, 362 + i * 33), size=18, color=RGB_WHITE)

        # Difficulty Toggle Button (NORMAL vs HARDCORE x1.5)
        is_hc = g.difficulty == "HARDCORE"
        d_label = "โหมด: ยาก (คะแนน x1.5)" if is_hc else "โหมด: ปกติ"
        d_bg = (185, 28, 28) if is_hc else (30, 58, 138)
        draw_pixel_button(surf, (cx - 160, 466, 320, 42), d_label, bg_col=d_bg, border_col=RGB_GOLD if is_hc else RGB_CYAN, font_size=18)

        # 8-Bit Beveled Start CTA Button
        draw_pixel_button(surf, (cx - 180, 524, 360, 54), "เริ่มเกม!", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=26)
        draw_text(surf, "[V] สลับกล้อง  •  [M] ปิดเสียง  •  [-/+] ปรับเสียง  •  [F] เต็มจอ", (cx, 608), size=14, color=RGB_GRAY, align="center")

        draw_leaderboard_panel(
            surf,
            (770, 76, 462, 568),
            g.leaderboard.entries,
            elapsed=g.elapsed_time,
            scroll_offset=self.lb_scroll_offset,
            scrollable=True,
        )

        if g.hand_detected and index_pos:
            px, py = int(index_pos[0]), int(index_pos[1])
            pygame.draw.rect(surf, RGB_GOLD, (px - 10, py - 10, 20, 20), width=3)
            pygame.draw.rect(surf, RGB_WHITE, (px - 3, py - 3, 6, 6))

    def _render_forge(self, surf, index_pos, is_pinching):
        g = self.game
        elem_keys = list(ELEMENTS.keys())
        btn_w, btn_h, spacing = 250, 54, 16
        total_btn_w = len(elem_keys) * btn_w + (len(elem_keys) - 1) * spacing
        start_x = (CANVAS_WIDTH - total_btn_w) // 2
        btn_y = 20

        for i, k in enumerate(elem_keys):
            bx = start_x + i * (btn_w + spacing)
            data = ELEMENTS[k]
            active = g.current_element == k
            bg = (55, 36, 52, 235) if active else (20, 24, 40, 220)
            bcol = data["color_rgb"] if active else (75, 85, 115)
            draw_arcade_panel(surf, (bx, btn_y, btn_w, btn_h), bg_rgba=bg, border_col=bcol, corner_col=bcol, corner_len=10)
            pygame.draw.rect(surf, data["color_rgb"], (bx + 18, btn_y + 18, 18, 18))
            pygame.draw.rect(surf, RGB_WHITE, (bx + 18, btn_y + 18, 18, 18), width=2)
            draw_text(surf, data["btn_text"], (bx + 46, btn_y + btn_h // 2), size=17, color=data["color_rgb"], align="midleft")

        gx, gy, gw, gh = start_x, 86, total_btn_w, 502
        draw_arcade_panel(surf, (gx, gy, gw, gh), bg_rgba=(10, 14, 26, 120), border_col=(90, 100, 130), corner_col=RGB_GOLD, corner_len=20)
        draw_text(surf, "วาดอาวุธของคุณในกรอบนี้ (จีบนิ้ว หรือ ลากเมาส์)", (CANVAS_WIDTH // 2, gy + 24), size=17, color=(190, 200, 220), align="center")

        # Blit drawn weapon strokes cleanly with colorkey
        rgb_canvas = cv2.cvtColor(g.draw_canvas, cv2.COLOR_BGR2RGB)
        draw_surf = pygame.image.frombuffer(rgb_canvas.tobytes(), (CANVAS_WIDTH, CANVAS_HEIGHT), "RGB").convert()
        draw_surf.set_colorkey((0, 0, 0))
        surf.blit(draw_surf, (0, 0))

        # 8-Bit Color Palette Swatches + Eraser [E] + Clear + Finish
        fw, fh = 224, 52
        fx, fy = gx + gw - fw - 18, gy + gh - fh - 18
        cw, ch = 148, 52
        cx_btn, cy_btn = fx - cw - 12, fy
        ex_btn, ey_btn, ew, eh = gx + 394, fy, 136, 52

        for idx, (_cname, c_rgb, _c_bgr) in enumerate(FORGE_PALETTE):
            sx = gx + 18 + idx * 46
            sy = 524
            is_sel = (not g.eraser_mode) and (g.brush_color_rgb == c_rgb)
            pygame.draw.rect(surf, (8, 8, 14), (sx + 3, sy + 3, 38, 38))
            pygame.draw.rect(surf, c_rgb, (sx, sy, 38, 38))
            pygame.draw.rect(surf, RGB_WHITE if is_sel else (45, 52, 75), (sx, sy, 38, 38), width=4 if is_sel else 2)

        e_bg = (56, 189, 248) if g.eraser_mode else (45, 52, 78)
        e_txt = (10, 14, 24) if g.eraser_mode else RGB_WHITE
        draw_pixel_button(surf, (ex_btn, ey_btn, ew, eh), "ยางลบ", bg_col=e_bg, border_col=RGB_WHITE if g.eraser_mode else RGB_GOLD, text_col=e_txt, font_size=18)

        hover_c = bool(g.hand_detected and index_pos and cx_btn <= index_pos[0] <= cx_btn + cw and cy_btn <= index_pos[1] <= cy_btn + ch)
        hover_f = bool(g.hand_detected and index_pos and fx <= index_pos[0] <= fx + fw and fy <= index_pos[1] <= fy + fh)
        draw_pixel_button(surf, (cx_btn, cy_btn, cw, ch), "ล้างกระดาน", bg_col=(185, 28, 28) if hover_c else (120, 28, 38), border_col=RGB_WHITE, font_size=18)
        draw_pixel_button(surf, (fx, fy, fw, fh), "เสกอาวุธ", bg_col=(34, 197, 94) if hover_f else (22, 130, 62), border_col=RGB_GOLD, font_size=20)

        # Bottom banner
        cur = ELEMENTS[g.current_element]
        draw_arcade_panel(surf, (gx, 600, gw, 98), bg_rgba=(18, 22, 38, 232), border_col=RGB_GOLD, corner_col=(230, 57, 70), corner_len=14)
        draw_text(surf, f"[{cur['tag']}] {cur['name_th']}  |  {cur['desc']}", (CANVAS_WIDTH // 2, 628), size=18, color=cur["color_rgb"], align="center")
        draw_text(surf, "จีบนิ้ว = วาด   •   แตะแถบสีเพื่อเปลี่ยนสี   •   [E] ยางลบ   •   [C] ล้าง   •   [SPACE] ไปต่อ", (CANVAS_WIDTH // 2, 668), size=16, color=RGB_GOLD, align="center")

        # Clear Confirmation Modal Popup (prevents accidental wipes!)
        if self.confirm_clear_open:
            dim = pygame.Surface((CANVAS_WIDTH, CANVAS_HEIGHT), pygame.SRCALPHA)
            dim.fill((6, 8, 16, 175))
            surf.blit(dim, (0, 0))
            draw_arcade_panel(surf, (390, 240, 500, 230), bg_rgba=(18, 20, 36, 245), border_col=RGB_RED, corner_col=RGB_GOLD)
            draw_text(surf, "ยืนยันล้างกระดานทั้งหมด?", (640, 294), size=28, color=RGB_GOLD, align="center")
            draw_text(surf, "เส้นที่วาดไว้ทั้งหมดจะถูกลบออก", (640, 336), size=18, color=RGB_WHITE, align="center")
            draw_pixel_button(surf, (430, 382, 195, 52), "ใช่ ล้างเลย", bg_col=(185, 28, 28), border_col=RGB_GOLD, font_size=20)
            draw_pixel_button(surf, (655, 382, 195, 52), "ยกเลิก", bg_col=(55, 65, 95), border_col=RGB_WHITE, font_size=20)

        # 8-Bit Pixel Crosshair / Eraser Cursor
        if g.hand_detected and index_pos:
            px, py = int(index_pos[0]), int(index_pos[1])
            if g.eraser_mode:
                pygame.draw.rect(surf, RGB_WHITE, (px - 17, py - 17, 34, 34), width=3)
                pygame.draw.rect(surf, RGB_CYAN, (px - 13, py - 13, 26, 26), width=2)
            else:
                col = g.brush_color_rgb
                pygame.draw.rect(surf, col, (px - 14, py - 14, 28, 28), width=3)
                pygame.draw.rect(surf, RGB_WHITE if is_pinching else col, (px - 5, py - 5, 10, 10))

    def _render_grip(self, surf, index_pos, is_pinching, now: float):
        """8-Bit Grip Point Selector screen between FORGE and AWAKEN."""
        g = self.game
        self._ensure_weapon_surface()
        el = g.custom_weapon.element_data

        draw_text(surf, "SELECT GRIP POINT  (เลือกจุดที่มือจับอาวุธ)", (640, 56), size=30, color=RGB_GOLD, align="center")
        draw_text(surf, "คลิกหรือจีบนิ้วลงบนตัวอาวุธเพื่อย้ายจุดจับ  •  กด [SPACE] เพื่อยืนยัน", (640, 96), size=18, color=RGB_CYAN, align="center")

        # 8-Bit Pedestal Box
        draw_arcade_panel(surf, (390, 125, 500, 420), bg_rgba=(14, 16, 30, 232), border_col=el["color_rgb"], corner_col=RGB_GOLD)

        sc = self._get_grip_preview_scale()
        if self._weapon_surface is not None:
            sw, sh = self._weapon_surface.get_size()
            scaled = pygame.transform.scale(self._weapon_surface, (max(10, int(sw * sc)), max(10, int(sh * sc))))
            surf.blit(scaled, scaled.get_rect(center=(640, 335)))

        # Glowing 8-Bit Grip Point Marker on the weapon!
        gx_local, gy_local = g.custom_weapon.grip_local
        gx_scr = int(640 + gx_local * sc)
        gy_scr = int(335 + gy_local * sc)
        pulse = 18 + int(math.sin(now * 9.0) * 3)
        pygame.draw.rect(surf, RGB_GOLD, (gx_scr - pulse, gy_scr - pulse, pulse * 2, pulse * 2), width=3)
        pygame.draw.rect(surf, RGB_WHITE, (gx_scr - 10, gy_scr - 2, 20, 4))
        pygame.draw.rect(surf, RGB_WHITE, (gx_scr - 2, gy_scr - 10, 4, 20))
        draw_text(surf, "GRIP", (gx_scr, gy_scr + pulse + 14), size=14, color=RGB_GOLD, align="center")

        # Back & Confirm Buttons
        hover_b = bool(g.hand_detected and index_pos and 390 <= index_pos[0] <= 595 and 572 <= index_pos[1] <= 624)
        hover_c = bool(g.hand_detected and index_pos and 615 <= index_pos[0] <= 890 and 572 <= index_pos[1] <= 624)
        draw_pixel_button(surf, (390, 572, 205, 52), "วาดใหม่", bg_col=(185, 28, 28) if hover_b else (120, 28, 38), border_col=RGB_WHITE, font_size=20)
        draw_pixel_button(surf, (615, 572, 275, 52), "ยืนยันจุดจับ", bg_col=(34, 197, 94) if hover_c else (22, 138, 66), border_col=RGB_GOLD, font_size=20)

        if g.hand_detected and index_pos:
            px, py = int(index_pos[0]), int(index_pos[1])
            pygame.draw.rect(surf, RGB_GOLD, (px - 10, py - 10, 20, 20), width=3)
            pygame.draw.rect(surf, RGB_WHITE if is_pinching else RGB_GOLD, (px - 3, py - 3, 6, 6))

    def _render_awaken(self, surf):
        g = self.game
        self._ensure_weapon_surface()
        el = g.custom_weapon.element_data
        draw_text(surf, "WEAPON AWAKENED!", (640, 68), size=36, color=RGB_GOLD, align="center")
        draw_text(surf, g.custom_weapon.name, (640, 118), size=28, color=el["color_rgb"], align="center")

        # 8-Bit Stepped Awaken Pedestal Box
        draw_arcade_panel(surf, (465, 170, 350, 350), bg_rgba=(18, 22, 38, 225), border_col=el["color_rgb"], corner_col=RGB_GOLD)
        if self._weapon_surface is not None:
            rot = pygame.transform.rotate(self._weapon_surface, g.state_elapsed * 110.0)
            surf.blit(rot, rot.get_rect(center=(640, 345)))

        draw_text(surf, el["gimmick_name"], (640, 566), size=20, color=RGB_YELLOW, align="center")
        pen_note = f"  (-{g.custom_weapon.size_penalty_pct}% ขนาดใหญ่)" if g.custom_weapon.size_penalty_pct > 0 else ""
        stats = f"HP {g.custom_weapon.max_hp}   |   ATK {g.custom_weapon.atk}{pen_note}   |   CRIT {int(round(g.custom_weapon.crit_chance * 100))}%"
        draw_text(surf, stats, (640, 610), size=22, color=RGB_WHITE, align="center")
        cd = max(1, 3 - int(g.state_elapsed))
        draw_text(surf, f"GET READY... {cd}", (640, 658), size=24, color=RGB_CYAN, align="center")

    def _render_battle(self, surf, index_pos, hand_angle, now):
        g = self.game
        b = g.boss
        self._ensure_weapon_surface()

        # --- 8-Bit North Star Laser Beams ---
        for lx in b.laser_targets:
            ilx = int(lx)
            if b.laser_state == "CHARGING":
                blink = math.sin(now * 26) > 0
                col = (239, 68, 68) if blink else (255, 209, 102)
                # Stepped 8-bit dashed laser sight blocks
                steps = 22
                for s_i in range(steps):
                    t_lerp = s_i / float(steps)
                    bx = int(b.cx + (ilx - b.cx) * t_lerp)
                    by = int(b.cy + (CANVAS_HEIGHT - b.cy) * t_lerp)
                    if (s_i + int(now * 16)) % 2 == 0:
                        pygame.draw.rect(surf, col, (bx - 4, by - 4, 8, 8))
                # 8-bit pixel danger box at bottom
                pygame.draw.rect(surf, col, (ilx - b.laser_beam_w // 2, CANVAS_HEIGHT - 116, b.laser_beam_w, 116), width=4)
                pygame.draw.rect(surf, RGB_WHITE, (ilx - 6, CANVAS_HEIGHT - 64, 12, 12))
            elif b.laser_state == "FIRING":
                bw = b.laser_beam_w
                # Multi-layered 8-bit pixel striped energy beam
                beam_outer = pygame.Surface((bw, CANVAS_HEIGHT), pygame.SRCALPHA)
                beam_outer.fill((14, 165, 233, 185))
                surf.blit(beam_outer, (ilx - bw // 2, 0))
                # Stepped cyan pixel edge blocks
                scroll = int(now * 260) % 24
                for by in range(-24 + scroll, CANVAS_HEIGHT, 24):
                    pygame.draw.rect(surf, (103, 232, 249), (ilx - bw // 2, by, 12, 12))
                    pygame.draw.rect(surf, (103, 232, 249), (ilx + bw // 2 - 12, by + 12, 12, 12))
                # Pulsing white pixel core
                core_w = 24 if int(now * 30) % 2 == 0 else 36
                pygame.draw.rect(surf, RGB_WHITE, (ilx - core_w // 2, 0, core_w, CANVAS_HEIGHT))
                # Pixel ground impact sparks
                for sp in range(-3, 4):
                    sx = ilx + sp * 20 + random.randint(-4, 4)
                    sy = CANVAS_HEIGHT - random.randint(12, 34)
                    pygame.draw.rect(surf, RGB_WHITE if sp % 2 == 0 else RGB_CYAN, (sx, sy, 8, 8))

        # Pixel Art Santa Boss Sprite with subtle rhythmic 8-bit bounce!
        key = "santa1" if b.form == 1 else "santa2"
        if b.hurt_timer > 0:
            key += "_hurt"
        boss_surf = self.assets.get(key)
        if boss_surf is not None:
            bw_orig, bh_orig = boss_surf.get_size()
            sq = 1.0 + math.sin(now * 6.5) * 0.035
            anim_surf = pygame.transform.scale(boss_surf, (int(bw_orig * sq), int(bh_orig / sq)))
            surf.blit(anim_surf, anim_surf.get_rect(center=(int(b.cx), int(b.cy))))
        else:
            pygame.draw.rect(surf, (220, 38, 38), (int(b.cx) - 70, int(b.cy) - 70, 140, 140))

        # Floating Bonus Green Gifts (+15 HP + 500 Score!)
        bonus_spr = self.assets.get("bonus_gift")
        for gift in g.bonus_gifts:
            if not gift.alive:
                continue
            gx_i, gy_i = int(gift.x), int(gift.y)
            # Pulsing gold/green pixel aura so player immediately notices it's a bonus!
            glow_r = 26 + int(math.sin(now * 10.0) * 3)
            pygame.draw.rect(surf, RGB_GREEN, (gx_i - glow_r, gy_i - glow_r, glow_r * 2, glow_r * 2), width=2)
            if bonus_spr is not None:
                surf.blit(bonus_spr, bonus_spr.get_rect(center=(gx_i, gy_i)))
            else:
                pygame.draw.rect(surf, RGB_GREEN, (gx_i - 16, gy_i - 16, 32, 32))

        # --- 8-Bit Octagon Frost Barrier ---
        if b.shield_active:
            sr = b.hitbox_radius + 36 + int(math.sin(now * 6.0) * 6)
            oct_pts = []
            for k_i in range(8):
                ang = k_i * (math.pi / 4.0) + now * 0.6
                ox = int(b.cx + math.cos(ang) * sr)
                oy = int(b.cy + math.sin(ang) * sr)
                oct_pts.append((ox, oy))
                pygame.draw.rect(surf, RGB_WHITE, (ox - 5, oy - 5, 10, 10))
                pygame.draw.rect(surf, RGB_CYAN, (ox - 3, oy - 3, 6, 6))
            pygame.draw.polygon(surf, RGB_CYAN, oct_pts, width=4)

        # Pixel Art Projectiles!
        for p in b.projectiles:
            if not p.alive:
                continue
            if p.is_homing and (p.lifetime - p.age) < 0.85 and int(p.age * 22) % 2 == 0:
                continue
            p_key = "gift" if p.is_meteor else ("homing" if p.is_homing else "ornament")
            psurf = self.assets.get(p_key)
            if psurf is not None:
                surf.blit(psurf, psurf.get_rect(center=(int(p.x), int(p.y))))
            else:
                pygame.draw.rect(surf, (239, 68, 68), (int(p.x) - 12, int(p.y) - 12, 24, 24))

        # --- 8-Bit Chunky Pixel Thunder Smite Bolts ---
        for pts, _ in g.thunder_bolts:
            for bi in range(len(pts) - 1):
                x0, y0 = pts[bi]
                x1, y1 = pts[bi + 1]
                for st in range(6):
                    t_s = st / 6.0
                    lx_p = int(x0 + (x1 - x0) * t_s)
                    ly_p = int(y0 + (y1 - y0) * t_s)
                    pygame.draw.rect(surf, RGB_YELLOW, (lx_p - 6, ly_p - 6, 12, 12))
                    pygame.draw.rect(surf, RGB_WHITE, (lx_p - 3, ly_p - 3, 6, 6))

        # --- 8-Bit Pixel Slash Trail & Player Weapon ---
        if g.hand_detected and index_pos:
            el_rgb = g.custom_weapon.element_data["color_rgb"]
            if len(g.slash_trail) > 1:
                for i in range(1, len(g.slash_trail)):
                    x0, y0 = g.slash_trail[i - 1]
                    x1, y1 = g.slash_trail[i]
                    blk = 4 + i * 2
                    for st in range(4):
                        t_s = st / 4.0
                        sx = int(x0 + (x1 - x0) * t_s)
                        sy = int(y0 + (y1 - y0) * t_s)
                        pygame.draw.rect(surf, el_rgb, (sx - blk // 2, sy - blk // 2, blk, blk))
                    # 8-bit '+' star glint on tip of slash
                    if i == len(g.slash_trail) - 1:
                        pygame.draw.rect(surf, RGB_WHITE, (x1 - 8, y1 - 2, 16, 4))
                        pygame.draw.rect(surf, RGB_WHITE, (x1 - 2, y1 - 8, 4, 16))

            if self._weapon_surface is not None:
                sw, sh = self._weapon_surface.get_size()
                scaled = pygame.transform.scale(self._weapon_surface, (max(10, int(sw * 0.72)), max(10, int(sh * 0.72))))
                rot = pygame.transform.rotate(scaled, hand_angle)
                w_cx, w_cy = compute_weapon_center_for_grip(
                    index_pos, g.custom_weapon.grip_local, hand_angle, scale=0.72
                )
                surf.blit(rot, rot.get_rect(center=(int(w_cx), int(w_cy))))

            # 8-Bit Pixel Dodge Core Crosshair (blinks during 0.8s i-frames!)
            hx, hy = int(index_pos[0]), int(index_pos[1])
            invuln_blink = g.invuln_timer > 0 and int(now * 24) % 2 == 0
            if not invuln_blink:
                pygame.draw.rect(surf, RGB_CYAN if g.invuln_timer > 0 else el_rgb, (hx - 12, hy - 12, 24, 24), width=3)
                pygame.draw.rect(surf, RGB_WHITE, (hx - 5, hy - 5, 10, 10))
                pygame.draw.rect(surf, el_rgb, (hx - 2, hy - 2, 4, 4))

            if g.custom_weapon.element_key == "ICE" and g.ice_shield_ready:
                for fi in range(4):
                    ang = now * 4.2 + fi * (math.pi / 2)
                    fx = int(hx + math.cos(ang) * 28)
                    fy = int(hy + math.sin(ang) * 28)
                    pygame.draw.rect(surf, RGB_CYAN, (fx - 5, fy - 5, 10, 10))
                    pygame.draw.rect(surf, RGB_WHITE, (fx - 2, fy - 2, 4, 4))

        # --- Top-Center Boss HUD ---
        title = "STAGE 1/2  |  DARK SANTA" if b.form == 1 else "STAGE 2/2  |  KRAMPUS SANTA"
        draw_text(surf, title, (CANVAS_WIDTH // 2, 24), size=22, color=RGB_GOLD if b.form == 1 else RGB_PURPLE, align="center")
        bar_rect = ((CANVAS_WIDTH - 640) // 2, 46, 640, 24)
        hp_col = (239, 68, 68) if b.hp / b.max_hp < 0.3 else ((236, 72, 153) if b.form == 2 else (74, 222, 128))
        draw_bar(surf, bar_rect, b.hp / max(1, b.max_hp), hp_col, border_col=RGB_GOLD)
        draw_text(surf, f"{b.hp} / {b.max_hp}", (CANVAS_WIDTH // 2, 58), size=16, color=RGB_WHITE, align="center")

        if b.shield_active:
            draw_bar(surf, ((CANVAS_WIDTH - 640) // 2, 76, 640, 9), b.shield_hp / max(1, b.shield_max), RGB_CYAN, border_col=RGB_CYAN)
            draw_text(surf, f"FROST BARRIER  {b.shield_hp} / {b.shield_max}", (CANVAS_WIDTH // 2, 100), size=16, color=RGB_CYAN, align="center")

        if b.laser_state == "CHARGING":
            wy = 128 if b.shield_active else 102
            msg = "WARNING! ลำแสงดาวเหนือคู่ — หลบด่วน!" if b.form == 2 else "WARNING! ลำแสงดาวเหนือ — หลบด่วน!"
            draw_text(surf, msg, (CANVAS_WIDTH // 2, wy), size=22, color=RGB_RED, align="center")

        # --- Top-Right Arcade Score & 3-Min Countdown Timer Bar ---
        rem_time = max(0.0, MAX_BATTLE_TIME - g.battle_time)
        rem_ratio = rem_time / MAX_BATTLE_TIME
        hud_h = 98 if g.difficulty == "HARDCORE" else 82
        draw_arcade_panel(surf, (CANVAS_WIDTH - 236, 18, 214, hud_h), bg_rgba=(14, 16, 30, 224), border_col=RGB_GOLD, corner_col=RGB_GOLD, corner_len=10)
        draw_text(surf, f"SCORE  {g.get_live_score():,}", (CANVAS_WIDTH - 36, 36), size=19, color=RGB_GOLD, align="midright")

        time_col = RGB_RED if rem_time <= 30.0 else (RGB_GOLD if rem_time <= 60.0 else RGB_WHITE)
        if rem_time <= 30.0 and int(now * 6) % 2 == 0:
            time_col = RGB_WHITE
        draw_text(surf, f"TIME   {format_mmss(rem_time)}", (CANVAS_WIDTH - 36, 62), size=17, color=time_col, align="midright")

        # Small 8-bit countdown warning bar under TIME
        tbar_col = (239, 68, 68) if rem_time <= 30.0 else ((255, 209, 102) if rem_time <= 60.0 else (74, 222, 128))
        draw_bar(surf, (CANVAS_WIDTH - 222, 76, 186, 12), rem_ratio, tbar_col, border_col=(90, 100, 130), segmented=False)
        if g.difficulty == "HARDCORE":
            draw_text(surf, "HARDCORE x1.5", (CANVAS_WIDTH - 36, 102), size=13, color=RGB_RED, align="midright")

        # --- Bottom-Left Player HP & Combo ---
        draw_arcade_panel(surf, (24, CANVAS_HEIGHT - 88, 312, 66), bg_rgba=(18, 22, 38, 224), border_col=RGB_GOLD, corner_col=RGB_GOLD, corner_len=12)
        draw_text(surf, f"HP  {g.player_hp} / {g.player_max_hp}", (40, CANVAS_HEIGHT - 78), size=17, color=RGB_WHITE)
        p_col = (74, 222, 128) if g.player_hp / max(1, g.player_max_hp) > 0.4 else (239, 68, 68)
        draw_bar(surf, (40, CANVAS_HEIGHT - 50, 280, 16), g.player_hp / max(1, g.player_max_hp), p_col, border_col=(90, 100, 130))

        draw_arcade_panel(surf, (350, CANVAS_HEIGHT - 88, 280, 66), bg_rgba=(18, 22, 38, 210), border_col=(75, 85, 115), corner_col=RGB_CYAN, corner_len=10)
        draw_text(surf, f"x{g.combo_count} COMBO", (366, CANVAS_HEIGHT - 78), size=20, color=RGB_GOLD if g.combo_count >= 5 else RGB_WHITE)
        ek = g.custom_weapon.element_key
        if ek == "ICE":
            gs, gc = ("FROST SHIELD READY", RGB_CYAN) if g.ice_shield_ready else ("SHIELD RECHARGING...", RGB_GRAY)
        elif ek == "FIRE":
            gs, gc = (f"BURN {g.boss_burn_timer:.1f}s", RGB_ORANGE) if g.boss_burn_timer > 0 else ("CRIT = FLAME NOVA", RGB_ORANGE)
        elif ek == "THUNDER":
            gs, gc = (f"PIERCE 70%  •  SMITE {min(3, g.combo_count)}/3", RGB_YELLOW)
        else:
            gs, gc = (f"POISON {g.boss_poison_stacks}/5  •  LEECH +1", RGB_GREEN)
        draw_text(surf, gs, (366, CANVAS_HEIGHT - 48), size=15, color=gc)

        # Bottom-Right Weapon Tag
        draw_text(surf, g.custom_weapon.name, (CANVAS_WIDTH - 28, CANVAS_HEIGHT - 48), size=18, color=g.custom_weapon.element_data["color_rgb"], align="midright")

        if not g.hand_detected:
            draw_text(surf, "ยกมือขึ้นมาหน้ากล้องเพื่อควบคุมอาวุธ", (CANVAS_WIDTH // 2, CANVAS_HEIGHT - 112), size=19, color=RGB_GOLD, align="center")

        # [H] Hitbox Debug Overlay (great for tuning & live CS67 technical demos!)
        if self.show_hitboxes:
            self._render_hitbox_debug(surf, index_pos, hand_angle)

    def _render_hitbox_debug(self, surf, index_pos, hand_angle):
        g = self.game
        b = g.boss
        # Boss hurtbox (Red)
        pygame.draw.circle(surf, (255, 60, 60), (int(b.cx), int(b.cy)), b.hitbox_radius, 2)
        # Projectile hurtboxes (Red) & Graze rings (Cyan)
        for p in b.projectiles:
            if p.alive:
                pygame.draw.circle(surf, (255, 60, 60), (int(p.x), int(p.y)), p.radius, 2)
                pygame.draw.circle(surf, (80, 220, 255), (int(p.x), int(p.y)), p.radius + 36, 1)
        # Bonus Gift pickup circle (Green)
        for gift in g.bonus_gifts:
            if gift.alive:
                pygame.draw.circle(surf, (80, 255, 110), (int(gift.x), int(gift.y)), gift.radius + 14, 2)
        # Player Core (White 6px) + Exact Drawn Weapon Contour Hitbox (Green!)
        if g.hand_detected and index_pos:
            hx, hy = int(index_pos[0]), int(index_pos[1])
            pygame.draw.circle(surf, RGB_WHITE, (hx, hy), 6, 2)
            w_cx, w_cy = compute_weapon_center_for_grip(
                index_pos, g.custom_weapon.grip_local, hand_angle, scale=0.72
            )
            if g.custom_weapon.contour_poly and len(g.custom_weapon.contour_poly) >= 3:
                poly_world = transform_shape_points(g.custom_weapon.contour_poly, w_cx, w_cy, hand_angle, scale=0.72)
                pygame.draw.polygon(surf, (80, 255, 110), [(int(x), int(y)) for x, y in poly_world], width=2)
            pts_world = transform_shape_points(g.custom_weapon.shape_points, w_cx, w_cy, hand_angle, scale=0.72)
            for wx, wy in pts_world:
                pygame.draw.rect(surf, (130, 255, 150), (int(wx) - 3, int(wy) - 3, 6, 6))
            if len(g.slash_trail) >= 2:
                prev = g.slash_trail[-2]
                pygame.draw.line(surf, RGB_GOLD, (int(prev[0]), int(prev[1])), (hx, hy), 2)

    def _save_weapon_thumbnail(self):
        """Save player's drawn 8-bit weapon PNG into data/gallery/ for End Screen & Leaderboard."""
        self._ensure_weapon_surface()
        if self._weapon_surface is None:
            return
        gallery_dir = os.path.join(PROJECT_ROOT, "data", "gallery")
        os.makedirs(gallery_dir, exist_ok=True)
        stamp = f"{int(time.time() * 1000)}_{random.randint(10, 99)}"
        rel = os.path.join("data", "gallery", f"weapon_{stamp}.png")
        full = os.path.join(PROJECT_ROOT, rel)
        try:
            pygame.image.save(self._weapon_surface, full)
            self.game.saved_weapon_path = rel
        except Exception:
            self.game.saved_weapon_path = ""

    def _render_photo_booth(self, surf, raw_bgr_frame, index_pos, hand_angle, now: float):
        """Victory Photo Booth: player poses holding their own 8-bit weapon, auto-snaps on 3-2-1!"""
        g = self.game
        self._ensure_weapon_surface()

        # Draw bright, clear webcam feed (no dark film!) so the Victory Photo looks great!
        if raw_bgr_frame is not None:
            cam_resized = cv2.resize(raw_bgr_frame, (CANVAS_WIDTH, CANVAS_HEIGHT))
            surf.blit(bgr_to_pygame_surface(cam_resized, alpha=255), (0, 0))

        # Draw the player's 8-bit weapon held in their hand!
        pose_pos = index_pos if (g.hand_detected and index_pos) else g.last_valid_hand_pos
        if self._weapon_surface is not None:
            sw, sh = self._weapon_surface.get_size()
            scaled = pygame.transform.scale(self._weapon_surface, (max(10, int(sw * 0.85)), max(10, int(sh * 0.85))))
            rot = pygame.transform.rotate(scaled, hand_angle)
            w_cx, w_cy = compute_weapon_center_for_grip(pose_pos, g.custom_weapon.grip_local, hand_angle, scale=0.85)
            surf.blit(rot, rot.get_rect(center=(int(w_cx), int(w_cy))))

        # Capture clean photo BEFORE drawing countdown/buttons!
        if g.photo_countdown <= 0.0 or self._snap_requested:
            gallery_dir = os.path.join(PROJECT_ROOT, "data", "gallery")
            os.makedirs(gallery_dir, exist_ok=True)
            stamp = f"{int(time.time() * 1000)}_{random.randint(10, 99)}"
            rel = os.path.join("data", "gallery", f"photo_{stamp}.png")
            full = os.path.join(PROJECT_ROOT, rel)
            snap_thumb = pygame.transform.scale(surf, (320, 180))
            try:
                pygame.image.save(snap_thumb, full)
                g.saved_photo_path = rel
                self._victory_photo_surface = snap_thumb.copy()
            except Exception:
                g.saved_photo_path = ""
            self._snap_requested = False
            g.sound.play("bonus")
            g._enter_end_screen(victory=self._photo_is_victory)
            return

        # Festive 8-bit Photo Booth Frame Overlay
        pygame.draw.rect(surf, RGB_GOLD, (24, 24, CANVAS_WIDTH - 48, CANVAS_HEIGHT - 48), width=6)
        pygame.draw.rect(surf, (230, 57, 70), (32, 32, CANVAS_WIDTH - 64, CANVAS_HEIGHT - 64), width=3)
        draw_arcade_panel(surf, (280, 38, 720, 74), bg_rgba=(14, 16, 30, 220), border_col=RGB_GOLD, corner_col=(230, 57, 70))
        booth_msg = "VICTORY PHOTO BOOTH! ชูอาวุธของคุณแล้วโพสท่าเลย!" if self._photo_is_victory else "PHOTO BOOTH! ถ่ายรูปคู่กับอาวุธของคุณก่อนดูคะแนน!"
        draw_text(surf, booth_msg, (640, 75), size=23, color=RGB_GOLD, align="center")

        cd_num = max(1, int(math.ceil(g.photo_countdown)))
        draw_text(surf, str(cd_num), (640, 340), size=96, color=RGB_GOLD, align="center")
        draw_pixel_button(surf, (500, 624, 280, 52), "ถ่ายเลย!", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=24)

    def _render_end_screen(self, surf):
        g = self.game
        self._ensure_weapon_surface()
        is_win = g.state == STATE_VICTORY
        info = g.final_score_info or {"total": 0, "rank": "C", "stage_pts": 0, "speed_pts": 0, "hp_pts": 0}
        bcol = RGB_GOLD if is_win else RGB_RED
        draw_arcade_panel(surf, (48, 76, 672, 568), border_col=bcol, corner_col=bcol)
        draw_arcade_panel(surf, (744, 76, 488, 568), border_col=RGB_GOLD, corner_col=bcol)

        cx = 48 + 336
        end_heading = "MERRY VICTORY!" if is_win else ("TIME'S UP!" if g.time_up else "GAME OVER")
        draw_text(surf, end_heading, (cx, 120), size=36, color=RGB_GOLD if is_win else RGB_RED, align="center")
        r_str = info["rank"]
        draw_rank_badge_text(surf, f"RANK  {r_str}", r_str, (cx, 176), size=42, align="center", elapsed=g.elapsed_time)
        draw_text(surf, f"SCORE  {info['total']:,}", (cx, 228), size=28, color=RGB_WHITE, align="center")

        # Showcase Strip: Drawn Weapon + Player Photo (shown on BOTH Victory & Game Over!)
        show_y = 258
        has_photo = self._victory_photo_surface is not None
        wpn_box = (96 if has_photo else cx - 44, show_y, 88, 88)
        draw_arcade_panel(surf, wpn_box, bg_rgba=(10, 12, 24, 230), border_col=RGB_CYAN, corner_col=RGB_GOLD, corner_len=8)
        if self._weapon_surface is not None:
            sw, sh = self._weapon_surface.get_size()
            sc = min(72.0 / max(1, sw), 72.0 / max(1, sh))
            w_thumb = pygame.transform.scale(self._weapon_surface, (max(8, int(sw * sc)), max(8, int(sh * sc))))
            surf.blit(w_thumb, w_thumb.get_rect(center=(wpn_box[0] + 44, wpn_box[1] + 44)))
        draw_text(surf, "อาวุธของคุณ", (wpn_box[0] + 44, show_y + 98), size=13, color=RGB_CYAN, align="center")

        if has_photo:
            ph_box = (512, show_y, 156, 88)
            draw_arcade_panel(surf, ph_box, bg_rgba=(10, 12, 24, 230), border_col=RGB_GOLD, corner_col=(230, 57, 70), corner_len=8)
            p_thumb = pygame.transform.scale(self._victory_photo_surface, (144, 78))
            surf.blit(p_thumb, p_thumb.get_rect(center=(ph_box[0] + 78, ph_box[1] + 44)))
            draw_text(surf, "ภาพผู้พิชิต!" if is_win else "ภาพของคุณ", (ph_box[0] + 78, show_y + 98), size=13, color=RGB_GOLD, align="center")

        stats = f"เวลา {format_mmss(g.battle_time)}  •  Max Combo x{g.max_combo}  •  ดาเมจ {g.total_damage_dealt:,}"
        draw_text(surf, stats, (cx, 386), size=17, color=RGB_CYAN, align="center")
        if is_win:
            bonus = f"เคลียร์ +{info['stage_pts']:,}  •  เร็ว +{info['speed_pts']:,}  •  HP +{info['hp_pts']:,}"
            draw_text(surf, bonus, (cx, 414), size=15, color=RGB_GRAY, align="center")
        else:
            draw_text(surf, f"ไปถึง STAGE {g.boss.form}/2 — ลองใหม่อีกรอบ!", (cx, 414), size=17, color=RGB_ORANGE, align="center")

        if not g.score_submitted:
            draw_text(surf, "พิมพ์ชื่อผู้เล่น (A-Z / 0-9) แล้วกด [ENTER] บันทึกสถิติ", (cx, 452), size=17, color=RGB_GOLD, align="center")
            pygame.draw.rect(surf, (10, 12, 24), (cx - 240, 476, 480, 52))
            pygame.draw.rect(surf, RGB_GOLD, (cx - 240, 476, 480, 52), width=3)
            cur = "_" if int(g.elapsed_time * 3) % 2 == 0 else " "
            shown = g.player_name_input if g.player_name_input else "PLAYER"
            draw_text(surf, f"{shown}{cur}", (cx, 502), size=25, color=RGB_WHITE if g.player_name_input else RGB_GRAY, align="center")
            draw_text(surf, "[BACKSPACE] ลบ   •   [ENTER] บันทึกพร้อมรูปเข้า TOP 5", (cx, 558), size=15, color=RGB_GRAY, align="center")
        else:
            draw_text(surf, f"บันทึกสถิติแล้ว! อันดับที่ #{g.last_submitted_pos}", (cx, 476), size=23, color=RGB_GREEN, align="center")
            draw_pixel_button(surf, (cx - 180, 524, 360, 54), "กลับหน้าแรก", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=24)

        draw_leaderboard_panel(
            surf,
            (744, 76, 488, 568),
            g.leaderboard.get_top(5),
            highlight_entry=g.last_submitted_entry,
            highlight_pos=g.last_submitted_pos,
            elapsed=g.elapsed_time,
        )

    def _render_admin_lb(self, surf):
        """Hidden F3 Admin Leaderboard Manager: edit fields, hide/show photos & weapons, delete entries."""
        g = self.game
        entries = g.leaderboard.entries
        from src.leaderboard import calculate_rank

        draw_text(surf, "ADMIN LEADERBOARD MANAGER", (640, 42), size=28, color=RGB_GOLD, align="center")
        draw_arcade_panel(surf, (48, 76, 552, 586), border_col=RGB_CYAN, corner_col=RGB_GOLD)
        draw_arcade_panel(surf, (624, 76, 608, 586), border_col=RGB_GOLD, corner_col=RGB_RED)

        # Left column: scrollable list of all entries
        draw_text(surf, f"รายการทั้งหมด ({len(entries)})", (324, 108), size=20, color=RGB_CYAN, align="center")
        if not entries:
            draw_text(surf, "ยังไม่มีข้อมูลใน Leaderboard", (324, 340), size=20, color=RGB_GRAY, align="center")
        else:
            for i in range(7):
                idx = self.admin_scroll + i
                if idx >= len(entries):
                    break
                e = entries[idx]
                ry = 140 + i * 66
                is_sel = idx == self.admin_selected_idx
                bg = (28, 72, 110, 230) if is_sel else (12, 14, 26, 215)
                bcol = RGB_GOLD if is_sel else (55, 65, 95)
                row_s = pygame.Surface((512, 58), pygame.SRCALPHA)
                row_s.fill(bg)
                surf.blit(row_s, (68, ry))
                pygame.draw.rect(surf, bcol, (68, ry, 512, 58), width=3)

                r_str = e.get("rank", "D")
                draw_text(surf, f"#{idx + 1}", (80, ry + 29), size=18, color=RGB_GOLD if is_sel else RGB_WHITE, align="midleft")
                draw_rank_badge_text(surf, f"[{r_str}]", r_str, (122, ry + 29), size=15, align="midleft", elapsed=g.elapsed_time)
                draw_text(surf, e.get("name", "PLAYER"), (182, ry + 19), size=18, color=RGB_WHITE, align="midleft")

                flags = []
                if e.get("hide_photo"):
                    flags.append("ซ่อนรูปคน")
                if e.get("hide_weapon"):
                    flags.append("ซ่อนอาวุธ")
                sub = f"{e.get('element', '')} • {e.get('time_sec', 0)}s" + (f" • {'/'.join(flags)}" if flags else "")
                draw_text(surf, sub, (182, ry + 42), size=12, color=RGB_ORANGE if flags else RGB_GRAY, align="midleft")
                draw_text(surf, f"{int(e.get('score', 0)):,}", (566, ry + 29), size=18, color=RGB_GOLD, align="midright")

            max_off = max(0, len(entries) - 7)
            draw_pixel_button(surf, (68, 606, 100, 36), "<< ขึ้น", bg_col=(45, 55, 85) if self.admin_scroll > 0 else (24, 28, 42), border_col=RGB_GOLD, font_size=15)
            draw_pixel_button(surf, (480, 606, 100, 36), "ลง >>", bg_col=(45, 55, 85) if self.admin_scroll < max_off else (24, 28, 42), border_col=RGB_GOLD, font_size=15)
            draw_text(surf, f"{self.admin_scroll + 1}-{min(len(entries), self.admin_scroll + 7)} / {len(entries)}", (324, 624), size=15, color=RGB_CYAN, align="center")

        # Right column: Entry Editor
        draw_text(surf, "แก้ไขข้อมูลผู้เล่น & ควบคุมรูปภาพ", (928, 108), size=20, color=RGB_GOLD, align="center")
        if self.admin_form and self.admin_selected_idx >= 0:
            cur_blink = "_" if int(g.elapsed_time * 3) % 2 == 0 else ""

            # 1. Name field
            draw_text(surf, "ชื่อผู้เล่น (NAME):", (660, 142), size=15, color=RGB_CYAN)
            f_col = RGB_GOLD if self.admin_active_field == "name" else (75, 85, 115)
            pygame.draw.rect(surf, (10, 12, 24), (660, 164, 540, 42))
            pygame.draw.rect(surf, f_col, (660, 164, 540, 42), width=3)
            draw_text(surf, self.admin_form["name"] + (cur_blink if self.admin_active_field == "name" else ""), (674, 185), size=20, color=RGB_WHITE, align="midleft")

            # 2. Score field + live Rank preview
            try:
                preview_rank = calculate_rank(int(self.admin_form["score"] or "0"))
            except ValueError:
                preview_rank = "D"
            draw_text(surf, f"คะแนน (SCORE) -> เกรด {preview_rank}:", (660, 224), size=15, color=RGB_CYAN)
            f_col = RGB_GOLD if self.admin_active_field == "score" else (75, 85, 115)
            pygame.draw.rect(surf, (10, 12, 24), (660, 246, 260, 42))
            pygame.draw.rect(surf, f_col, (660, 246, 260, 42), width=3)
            draw_text(surf, self.admin_form["score"] + (cur_blink if self.admin_active_field == "score" else ""), (674, 267), size=20, color=RGB_WHITE, align="midleft")

            # 3. Time field
            draw_text(surf, "เวลา (วินาที):", (940, 224), size=15, color=RGB_CYAN)
            f_col = RGB_GOLD if self.admin_active_field == "time" else (75, 85, 115)
            pygame.draw.rect(surf, (10, 12, 24), (940, 246, 260, 42))
            pygame.draw.rect(surf, f_col, (940, 246, 260, 42), width=3)
            draw_text(surf, self.admin_form["time"] + (cur_blink if self.admin_active_field == "time" else ""), (954, 267), size=20, color=RGB_WHITE, align="midleft")

            # 4. Element & Stage toggles
            draw_text(surf, "ธาตุ (คลิกเพื่อเปลี่ยน):", (660, 304), size=15, color=RGB_CYAN)
            draw_pixel_button(surf, (660, 326, 260, 44), f"ธาตุ: {self.admin_form['element']}", bg_col=(45, 55, 85), border_col=RGB_GOLD, font_size=18)

            draw_text(surf, "ด่านที่ไปถึง:", (940, 304), size=15, color=RGB_CYAN)
            draw_pixel_button(surf, (940, 326, 260, 44), f"STAGE {self.admin_form['stage']}", bg_col=(45, 55, 85), border_col=RGB_GOLD, font_size=18)

            # 5. Photo & Weapon Visibility Toggles
            draw_text(surf, "ควบคุมการแสดงรูปบนกระดานคะแนน:", (660, 382), size=15, color=RGB_GOLD)
            hp = self.admin_form["hide_photo"]
            hw = self.admin_form["hide_weapon"]
            draw_pixel_button(surf, (660, 404, 260, 48), "รูปถ่าย: ซ่อนอยู่" if hp else "รูปถ่าย: แสดงปกติ", bg_col=(185, 28, 28) if hp else (22, 130, 62), border_col=RGB_WHITE, font_size=18)
            draw_pixel_button(surf, (940, 404, 260, 48), "รูปอาวุธ: ซ่อนอยู่" if hw else "รูปอาวุธ: แสดงปกติ", bg_col=(185, 28, 28) if hw else (22, 130, 62), border_col=RGB_WHITE, font_size=18)

            # Preview current entry's photo & weapon thumbnails
            e = entries[self.admin_selected_idx]
            ph_s = load_cached_thumb(e.get("photo_img", ""), 120, 68)
            wp_s = load_cached_thumb(e.get("weapon_img", ""), 68, 68)
            pygame.draw.rect(surf, (10, 12, 24), (660, 468, 132, 76))
            pygame.draw.rect(surf, RGB_RED if hp else RGB_GOLD, (660, 468, 132, 76), width=2)
            if ph_s is not None:
                surf.blit(ph_s, ph_s.get_rect(center=(726, 506)))
            else:
                draw_text(surf, "ไม่มีรูปถ่าย", (726, 506), size=13, color=RGB_GRAY, align="center")

            pygame.draw.rect(surf, (10, 12, 24), (808, 468, 84, 76))
            pygame.draw.rect(surf, RGB_RED if hw else RGB_CYAN, (808, 468, 84, 76), width=2)
            if wp_s is not None:
                surf.blit(wp_s, wp_s.get_rect(center=(850, 506)))
            else:
                draw_text(surf, "ไม่มีอาวุธ", (850, 506), size=13, color=RGB_GRAY, align="center")

            if self.admin_status_msg:
                draw_text(surf, self.admin_status_msg, (1055, 506), size=18, color=RGB_GREEN, align="center")

            draw_pixel_button(surf, (660, 584, 185, 50), "บันทึกการแก้ไข", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=18)
            draw_pixel_button(surf, (860, 584, 165, 50), "ลบรายการนี้", bg_col=(185, 28, 28), border_col=RGB_WHITE, font_size=18)

        draw_pixel_button(surf, (1040, 584, 168, 50), "ปิดหน้าแอดมิน", bg_col=(55, 65, 95), border_col=RGB_WHITE, font_size=18)

        # Delete Confirmation Modal Overlay
        if self.admin_confirm_delete and 0 <= self.admin_selected_idx < len(entries):
            dim = pygame.Surface((CANVAS_WIDTH, CANVAS_HEIGHT), pygame.SRCALPHA)
            dim.fill((0, 0, 0, 175))
            surf.blit(dim, (0, 0))
            draw_arcade_panel(surf, (390, 224, 500, 248), bg_rgba=(18, 22, 38, 248), border_col=RGB_RED, corner_col=RGB_GOLD)
            target = entries[self.admin_selected_idx]
            draw_text(surf, "ยืนยันการลบข้อมูล?", (640, 270), size=28, color=RGB_RED, align="center")
            draw_text(
                surf,
                f"#{self.admin_selected_idx + 1}  {target.get('name', 'PLAYER')}  ({int(target.get('score', 0)):,} คะแนน)",
                (640, 316),
                size=21,
                color=RGB_GOLD,
                align="center",
            )
            draw_text(surf, "ข้อมูลนี้จะถูกลบออกจาก Leaderboard ถาวร", (640, 352), size=16, color=RGB_GRAY, align="center")
            draw_pixel_button(surf, (440, 392, 185, 52), "ยืนยันลบ", bg_col=(185, 28, 28), border_col=RGB_GOLD, font_size=21)
            draw_pixel_button(surf, (655, 392, 185, 52), "ยกเลิก", bg_col=(55, 65, 95), border_col=RGB_WHITE, font_size=21)
