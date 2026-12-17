"""Core Doodle Blade: Christmas Boss Battle engine (frame-rate independent & headless-testable)."""

import math
import random
import cv2
import numpy as np
from PIL import Image, ImageDraw

from src.config import (
    CANVAS_WIDTH,
    CANVAS_HEIGHT,
    COLOR_BG_DARK,
    COLOR_PANEL_BG,
    COLOR_BORDER,
    COLOR_CRIMSON,
    COLOR_GOLD,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_RED,
    RGB_WHITE,
    RGB_GOLD,
    RGB_YELLOW,
    RGB_CYAN,
    RGB_RED,
    RGB_GREEN,
    RGB_GRAY,
    RGB_ORANGE,
    STATE_TITLE,
    STATE_FORGE,
    STATE_AWAKEN,
    STATE_BATTLE,
    STATE_VICTORY,
    STATE_GAMEOVER,
    ELEMENTS,
)
from src.audio import SoundManager
from src.tracking.base import TrackingFrame
from src.entities.effects import Particle, FloatingText, Snowflake
from src.entities.weapon import extract_weapon_from_canvas, overlay_weapon_on_frame
from src.entities.boss import SantaBoss
from src.ui.renderer import (
    draw_arcade_corners,
    draw_panel,
    draw_element_crest,
    draw_thai_text,
    draw_thai_centered,
)


