"""60 FPS Pygame-CE Pixel-Art Renderer & Controller for Doodle Blade: Christmas Boss Battle.

- Single-process Zero-Hop latency with MediaPipe (no WebSocket jitter!)
- Manifest-driven Pixel Art Sprites (`assets/manifest.json`)
- Optional translucent webcam overlay behind the snowy night scene (toggle with [V])
- Full headless screenshot support (`SDL_VIDEODRIVER=dummy`) for Automated Visual QA
"""

import math
import random
import cv2
import numpy as np
import pygame

from src.config import (
    CANVAS_WIDTH,
    CANVAS_HEIGHT,
    WINDOW_TITLE,
    STATE_TITLE,
    STATE_FORGE,
    STATE_AWAKEN,
    STATE_BATTLE,
    STATE_VICTORY,
    STATE_GAMEOVER,
    ELEMENTS,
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
from src.game import DoodleBladeGame
from src.leaderboard import DEFAULT_SCORES_PATH
from src.tracking.base import TrackingFrame
from src.ui.pygame_ui import (
    RANK_COLORS,
    draw_text,
    draw_arcade_panel,
    draw_pixel_button,
    draw_bar,
    draw_leaderboard_panel,
    format_mmss,
)


def bgra_to_pygame_surface(bgra: np.ndarray, pixel_block: int = 5) -> pygame.Surface:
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

        self.game = DoodleBladeGame(sound_enabled=sound_enabled, leaderboard_path=leaderboard_path)
        self.music = MusicManager(enabled=(sound_enabled and not headless))
        self.music.play_track("bgm_menu")
        # bg_mode: 0 = Clear Camera Only (Default, crisp like original), 1 = Camera + Soft Winter Scene, 2 = Winter Scene Only
        self.bg_mode = 0
        self._cached_weapon_ref = None
        self._weapon_surface = None
        bg = self.assets.get("bg")
        if bg is not None:
            self._soft_bg = bg.copy()
            self._soft_bg.set_alpha(80)
        else:
            self._soft_bg = None
        self._dim_overlay = pygame.Surface((CANVAS_WIDTH, CANVAS_HEIGHT), pygame.SRCALPHA)
        self._dim_overlay.fill((16, 14, 24, 115))

    def _ensure_weapon_surface(self):
        w = self.game.custom_weapon
        if w is None:
            self._weapon_surface = None
            self._cached_weapon_ref = None
            return
        if w is not self._cached_weapon_ref:
            self._weapon_surface = bgra_to_pygame_surface(w.sprite_rgba)
            self._cached_weapon_ref = w

    def handle_pygame_event(self, event) -> bool:
        """Translate Pygame events to game state. Returns False on quit."""
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.game.mouse_pos = event.pos
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.game.mouse_pos = event.pos
            self.game.mouse_down = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.game.mouse_down = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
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

        # --- State Logic Updates ---
        if g.state == STATE_FORGE:
            self._update_forge(index_pos, is_pinching)
        elif g.state == STATE_AWAKEN:
            if g.state_elapsed >= 2.6:
                g.state = STATE_BATTLE
                g.state_elapsed = 0.0
                g.last_boss_attack_time = now
        elif g.state == STATE_BATTLE:
            g.battle_time += dt
            self._update_battle(index_pos, hand_angle, dt, now)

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
        elif g.state == STATE_VICTORY:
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

        if g.state == STATE_TITLE:
            self._render_title(surf)
        elif g.state == STATE_FORGE:
            self._render_forge(surf, index_pos, is_pinching)
        elif g.state == STATE_AWAKEN:
            self._render_awaken(surf)
        elif g.state == STATE_BATTLE:
            self._render_battle(surf, index_pos, hand_angle, now)
        elif g.state in (STATE_VICTORY, STATE_GAMEOVER):
            self._render_end_screen(surf)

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
    def _update_forge(self, index_pos, is_pinching):
        g = self.game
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

        gx, gy, guide_w, guide_h = start_x, 86, total_btn_w, 502
        finish_w, finish_h = 220, 50
        finish_x = gx + guide_w - finish_w - 18
        finish_y = gy + guide_h - finish_h - 18
        is_hover_finish = bool(
            g.hand_detected
            and index_pos
            and finish_x <= index_pos[0] <= finish_x + finish_w
            and finish_y <= index_pos[1] <= finish_y + finish_h
        )

        elem_bgr = ELEMENTS[g.current_element]["color_bgr"]
        if g.hand_detected and index_pos:
            in_canvas = gx + 6 <= index_pos[0] <= gx + guide_w - 6 and gy + 6 <= index_pos[1] <= gy + guide_h - 6
            if is_pinching and in_canvas and not is_hover_finish:
                if g.prev_finger_pos is not None:
                    cv2.line(g.draw_canvas, g.prev_finger_pos, index_pos, elem_bgr, 14)
                    cv2.circle(g.draw_canvas, index_pos, 7, elem_bgr, -1)
                g.prev_finger_pos = index_pos
            else:
                g.prev_finger_pos = None
        else:
            g.prev_finger_pos = None

        if is_hover_finish and (is_pinching or g.mouse_down):
            g.activate_weapon_and_stats()

    def _update_battle(self, index_pos, hand_angle, dt, now):
        g = self.game
        aim_x, aim_y = g.last_valid_hand_pos
        if g.hand_detected and index_pos:
            aim_x, aim_y = index_pos

        slow_mod = 0.50 if (g.custom_weapon.element_key == "ICE" and (now - g.last_hit_time) < 2.0) else 1.0
        boss_event = g.boss.update(dt=dt, slow_factor=slow_mod, player_pos=(aim_x, aim_y))
        if boss_event == "LASER_FIRED":
            g.sound.play("laser")
            g.trigger_shake(0.12, 3)

        if g.custom_weapon.element_key == "FIRE" and g.boss_burn_timer > 0:
            g.boss_burn_timer = max(0.0, g.boss_burn_timer - dt)
            if now - g.last_burn_tick >= 0.50:
                g.last_burn_tick = now
                g.boss.take_damage(25)
                g.total_damage_dealt += 25
                from src.entities.effects import FloatingText
                g.floating_texts.append(FloatingText("BURN -25", g.boss.cx + random.randint(-45, 45), max(175, g.boss.cy), color=RGB_ORANGE, font_size=20))

        if g.custom_weapon.element_key == "TOXIC" and g.boss_poison_stacks > 0 and now - g.last_poison_tick >= 0.50:
            g.last_poison_tick = now
            p_dmg = g.boss_poison_stacks * 3
            g.boss.take_damage(p_dmg)
            g.total_damage_dealt += p_dmg
            from src.entities.effects import FloatingText
            g.floating_texts.append(FloatingText(f"POISON -{p_dmg}", g.boss.cx + random.randint(-35, 35), max(180, g.boss.cy + 30), color=RGB_GREEN, font_size=20))

        if g.custom_weapon.element_key == "ICE" and not g.ice_shield_ready and now - g.last_player_hurt_time >= 3.8:
            g.ice_shield_ready = True
            g.sound.play("shield")

        attack_interval = 1.35 if g.boss.form == 2 else 1.70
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

        if g.hand_detected and index_pos:
            hand_center = index_pos
            speed = math.hypot(hand_center[0] - g.slash_trail[-1][0], hand_center[1] - g.slash_trail[-1][1]) / dt if g.slash_trail else 0.0
            g.slash_trail.append(hand_center)
            if len(g.slash_trail) > 9:
                g.slash_trail.pop(0)

            boss_dist = math.hypot(hand_center[0] - g.boss.cx, hand_center[1] - g.boss.cy)
            weapon_reach = g.boss.hitbox_radius + g.custom_weapon.reach * 0.80
            if boss_dist < weapon_reach and speed > 420.0 and (now - g.last_hit_time) >= 0.16:
                g._apply_player_slash(hand_center, g.custom_weapon.element_data["color_bgr"], now)

            for proj in g.boss.projectiles:
                if proj.alive and math.hypot(hand_center[0] - proj.x, hand_center[1] - proj.y) < (proj.radius + 8):
                    proj.alive = False
                    p_dmg = 14 if proj.is_homing else (16 if proj.is_meteor else 10)
                    g._apply_player_damage(p_dmg, hand_center, now, label=f"-{p_dmg} HP")

            if g.boss.laser_state == "FIRING":
                for lx in g.boss.laser_targets:
                    if abs(hand_center[0] - lx) < (g.boss.laser_beam_w // 2) and now - g.last_laser_tick >= 0.35:
                        g.last_laser_tick = now
                        g._apply_player_damage(16, hand_center, now, label="LASER -16")
        else:
            g.slash_trail.clear()

        if g.boss.hp <= 0:
            if g.boss.form == 1:
                g.boss.transform_to_form2()
                heal = int(g.player_max_hp * 0.45)
                g.player_hp = min(g.player_max_hp, g.player_hp + heal)
                g.sound.play("fanfare")
                g.trigger_shake(0.18, 5)
                from src.entities.effects import FloatingText
                g.floating_texts.append(FloatingText("STAGE 2! KRAMPUS SANTA", CANVAS_WIDTH // 2, 290, color=RGB_GOLD, font_size=28, duration=2.0))
                g.floating_texts.append(FloatingText(f"+{heal} HP", 180, CANVAS_HEIGHT - 105, color=RGB_GREEN, font_size=22, duration=1.5))
            else:
                g._enter_end_screen(victory=True)
        elif g.player_hp <= 0:
            g._enter_end_screen(victory=False)

    # -------------------- RENDERERS --------------------
    def _render_title(self, surf):
        draw_arcade_panel(surf, (48, 76, 700, 568), border_col=(230, 57, 70), corner_col=RGB_GOLD)
        draw_arcade_panel(surf, (770, 76, 462, 568), border_col=RGB_GOLD, corner_col=(230, 57, 70))

        cx = 48 + 350
        draw_text(surf, "OPEN HOUSE CS67  •  PIXEL ARCADE", (cx, 122), size=16, color=RGB_GOLD, align="center")
        draw_text(surf, "DOODLE BLADE", (cx, 174), size=48, color=RGB_GOLD, align="center")
        draw_text(surf, "CHRISTMAS BOSS BATTLE", (cx, 224), size=24, color=RGB_CYAN, align="center")

        # Preview Dark Santa Pixel Art right on the title card!
        santa_preview = self.assets.get("santa1")
        if santa_preview is not None:
            mini = pygame.transform.scale(santa_preview, (124, 124))
            surf.blit(mini, mini.get_rect(center=(cx, 310)))

        tips = [
            "1. วาดอาวุธคู่กายกลางอากาศ + เลือกพลัง 4 ธาตุ",
            "2. สะบัดมือฟันซานต้า 2 ร่าง สะสม COMBO คะแนนพุ่ง",
            "3. ขยับมือหลบลูกบอลระเบิด กล่องของขวัญ และลำแสงดาวเหนือ",
        ]
        for i, line in enumerate(tips):
            draw_text(surf, line, (96, 392 + i * 38), size=19, color=RGB_WHITE)

        # 8-Bit Beveled Start CTA Button
        draw_pixel_button(surf, (cx - 180, 524, 360, 54), "PRESS [SPACE] TO START!", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=22)
        draw_text(surf, "[V] สลับพื้นหลังกล้อง  •  [M] เปิด/ปิดเพลง 8-bit BGM", (cx, 608), size=15, color=RGB_GRAY, align="center")

        draw_leaderboard_panel(surf, (770, 76, 462, 568), self.game.leaderboard.get_top(5))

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

        # 8-Bit Finish button
        fw, fh = 224, 52
        fx, fy = gx + gw - fw - 18, gy + gh - fh - 18
        hover = bool(g.hand_detected and index_pos and fx <= index_pos[0] <= fx + fw and fy <= index_pos[1] <= fy + fh)
        draw_pixel_button(surf, (fx, fy, fw, fh), "เสกอาวุธ [FINISH]", bg_col=(34, 197, 94) if hover else (22, 130, 62), border_col=RGB_GOLD, font_size=18)

        # Bottom banner
        cur = ELEMENTS[g.current_element]
        draw_arcade_panel(surf, (gx, 600, gw, 98), bg_rgba=(18, 22, 38, 232), border_col=RGB_GOLD, corner_col=(230, 57, 70), corner_len=14)
        draw_text(surf, f"[{cur['tag']}] {cur['name_th']}  |  {cur['desc']}", (CANVAS_WIDTH // 2, 628), size=18, color=cur["color_rgb"], align="center")
        draw_text(surf, "จีบนิ้ว = วาดอาวุธ   |   [1-4] เปลี่ยนธาตุ   |   [C] ล้าง   |   [SPACE] เสกอาวุธ", (CANVAS_WIDTH // 2, 668), size=17, color=RGB_GOLD, align="center")

        # 8-Bit Pixel Crosshair Cursor
        if g.hand_detected and index_pos:
            col = cur["color_rgb"]
            px, py = int(index_pos[0]), int(index_pos[1])
            pygame.draw.rect(surf, col, (px - 14, py - 14, 28, 28), width=3)
            pygame.draw.rect(surf, RGB_WHITE if is_pinching else col, (px - 5, py - 5, 10, 10))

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
        stats = f"HP {g.custom_weapon.max_hp}   |   ATK {g.custom_weapon.atk}   |   CRIT {int(round(g.custom_weapon.crit_chance * 100))}%"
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

        # Pixel Art Santa Boss Sprite (True 8-bit!)
        key = "santa1" if b.form == 1 else "santa2"
        if b.hurt_timer > 0:
            key += "_hurt"
        boss_surf = self.assets.get(key)
        if boss_surf is not None:
            surf.blit(boss_surf, boss_surf.get_rect(center=(int(b.cx), int(b.cy))))
        else:
            pygame.draw.rect(surf, (220, 38, 38), (int(b.cx) - 70, int(b.cy) - 70, 140, 140))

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
                surf.blit(rot, rot.get_rect(center=(index_pos[0], index_pos[1] - int(sh * 0.28))))

            # 8-Bit Pixel Dodge Core Crosshair
            hx, hy = int(index_pos[0]), int(index_pos[1])
            pygame.draw.rect(surf, el_rgb, (hx - 12, hy - 12, 24, 24), width=3)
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

        # --- Top-Right Arcade Score & Time ---
        draw_arcade_panel(surf, (CANVAS_WIDTH - 228, 18, 206, 68), bg_rgba=(18, 22, 38, 224), border_col=RGB_GOLD, corner_col=RGB_GOLD, corner_len=10)
        draw_text(surf, f"SCORE  {g.get_live_score():,}", (CANVAS_WIDTH - 38, 38), size=19, color=RGB_GOLD, align="midright")
        draw_text(surf, f"TIME   {format_mmss(g.battle_time)}", (CANVAS_WIDTH - 38, 66), size=17, color=RGB_WHITE, align="midright")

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

    def _render_end_screen(self, surf):
        g = self.game
        is_win = g.state == STATE_VICTORY
        info = g.final_score_info or {"total": 0, "rank": "C", "stage_pts": 0, "speed_pts": 0, "hp_pts": 0}
        bcol = RGB_GOLD if is_win else RGB_RED
        draw_arcade_panel(surf, (48, 76, 672, 568), border_col=bcol, corner_col=bcol)
        draw_arcade_panel(surf, (744, 76, 488, 568), border_col=RGB_GOLD, corner_col=bcol)

        cx = 48 + 336
        draw_text(surf, "MERRY VICTORY!" if is_win else "GAME OVER", (cx, 134), size=40, color=RGB_GOLD if is_win else RGB_RED, align="center")
        r_str = info["rank"]
        draw_text(surf, f"RANK  {r_str}", (cx, 206), size=48, color=RANK_COLORS.get(r_str, RGB_WHITE), align="center")
        draw_text(surf, f"SCORE  {info['total']:,}", (cx, 272), size=30, color=RGB_WHITE, align="center")

        stats = f"เวลา {format_mmss(g.battle_time)}   •   Max Combo x{g.max_combo}   •   ดาเมจ {g.total_damage_dealt:,}"
        draw_text(surf, stats, (cx, 330), size=18, color=RGB_CYAN, align="center")
        if is_win:
            bonus = f"โบนัสเคลียร์ +{info['stage_pts']:,}   •   ความเร็ว +{info['speed_pts']:,}   •   HP +{info['hp_pts']:,}"
            draw_text(surf, bonus, (cx, 366), size=16, color=RGB_GRAY, align="center")
        else:
            draw_text(surf, f"ไปถึง STAGE {g.boss.form}/2 — ลองใหม่อีกรอบ!", (cx, 366), size=18, color=RGB_ORANGE, align="center")

        if not g.score_submitted:
            draw_text(surf, "พิมพ์ชื่อผู้เล่น (A-Z / 0-9) แล้วกด [ENTER] บันทึกสถิติ", (cx, 438), size=18, color=RGB_GOLD, align="center")
            pygame.draw.rect(surf, (10, 12, 24), (cx - 240, 468, 480, 56))
            pygame.draw.rect(surf, RGB_GOLD, (cx - 240, 468, 480, 56), width=3)
            cur = "_" if int(g.elapsed_time * 3) % 2 == 0 else " "
            shown = g.player_name_input if g.player_name_input else "PLAYER"
            draw_text(surf, f"{shown}{cur}", (cx, 496), size=26, color=RGB_WHITE if g.player_name_input else RGB_GRAY, align="center")
            draw_text(surf, "[BACKSPACE] ลบตัวอักษร   •   [ENTER] บันทึกเข้า TOP 5", (cx, 558), size=16, color=RGB_GRAY, align="center")
        else:
            draw_text(surf, f"บันทึกสถิติแล้ว! อันดับที่ #{g.last_submitted_pos}", (cx, 472), size=24, color=RGB_GREEN, align="center")
            draw_pixel_button(surf, (cx - 180, 524, 360, 54), "PRESS [SPACE] PLAY AGAIN", bg_col=(22, 163, 74), border_col=RGB_GOLD, font_size=22)

        draw_leaderboard_panel(surf, (744, 76, 488, 568), g.leaderboard.get_top(5), highlight_entry=g.last_submitted_entry)