class DoodleBladeGame:
    def __init__(self, sound_enabled: bool = True):
        self.sound = SoundManager(enabled=sound_enabled)
        self.state = STATE_TITLE
        self.elapsed_time = 0.0
        self.state_elapsed = 0.0

        self.draw_canvas = np.zeros((CANVAS_HEIGHT, CANVAS_WIDTH, 3), dtype=np.uint8)
        self.current_element = "FIRE"
        self.prev_finger_pos = None
        self.custom_weapon = None

        self.player_max_hp = ELEMENTS[self.current_element]["max_hp"]
        self.player_hp = self.player_max_hp
        self.boss = SantaBoss()

        self.particles = []
        self.floating_texts = []
        self.slash_trail = []
        self.snowflakes = [Snowflake() for _ in range(42)]

        # Timers (using internal game clock so headless simulation is deterministic!)
        self.last_hit_time = -10.0
        self.last_boss_attack_time = 0.0
        self.last_laser_tick = -10.0
        self.total_damage_dealt = 0
        self.combo_count = 0

        # Screen shake for Game Feel
        self.shake_timer = 0.0
        self.shake_intensity = 0

        # Hand tracking & mouse override state
        self.hand_detected = False
        self.last_valid_hand_pos = (CANVAS_WIDTH // 2, 540)
        self.mouse_pos = (-1000, -1000)
        self.mouse_down = False

        # Elemental Unique Gimmicks
        self.boss_burn_timer = 0.0
        self.last_burn_tick = -10.0
        self.ice_shield_ready = False
        self.last_player_hurt_time = -10.0
        self.boss_poison_stacks = 0
        self.last_poison_tick = -10.0
        self.thunder_bolts = []

    def on_mouse(self, event, x, y, flags, param):
        self.mouse_pos = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN:
            self.mouse_down = True
        elif event == cv2.EVENT_LBUTTONUP:
            self.mouse_down = False

    def trigger_shake(self, duration: float = 0.16, intensity: int = 8):
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def reset_forge(self):
        self.draw_canvas = np.zeros((CANVAS_HEIGHT, CANVAS_WIDTH, 3), dtype=np.uint8)
        self.prev_finger_pos = None

    def reset_run(self):
        """Clean full-run reset (prevents state leaks across restarts)."""
        self.reset_forge()
        self.boss = SantaBoss()
        self.player_max_hp = ELEMENTS[self.current_element]["max_hp"]
        self.player_hp = self.player_max_hp
        self.combo_count = 0
        self.total_damage_dealt = 0
        self.particles.clear()
        self.floating_texts.clear()
        self.slash_trail.clear()
        self.thunder_bolts.clear()
        self.boss_burn_timer = 0.0
        self.boss_poison_stacks = 0
        self.ice_shield_ready = (self.current_element == "ICE")
        self.last_hit_time = -10.0
        self.last_laser_tick = -10.0
        self.last_burn_tick = -10.0
        self.last_poison_tick = -10.0
        self.last_player_hurt_time = -10.0
        self.shake_timer = 0.0
        self.state = STATE_FORGE
        self.state_elapsed = 0.0

    def activate_weapon_and_stats(self):
        self.custom_weapon = extract_weapon_from_canvas(self.draw_canvas, self.current_element)
        self.player_max_hp = self.custom_weapon.max_hp
        self.player_hp = self.player_max_hp
        self.ice_shield_ready = (self.current_element == "ICE")
        self.boss_burn_timer = 0.0
        self.boss_poison_stacks = 0
        self.last_player_hurt_time = self.elapsed_time
        self.thunder_bolts.clear()
        self.state = STATE_AWAKEN
        self.state_elapsed = 0.0
        self.sound.play("fanfare")

    def handle_key(self, key: int) -> bool:
        """Process keyboard input. Returns False if user requested quit."""
        if key in (ord("q"), ord("Q"), 27):
            return False
        if key == ord(" "):
            if self.state in (STATE_TITLE, STATE_VICTORY, STATE_GAMEOVER):
                self.reset_run()
            elif self.state == STATE_FORGE:
                self.activate_weapon_and_stats()
        elif key in (ord("c"), ord("C")):
            if self.state == STATE_FORGE:
                self.reset_forge()
        elif key in (ord("1"), ord("2"), ord("3"), ord("4")):
            # Guarded: element switching is ONLY allowed in FORGE (fixes battle heal exploit!)
            if self.state == STATE_FORGE:
                mapping = {ord("1"): "FIRE", ord("2"): "ICE", ord("3"): "THUNDER", ord("4"): "TOXIC"}
                self.current_element = mapping[key]
                self.player_max_hp = ELEMENTS[self.current_element]["max_hp"]
                self.player_hp = self.player_max_hp
        return True

    def _resolve_input(self, tracking: TrackingFrame):
        if tracking and tracking.hand_detected and tracking.pointer_pos is not None:
            self.hand_detected = True
            self.last_valid_hand_pos = tracking.pointer_pos
            return tracking.pointer_pos, tracking.is_pinching, tracking.hand_angle
        if self.mouse_down:
            self.hand_detected = True
            self.last_valid_hand_pos = self.mouse_pos
            return self.mouse_pos, True, 0.0
        self.hand_detected = False
        return None, False, 0.0

    def step(self, raw_frame, tracking: TrackingFrame, dt: float):
        """Advance game state by dt seconds and return rendered BGR frame."""
        dt = max(0.001, min(float(dt), 0.1))
        self.elapsed_time += dt
        self.state_elapsed += dt
        now = self.elapsed_time

        if raw_frame is None:
            frame = np.zeros((CANVAS_HEIGHT, CANVAS_WIDTH, 3), dtype=np.uint8)
        else:
            frame = cv2.resize(raw_frame, (CANVAS_WIDTH, CANVAS_HEIGHT))

        # Dim camera feed into cozy winter night tint
        bg_dim = np.full_like(frame, COLOR_BG_DARK)
        frame = cv2.addWeighted(frame, 0.36, bg_dim, 0.64, 0)

        # Ambient snowfall
        for flake in self.snowflakes:
            flake.update(dt)
            flake.draw(frame)

        index_pos, is_pinching, hand_angle = self._resolve_input(tracking)

        # -------------------------------------------------
        # 1. UPDATE & OPENCV GEOMETRY RENDERING
        # -------------------------------------------------
        if self.state == STATE_TITLE:
            draw_panel(frame, 190, 90, 1090, 630, COLOR_PANEL_BG, COLOR_CRIMSON, COLOR_GOLD, alpha=0.86, corner_len=30)

        elif self.state == STATE_FORGE:
            self._step_forge_geometry(frame, index_pos, is_pinching)

        elif self.state == STATE_AWAKEN:
            rot_angle = self.state_elapsed * 110.0
            cv2.circle(frame, (640, 345), 185, (38, 22, 24), -1)
            cv2.circle(frame, (640, 345), 185, ELEMENTS[self.custom_weapon.element_key]["color_bgr"], 4)
            draw_arcade_corners(frame, 445, 150, 835, 540, COLOR_GOLD, length=26, thickness=3)
            overlay_weapon_on_frame(
                frame, self.custom_weapon.sprite_rgba, 640, 345, rot_angle, scale=1.05, anchor_bottom=False
            )
            if self.state_elapsed >= 2.8:
                self.state = STATE_BATTLE
                self.state_elapsed = 0.0
                self.last_boss_attack_time = now

        elif self.state == STATE_BATTLE:
            self._step_battle_geometry(frame, index_pos, hand_angle, dt, now)

        elif self.state == STATE_VICTORY:
            draw_panel(frame, 220, 130, 1060, 590, COLOR_PANEL_BG, COLOR_GOLD, COLOR_GOLD, alpha=0.88, corner_len=30)

        elif self.state == STATE_GAMEOVER:
            draw_panel(frame, 220, 130, 1060, 590, COLOR_PANEL_BG, COLOR_RED, COLOR_CRIMSON, alpha=0.88, corner_len=30)

        # Update & draw particles
        alive_particles = []
        for p in self.particles:
            if p.update(dt):
                p.draw(frame)
                alive_particles.append(p)
        self.particles = alive_particles

        # Apply subtle screen shake before text overlay
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            ox = random.randint(-self.shake_intensity, self.shake_intensity)
            oy = random.randint(-self.shake_intensity, self.shake_intensity)
            M = np.float32([[1, 0, ox], [0, 1, oy]])
            frame = cv2.warpAffine(frame, M, (CANVAS_WIDTH, CANVAS_HEIGHT), borderMode=cv2.BORDER_REPLICATE)

        # -------------------------------------------------
        # 2. PIL THAI TYPOGRAPHY RENDERING
        # -------------------------------------------------
        pil_canvas = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        pil_draw = ImageDraw.Draw(pil_canvas)
        self._render_text_layer(pil_draw, dt)

        return cv2.cvtColor(np.array(pil_canvas), cv2.COLOR_RGB2BGR)

    def _step_forge_geometry(self, frame, index_pos, is_pinching):
        elem_keys = list(ELEMENTS.keys())
        btn_w, btn_h, spacing = 250, 54, 16
        total_btn_w = len(elem_keys) * btn_w + (len(elem_keys) - 1) * spacing
        start_x = (CANVAS_WIDTH - total_btn_w) // 2
        btn_y = 20

        if self.hand_detected and index_pos and (is_pinching or self.mouse_down):
            for i, k in enumerate(elem_keys):
                bx = start_x + i * (btn_w + spacing)
                if bx <= index_pos[0] <= bx + btn_w and btn_y <= index_pos[1] <= btn_y + btn_h:
                    self.current_element = k
                    self.player_max_hp = ELEMENTS[k]["max_hp"]
                    self.player_hp = self.player_max_hp

        for i, k in enumerate(elem_keys):
            bx = start_x + i * (btn_w + spacing)
            data = ELEMENTS[k]
            is_active = self.current_element == k
            bg_col = (58, 38, 46) if is_active else (36, 26, 36)
            border_col = data["color_bgr"] if is_active else COLOR_BORDER
            cv2.rectangle(frame, (bx, btn_y), (bx + btn_w, btn_y + btn_h), bg_col, -1)
            cv2.rectangle(frame, (bx, btn_y), (bx + btn_w, btn_y + btn_h), border_col, 3 if is_active else 1)
            draw_arcade_corners(frame, bx, btn_y, bx + btn_w, btn_y + btn_h, border_col, length=10, thickness=2)
            draw_element_crest(frame, bx + 26, btn_y + btn_h // 2, k)

        guide_w, guide_h = total_btn_w, 502
        gx, gy = start_x, 86
        cv2.rectangle(frame, (gx, gy), (gx + guide_w, gy + guide_h), (70, 58, 80), 2)
        draw_arcade_corners(frame, gx, gy, gx + guide_w, gy + guide_h, COLOR_GOLD, length=20, thickness=2)

        banner_y, banner_h = 600, 98
        draw_panel(frame, gx, banner_y, gx + guide_w, banner_y + banner_h, (26, 18, 22), COLOR_GOLD, COLOR_CRIMSON, alpha=0.88, corner_len=14)

        finish_w, finish_h = 225, 50
        finish_x = gx + guide_w - finish_w - 18
        finish_y = gy + guide_h - finish_h - 18
        is_hover_finish = bool(
            self.hand_detected
            and index_pos
            and finish_x <= index_pos[0] <= finish_x + finish_w
            and finish_y <= index_pos[1] <= finish_y + finish_h
        )
        cv2.rectangle(
            frame,
            (finish_x, finish_y),
            (finish_x + finish_w, finish_y + finish_h),
            (45, 155, 60) if is_hover_finish else (30, 90, 40),
            -1,
        )
        cv2.rectangle(frame, (finish_x, finish_y), (finish_x + finish_w, finish_y + finish_h), COLOR_GREEN, 2)
        draw_arcade_corners(frame, finish_x, finish_y, finish_x + finish_w, finish_y + finish_h, COLOR_GOLD, length=10, thickness=2)

        elem_color = ELEMENTS[self.current_element]["color_bgr"]
        if self.hand_detected and index_pos:
            cv2.circle(frame, index_pos, 15, elem_color, 2)
            cv2.circle(frame, index_pos, 6, (255, 255, 255) if is_pinching else elem_color, -1)
            # Only draw inside the forge box (avoid painting over buttons)
            in_canvas = gx + 6 <= index_pos[0] <= gx + guide_w - 6 and gy + 6 <= index_pos[1] <= gy + guide_h - 6
            if is_pinching and in_canvas and not is_hover_finish:
                if self.prev_finger_pos is not None:
                    cv2.line(self.draw_canvas, self.prev_finger_pos, index_pos, elem_color, 14)
                    cv2.circle(self.draw_canvas, index_pos, 7, elem_color, -1)
                    if random.random() < 0.35:
                        self.particles.append(
                            Particle(
                                index_pos[0], index_pos[1],
                                random.uniform(-60, 60), random.uniform(-60, 60),
                                elem_color, radius=4, life=0.45,
                            )
                        )
                self.prev_finger_pos = index_pos
            else:
                self.prev_finger_pos = None
        else:
            self.prev_finger_pos = None

        stroke_mask = cv2.cvtColor(self.draw_canvas, cv2.COLOR_BGR2GRAY)
        _, mask_bin = cv2.threshold(stroke_mask, 10, 255, cv2.THRESH_BINARY)
        frame[:] = cv2.add(cv2.bitwise_and(frame, frame, mask=cv2.bitwise_not(mask_bin)), self.draw_canvas)

        if is_hover_finish and (is_pinching or self.mouse_down):
            self.activate_weapon_and_stats()

    def _step_battle_geometry(self, frame, index_pos, hand_angle, dt, now):
        aim_x, aim_y = self.last_valid_hand_pos
        if self.hand_detected and index_pos:
            aim_x, aim_y = index_pos

        # ICE: Deep Freeze slows BOTH boss movement AND projectiles by 50%!
        slow_mod = 0.50 if (self.custom_weapon.element_key == "ICE" and (now - self.last_hit_time) < 2.0) else 1.0
        boss_event = self.boss.update(dt=dt, slow_factor=slow_mod, player_pos=(aim_x, aim_y))
        if boss_event == "LASER_FIRED":
            self.sound.play("laser")
            self.trigger_shake(0.18, 6)

        # FIRE: Burn DoT tick (25 dmg every 0.5s)
        if self.custom_weapon.element_key == "FIRE" and self.boss_burn_timer > 0:
            self.boss_burn_timer = max(0.0, self.boss_burn_timer - dt)
            if now - self.last_burn_tick >= 0.50:
                self.last_burn_tick = now
                burn_dmg = 25
                self.boss.take_damage(burn_dmg)
                self.total_damage_dealt += burn_dmg
                self.floating_texts.append(
                    FloatingText(f"BURN -{burn_dmg}", self.boss.cx + random.randint(-40, 40), self.boss.cy + random.randint(-25, 25), color=RGB_ORANGE, font_size=22)
                )

        # TOXIC: Poison DoT tick (3 dmg per stack, max 15)
        if self.custom_weapon.element_key == "TOXIC" and self.boss_poison_stacks > 0:
            if now - self.last_poison_tick >= 0.50:
                self.last_poison_tick = now
                p_dmg = self.boss_poison_stacks * 3
                self.boss.take_damage(p_dmg)
                self.total_damage_dealt += p_dmg
                self.floating_texts.append(
                    FloatingText(f"POISON x{self.boss_poison_stacks} -{p_dmg}", self.boss.cx + random.randint(-30, 30), self.boss.cy + 30, color=RGB_GREEN, font_size=22)
                )

        # ICE: Frost Shield Recharge (3.8s without damage)
        if self.custom_weapon.element_key == "ICE" and not self.ice_shield_ready:
            if now - self.last_player_hurt_time >= 3.8:
                self.ice_shield_ready = True
                self.sound.play("shield")
                self.floating_texts.append(FloatingText("[ FROST SHIELD RESTORED! ]", aim_x, aim_y - 45, color=RGB_CYAN, font_size=22))

        # Boss attack cadence
        attack_interval = 1.35 if self.boss.form == 2 else 1.70
        if now - self.last_boss_attack_time >= attack_interval:
            atk_roll = random.random()
            if self.boss.form == 1:
                if atk_roll < 0.35:
                    self.boss.charge_laser(target_x=aim_x)
                elif atk_roll < 0.70:
                    self.boss.shoot_spread(aim_x, aim_y)
                else:
                    self.boss.shoot_homing(aim_x, aim_y)
            else:
                if atk_roll < 0.25:
                    self.boss.shoot_meteor_rain()
                elif atk_roll < 0.45:
                    self.boss.charge_laser(target_x=aim_x)
                elif atk_roll < 0.65:
                    self.boss.shoot_spiral_nova()
                elif atk_roll < 0.85:
                    self.boss.shoot_spread(aim_x, aim_y)
                else:
                    self.boss.shoot_homing(aim_x, aim_y)
            self.last_boss_attack_time = now

        # Player weapon, slashing, and dodge hurtbox (only when hand is detected)
        if self.hand_detected and index_pos:
            hand_center = index_pos
            if self.slash_trail:
                prev_p = self.slash_trail[-1]
                speed_px_per_sec = math.hypot(hand_center[0] - prev_p[0], hand_center[1] - prev_p[1]) / dt
            else:
                speed_px_per_sec = 0.0

            self.slash_trail.append(hand_center)
            if len(self.slash_trail) > 8:
                self.slash_trail.pop(0)

            elem_color = self.custom_weapon.element_data["color_bgr"]
            for i in range(1, len(self.slash_trail)):
                cv2.line(frame, self.slash_trail[i - 1], self.slash_trail[i], elem_color, max(2, i * 2))

            overlay_weapon_on_frame(frame, self.custom_weapon.sprite_rgba, hand_center[0], hand_center[1], hand_angle, scale=0.72, anchor_bottom=True)

            # Player Dodge Core Indicator
            pulse_ring = int(math.sin(now * 10.0) * 3)
            cv2.circle(frame, hand_center, 14 + pulse_ring, elem_color, 2)
            cv2.circle(frame, hand_center, 7, (255, 255, 255), -1)
            cv2.circle(frame, hand_center, 3, elem_color, -1)

            if self.custom_weapon.element_key == "ICE" and self.ice_shield_ready:
                for fi in range(4):
                    ang = now * 4.2 + fi * (math.pi / 2)
                    fx = int(hand_center[0] + math.cos(ang) * 28)
                    fy = int(hand_center[1] + math.sin(ang) * 28)
                    cv2.circle(frame, (fx, fy), 5, (255, 235, 50), -1)
                    cv2.circle(frame, (fx, fy), 2, (255, 255, 255), -1)

            # Slash collision with Santa Boss (450 px/sec ~= 15 px/frame at 30 FPS)
            boss_dist = math.hypot(hand_center[0] - self.boss.cx, hand_center[1] - self.boss.cy)
            weapon_reach = self.boss.hitbox_radius + self.custom_weapon.reach * 0.80
            if boss_dist < weapon_reach and speed_px_per_sec > 420.0 and (now - self.last_hit_time) >= 0.16:
                self._apply_player_slash(hand_center, elem_color, now)

            # Projectile collisions
            for proj in self.boss.projectiles:
                if not proj.alive:
                    continue
                if math.hypot(hand_center[0] - proj.x, hand_center[1] - proj.y) < (proj.radius + 8):
                    proj.alive = False
                    p_dmg = 14 if proj.is_homing else (16 if proj.is_meteor else 10)
                    self._apply_player_damage(p_dmg, hand_center, now, label=f"-{p_dmg} HP")

            # Laser beam collision
            if self.boss.laser_state == "FIRING":
                for lx in self.boss.laser_targets:
                    if abs(hand_center[0] - lx) < (self.boss.laser_beam_w // 2):
                        if now - self.last_laser_tick >= 0.35:
                            self.last_laser_tick = now
                            self._apply_player_damage(16, hand_center, now, label="LASER BURN -16 HP")
        else:
            self.slash_trail.clear()

        # Draw Thunder Smite bolts
        self.thunder_bolts = [(pts, exp) for (pts, exp) in self.thunder_bolts if now < exp]
        for pts, _ in self.thunder_bolts:
            for bi in range(len(pts) - 1):
                cv2.line(frame, pts[bi], pts[bi + 1], (0, 235, 255), 4)
                cv2.line(frame, pts[bi], pts[bi + 1], (255, 255, 255), 2)

        self.boss.draw_geometry(frame)

        # Player HUD Panel (Bottom-Left with safe 24px margins)
        p_hud_x, p_hud_y, p_hud_w, p_hud_h = 26, CANVAS_HEIGHT - 86, 330, 62
        draw_panel(frame, p_hud_x, p_hud_y, p_hud_x + p_hud_w, p_hud_y + p_hud_h, (24, 18, 28), COLOR_BORDER, COLOR_GOLD, alpha=0.85, corner_len=12)
        p_bar_x, p_bar_y, p_bar_w, p_bar_h = p_hud_x + 15, p_hud_y + 36, 300, 16
        cv2.rectangle(frame, (p_bar_x - 2, p_bar_y - 2), (p_bar_x + p_bar_w + 2, p_bar_y + p_bar_h + 2), (10, 8, 14), -1)
        p_ratio = max(0.0, self.player_hp / max(1, self.player_max_hp))
        p_fill = int(p_bar_w * p_ratio)
        if p_fill > 0:
            hp_col = (60, 225, 90) if p_ratio > 0.4 else (45, 50, 245)
            cv2.rectangle(frame, (p_bar_x, p_bar_y), (p_bar_x + p_fill, p_bar_y + p_bar_h), hp_col, -1)

        # Stage 1 -> Stage 2 Transition or Win/Loss
        if self.boss.hp <= 0:
            if self.boss.form == 1:
                self.boss.transform_to_form2()
                heal_rec = int(self.player_max_hp * 0.45)
                self.player_hp = min(self.player_max_hp, self.player_hp + heal_rec)
                self.sound.play("fanfare")
                self.trigger_shake(0.35, 12)
                self.floating_texts.append(
                    FloatingText("[ STAGE 2 UNLEASHED ] ซานต้าทมิฬเข้าสู่ร่างจอมมารเหมันต์!", CANVAS_WIDTH // 2, 290, color=RGB_GOLD, font_size=28, duration=2.4)
                )
                self.floating_texts.append(FloatingText(f"+{heal_rec} HP RECOVERED!", 190, CANVAS_HEIGHT - 105, color=RGB_GREEN, font_size=22, duration=1.8))
                for _ in range(45):
                    self.particles.append(
                        Particle(self.boss.cx, self.boss.cy, random.uniform(-420, 420), random.uniform(-420, 420), COLOR_GOLD, radius=8, life=1.0)
                    )
            else:
                self.floating_texts.clear()
                self.particles.clear()
                self.state = STATE_VICTORY
                self.state_elapsed = 0.0
                self.sound.play("fanfare")
        elif self.player_hp <= 0:
            self.floating_texts.clear()
            self.particles.clear()
            self.state = STATE_GAMEOVER
            self.state_elapsed = 0.0

    def _apply_player_slash(self, hand_center, elem_color, now):
        is_crit = random.random() < self.custom_weapon.crit_chance
        combo_mult = min(2.0, 1.0 + self.combo_count * 0.1)
        dmg = int((self.custom_weapon.atk * 1.5 if is_crit else self.custom_weapon.atk) * combo_mult)
        if self.custom_weapon.element_key == "TOXIC":
            dmg = int(dmg * 0.80) + self.boss_poison_stacks * 2
        dmg = max(7 if self.custom_weapon.element_key == "TOXIC" else 8, dmg + random.randint(-2, 3))

        pierce = self.custom_weapon.element_key == "THUNDER"
        hit_result = self.boss.take_damage(dmg, pierce_barrier=pierce)
        self.total_damage_dealt += dmg
        self.combo_count += 1
        self.last_hit_time = now

        self.sound.play("crit" if is_crit else "slash")
        if is_crit:
            self.trigger_shake(0.14, 7)

        for _ in range(14):
            self.particles.append(
                Particle(hand_center[0], hand_center[1], random.uniform(-260, 260), random.uniform(-260, 260), elem_color, radius=5, life=0.5)
            )

        if self.custom_weapon.element_key == "FIRE":
            self.boss_burn_timer = 3.2
            if is_crit:
                cleared = 0
                for proj in self.boss.projectiles:
                    if math.hypot(proj.x - self.boss.cx, proj.y - self.boss.cy) < 230:
                        proj.alive = False
                        cleared += 1
                if cleared > 0:
                    self.floating_texts.append(
                        FloatingText(f"[ FLAME NOVA! {cleared} CLEARED! ]", self.boss.cx, self.boss.cy - 95, color=RGB_ORANGE, font_size=24)
                    )

        if self.custom_weapon.element_key == "THUNDER" and self.combo_count >= 3:
            smite_dmg = random.randint(32, 48)
            self.boss.take_damage(smite_dmg)
            self.total_damage_dealt += smite_dmg
            self.floating_texts.append(
                FloatingText(f"THUNDER SMITE! +{smite_dmg}", self.boss.cx + 95, max(165, self.boss.cy - 35), color=RGB_YELLOW, font_size=26)
            )
            l_pts = [(self.boss.cx + random.randint(-30, 30), 0)]
            for seg_y in range(50, int(self.boss.cy), 45):
                l_pts.append((self.boss.cx + random.randint(-35, 35), seg_y))
            l_pts.append((int(self.boss.cx), int(self.boss.cy)))
            self.thunder_bolts.append((l_pts, now + 0.18))

        if self.custom_weapon.element_key == "TOXIC":
            self.boss_poison_stacks = min(5, self.boss_poison_stacks + 1)
            if self.player_hp < self.player_max_hp:
                self.player_hp = min(self.player_max_hp, self.player_hp + 1)
                self.floating_texts.append(FloatingText("+1 HP LEECH", hand_center[0], hand_center[1] - 42, color=RGB_GREEN, font_size=20))

        if hit_result == "PIERCE_HIT":
            self.floating_texts.append(FloatingText(f"[ PIERCE -{dmg} ]", self.boss.cx - 85, max(170, self.boss.cy - 20), color=RGB_YELLOW, font_size=25))
        elif hit_result == "SHIELD_BROKEN":
            self.sound.play("shield")
            self.floating_texts.append(FloatingText("[ BARRIER BROKEN! ]", self.boss.cx, max(175, self.boss.cy - 20), color=RGB_CYAN, font_size=28))
        elif hit_result == "SHIELD_HIT":
            self.sound.play("shield")
            self.floating_texts.append(FloatingText(f"[ BARRIER -{dmg} ]", self.boss.cx - 85, max(170, self.boss.cy - 20), color=RGB_CYAN, font_size=24))
        else:
            crit_str = "CRITICAL " if is_crit else ""
            side_x = self.boss.cx + random.choice([-110, 110]) + random.randint(-20, 20)
            self.floating_texts.append(
                FloatingText(
                    f"{crit_str}-{dmg}!",
                    max(140, min(CANVAS_WIDTH - 140, side_x)),
                    max(175, self.boss.cy + random.randint(-25, 25)),
                    color=RGB_YELLOW if is_crit else RGB_RED,
                    font_size=28 if is_crit else 24,
                )
            )

    def _apply_player_damage(self, dmg: int, hand_center, now: float, label: str):
        if self.custom_weapon.element_key == "ICE" and self.ice_shield_ready:
            self.ice_shield_ready = False
            self.last_player_hurt_time = now
            self.sound.play("shield")
            self.floating_texts.append(FloatingText("[ FROST SHIELD BLOCKED! ]", hand_center[0], hand_center[1] - 42, color=RGB_CYAN, font_size=24))
            return

        self.player_hp = max(0, self.player_hp - dmg)
        self.combo_count = 0
        self.last_player_hurt_time = now
        self.sound.play("hurt")
        self.trigger_shake(0.16, 8)
        self.floating_texts.append(FloatingText(label, hand_center[0], hand_center[1] - 30, color=RGB_RED, font_size=26))
        for _ in range(10):
            self.particles.append(Particle(hand_center[0], hand_center[1], random.uniform(-200, 200), random.uniform(-200, 200), COLOR_RED, radius=6, life=0.4))

    def _render_text_layer(self, pil_draw, dt: float):
        if self.state == STATE_TITLE:
            draw_thai_centered(pil_draw, "DOODLE BLADE : CHRISTMAS BOSS BATTLE", 640, 152, font_size=36, color=RGB_GOLD)
            draw_thai_centered(pil_draw, "วาดอาวุธกลางอากาศ ปราบซานต้าทมิฬ 2 ร่าง กอบกู้คืนคริสต์มาส!", 640, 208, font_size=24, color=RGB_CYAN)

            rules = [
                "[!] บอสซานต้า 2 ร่าง: ซานต้าทมิฬ (2500 HP) -> มหาจอมมารเหมันต์ (3100 HP)",
                "[!] ระวังระเบิดลูกบอลคริสต์มาส, ฝนกล่องของขวัญ, และลำแสงดาวเหนือคู่!",
                "1. ห้องตีเหล็ก (FORGE): จีบนิ้วชี้+โป้ง วาดอาวุธคู่กายและเลือกธาตุทั้ง 4",
                "2. ระบบหลบหลีก (DODGE): ปัดกระสุนไม่ได้! ขยับมือหลบวิถีกระสุนและเลเซอร์",
                "3. สะบัดมือฟันต่อเนื่องสะสม COMBO เพิ่มพลังทำลายล้างสูงสุด x2.0",
            ]
            for idx, r in enumerate(rules):
                draw_thai_text(pil_draw, r, (240, 268 + idx * 46), font_size=20, color=RGB_WHITE)

            draw_thai_centered(pil_draw, ">>> กด [SPACEBAR] เพื่อเข้าสู่ห้องตีเหล็ก (FORGE) <<<", 640, 565, font_size=26, color=RGB_GREEN)

        elif self.state == STATE_FORGE:
            elem_keys = list(ELEMENTS.keys())
            btn_w, btn_h, spacing = 250, 54, 16
            total_btn_w = len(elem_keys) * btn_w + (len(elem_keys) - 1) * spacing
            start_x = (CANVAS_WIDTH - total_btn_w) // 2
            btn_y = 20

            for i, k in enumerate(elem_keys):
                bx = start_x + i * (btn_w + spacing)
                data = ELEMENTS[k]
                draw_thai_text(pil_draw, data["btn_text"], (bx + 52, btn_y + btn_h // 2), font_size=17, color=data["color_rgb"], anchor="lm")

            cur = ELEMENTS[self.current_element]
            banner_y = 600
            draw_thai_centered(
                pil_draw,
                f"ธาตุที่เลือก: [{cur['tag']}] {cur['name_th']}  |  {cur['desc']}",
                CANVAS_WIDTH // 2,
                banner_y + 30,
                font_size=18,
                color=cur["color_rgb"],
            )
            draw_thai_centered(
                pil_draw,
                "จีบนิ้วชี้+โป้ง = วาดอาวุธ   |   [1-4] เปลี่ยนธาตุ   |   [C] ล้างกระดาน   |   [SPACEBAR] เสกอาวุธ!",
                CANVAS_WIDTH // 2,
                banner_y + 68,
                font_size=17,
                color=RGB_GOLD,
            )

            finish_w, finish_h = 225, 50
            finish_x = start_x + total_btn_w - finish_w - 18
            finish_y = 86 + 502 - finish_h - 18
            draw_thai_centered(pil_draw, "[ ตีเสกอาวุธ (FINISH) ]", finish_x + finish_w // 2, finish_y + finish_h // 2, font_size=18, color=RGB_WHITE)

        elif self.state == STATE_AWAKEN:
            draw_thai_centered(pil_draw, "[ WEAPON AWAKENED ] อาวุธคริสต์มาสได้รับการปลุกพลังแล้ว!", 640, 68, font_size=32, color=RGB_GOLD)
            draw_thai_centered(pil_draw, f"สมญานาม: {self.custom_weapon.name}", 640, 118, font_size=26, color=self.custom_weapon.element_data["color_rgb"])
            draw_thai_centered(pil_draw, f"พลังประจำธาตุ: {self.custom_weapon.element_data['gimmick_name']}", 640, 568, font_size=20, color=RGB_YELLOW)
            draw_thai_centered(
                pil_draw,
                f"Max HP: {self.custom_weapon.max_hp}  |  พลังโจมตี: {self.custom_weapon.atk}  |  คริติคอล: {int(round(self.custom_weapon.crit_chance * 100))}%",
                640,
                614,
                font_size=22,
                color=RGB_WHITE,
            )
            countdown = max(1, 3 - int(self.state_elapsed))
            draw_thai_centered(pil_draw, f"เตรียมเข้าปะทะซานต้าทมิฬใน {countdown}...", 640, 662, font_size=24, color=RGB_CYAN)

        elif self.state == STATE_BATTLE:
            self.boss.draw_labels(pil_draw)
            p_hud_x, p_hud_y = 26, CANVAS_HEIGHT - 86
            draw_thai_text(pil_draw, f"พลังชีวิตผู้เล่น (HP): {self.player_hp} / {self.player_max_hp}", (p_hud_x + 15, p_hud_y + 8), font_size=17, color=RGB_WHITE)

            combo_color = RGB_GOLD if self.combo_count >= 5 else RGB_WHITE
            draw_thai_text(pil_draw, f"COMBO: x{self.combo_count}", (p_hud_x + 348, p_hud_y + 8), font_size=19, color=combo_color)

            if self.custom_weapon.element_key == "ICE":
                g_status = "[ เกราะหิมะ: พร้อมบล็อก 100% ]" if self.ice_shield_ready else "[ เกราะหิมะ: กำลังฟื้นฟู... ]"
                g_color = RGB_CYAN if self.ice_shield_ready else RGB_GRAY
            elif self.custom_weapon.element_key == "FIRE":
                g_status = f"[ เผาผลาญ: {max(0.0, round(self.boss_burn_timer, 1))}s ]" if self.boss_burn_timer > 0 else "[ เพลิง: คริติคอลล้างกระสุน ]"
                g_color = RGB_ORANGE
            elif self.custom_weapon.element_key == "THUNDER":
                g_status = f"[ ทะลวงบาเรีย 70% | สายฟ้า: {min(3, self.combo_count)}/3 ]"
                g_color = RGB_YELLOW
            else:
                g_status = f"[ พิษสะสม: {self.boss_poison_stacks}/5 ชั้น ({self.boss_poison_stacks * 3} dmg, ดูดเลือด 1 HP) ]"
                g_color = RGB_GREEN
            draw_thai_text(pil_draw, g_status, (p_hud_x + 348, p_hud_y + 36), font_size=16, color=g_color)

            draw_thai_text(
                pil_draw,
                f"อาวุธ: {self.custom_weapon.name}",
                (CANVAS_WIDTH - 28, CANVAS_HEIGHT - 48),
                font_size=18,
                color=self.custom_weapon.element_data["color_rgb"],
                anchor="rm",
            )

            if not self.hand_detected:
                draw_thai_centered(
                    pil_draw,
                    "[ ไม่พบมือ: ยกมือขึ้นมาหน้ากล้องเพื่อควบคุมอาวุธ ]",
                    CANVAS_WIDTH // 2,
                    CANVAS_HEIGHT - 110,
                    font_size=19,
                    color=RGB_GOLD,
                )

        elif self.state == STATE_VICTORY:
            draw_thai_centered(pil_draw, ">> MERRY VICTORY! กอบกู้คริสต์มาสสำเร็จ! <<", 640, 200, font_size=34, color=RGB_GOLD)
            draw_thai_centered(pil_draw, "คุณโค่นซานต้าทมิฬและมหาจอมมารเหมันต์ลงได้อย่างงดงาม!", 640, 268, font_size=24, color=RGB_CYAN)
            draw_thai_centered(
                pil_draw,
                f"อาวุธคู่กาย: {self.custom_weapon.name}  |  ดาเมจรวม: {self.total_damage_dealt}",
                640,
                355,
                font_size=22,
                color=RGB_WHITE,
            )
            draw_thai_centered(pil_draw, "กด [SPACEBAR] เพื่อวาดอาวุธใหม่   |   กด [Q] เพื่อออก", 640, 490, font_size=23, color=RGB_GREEN)

        elif self.state == STATE_GAMEOVER:
            draw_thai_centered(pil_draw, "[ DEFEAT ] คริสต์มาสถูกช่วงชิงไปแล้ว...", 640, 205, font_size=38, color=RGB_RED)
            draw_thai_centered(pil_draw, f"คุณพ่ายแพ้ใน [STAGE {self.boss.form}/2]  |  ดาเมจรวม: {self.total_damage_dealt}", 640, 275, font_size=24, color=RGB_ORANGE)
            draw_thai_centered(pil_draw, "ระวังฝนกล่องของขวัญและลำแสงดาวเหนือคู่ในร่าง 2 ขยับมือหลบตลอดเวลา!", 640, 345, font_size=20, color=RGB_WHITE)
            draw_thai_centered(pil_draw, "กด [SPACEBAR] เพื่อสร้างอาวุธใหม่แล้วท้าทายอีกครั้ง", 640, 480, font_size=24, color=RGB_GOLD)

        # Floating combat text (clamped below top Boss HUD during BATTLE)
        alive_ft = []
        for ft in self.floating_texts:
            if ft.update(dt):
                if self.state == STATE_BATTLE and ft.y < 145:
                    ft.y = 145
                ft.draw(pil_draw, draw_thai_centered)
                alive_ft.append(ft)
        self.floating_texts = alive_ft
