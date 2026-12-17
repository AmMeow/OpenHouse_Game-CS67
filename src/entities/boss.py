"""Christmas Villain Santa Boss (2 Forms) and festive projectiles using real delta time."""

import math
import random
import cv2
import numpy as np
from src.config import (
    CANVAS_WIDTH,
    CANVAS_HEIGHT,
    COLOR_GOLD,
    COLOR_CRIMSON,
    RGB_GOLD,
    RGB_PURPLE,
    RGB_WHITE,
    RGB_CYAN,
    RGB_RED,
)
from src.ui.renderer import draw_arcade_corners, draw_thai_centered


class BossProjectile:
    """Festive hazards: Ornament Bombs, Homing Snow Orbs, and Falling Gift Meteors."""

    def __init__(
        self,
        x,
        y,
        target_x,
        target_y,
        speed=320.0,  # px/sec
        radius=18,
        color=(40, 60, 240),
        is_homing=False,
        is_meteor=False,
    ):
        self.x = float(x)
        self.y = float(y)
        self.speed = float(speed)
        self.radius = int(radius)
        self.color = color
        self.is_homing = is_homing
        self.is_meteor = is_meteor
        self.alive = True
        self.grazed = False
        self.lifetime = 3.2 if is_homing else 6.0
        self.age = 0.0

        if is_meteor:
            self.vx = random.uniform(-45.0, 45.0)
            self.vy = self.speed
        else:
            dx = target_x - x
            dy = target_y - y
            dist = math.hypot(dx, dy) + 1e-5
            self.vx = (dx / dist) * self.speed
            self.vy = (dy / dist) * self.speed

    def update(self, dt: float, target_pos=None, slow_factor: float = 1.0):
        self.age += dt
        if self.is_homing and self.age >= self.lifetime:
            self.alive = False
            return

        if self.is_homing and target_pos:
            tx, ty = target_pos
            dx = tx - self.x
            dy = ty - self.y
            dist = math.hypot(dx, dy) + 1e-5
            desired_vx = (dx / dist) * self.speed
            desired_vy = (dy / dist) * self.speed
            steer = min(1.0, 1.8 * dt)
            self.vx += (desired_vx - self.vx) * steer
            self.vy += (desired_vy - self.vy) * steer

        self.x += self.vx * dt * slow_factor
        self.y += self.vy * dt * slow_factor
        if self.x < -60 or self.x > CANVAS_WIDTH + 60 or self.y < -60 or self.y > CANVAS_HEIGHT + 60:
            self.alive = False

    def draw(self, img):
        if not self.alive:
            return
        ix, iy = int(self.x), int(self.y)

        if self.is_homing:
            remaining = self.lifetime - self.age
            if remaining < 0.85 and int(self.age * 22) % 2 == 0:
                return

        if self.is_meteor:
            # Wrapped Explosive Gift Box!
            r = self.radius
            cv2.line(img, (ix, iy), (int(ix - self.vx * 0.08), int(iy - self.vy * 0.08)), (40, 160, 255), 5)
            cv2.rectangle(img, (ix - r, iy - r), (ix + r, iy + r), (35, 35, 225), -1)
            cv2.rectangle(img, (ix - r, iy - r), (ix + r, iy + r), (40, 215, 255), 2)
            # Gold Ribbon cross
            cv2.line(img, (ix, iy - r), (ix, iy + r), (40, 215, 255), 4)
            cv2.line(img, (ix - r, iy), (ix + r, iy), (40, 215, 255), 4)
        elif self.is_homing:
            # Cursed Homing Snow-Star Orb
            cv2.circle(img, (ix, iy), self.radius + 6, (240, 60, 220), 2)
            cv2.circle(img, (ix, iy), self.radius, (180, 30, 210), -1)
            cv2.circle(img, (ix, iy), max(3, self.radius - 7), (255, 220, 255), -1)
        else:
            # Christmas Ornament Bomb with gold topper
            cv2.circle(img, (ix, iy), self.radius + 5, (40, 210, 255), 2)
            cv2.circle(img, (ix, iy), self.radius, self.color, -1)
            cv2.circle(img, (ix - 4, iy - 4), max(2, self.radius // 3), (255, 255, 255), -1)
            cv2.rectangle(img, (ix - 5, iy - self.radius - 5), (ix + 5, iy - self.radius + 2), (40, 210, 255), -1)


class BonusGift:
    """Floating green bonus Christmas gift: slash to heal +15 HP & earn +500 score!"""

    def __init__(self):
        from_left = random.random() < 0.5
        self.x = -30.0 if from_left else float(CANVAS_WIDTH + 30)
        self.base_y = random.uniform(330.0, 455.0)
        self.y = self.base_y
        self.vx = random.uniform(135.0, 185.0) * (1.0 if from_left else -1.0)
        self.phase = random.uniform(0.0, math.tau)
        self.radius = 28
        self.alive = True

    def update(self, dt: float):
        self.phase += dt * 3.4
        self.x += self.vx * dt
        self.y = self.base_y + math.sin(self.phase) * 28.0
        if self.x < -70 or self.x > CANVAS_WIDTH + 70:
            self.alive = False


class SantaBoss:
    """2-Stage Christmas Villain Boss: Dark Santa -> Krampus Santa Overlord."""

    def __init__(self):
        self.form = 1
        self.max_hp = 2500
        self.hp = 2500
        self.cx = CANVAS_WIDTH // 2
        self.cy = 255
        self.hitbox_radius = 115
        self.time_offset = 0.0
        self.hurt_timer = 0.0

        self.shield_max = 400
        self.shield_hp = 0
        self.shield_active = False

        self.laser_state = "IDLE"
        self.laser_timer = 0.0
        self.laser_targets = [640]
        self.laser_beam_w = 130

        self.hit_combo_count = 0
        self.dash_cooldown = 0.0
        self.projectiles = []

    def transform_to_form2(self):
        self.form = 2
        self.max_hp = 3100
        self.hp = 3100
        self.shield_max = 450
        self.shield_hp = 450
        self.shield_active = True
        self.hitbox_radius = 125
        self.projectiles.clear()
        self.laser_state = "IDLE"

    def trigger_shield(self):
        self.shield_hp = self.shield_max
        self.shield_active = True

    def update(self, dt: float, slow_factor: float = 1.0, player_pos=(640, 550)):
        speed_mod = 1.28 if self.form == 2 else 1.15
        self.time_offset += 1.35 * dt * slow_factor * speed_mod

        if self.form == 1:
            self.cx = CANVAS_WIDTH // 2 + int(math.sin(self.time_offset * 1.5) * 175)
            self.cy = 255 + int(math.cos(self.time_offset * 2.3) * 28)
        else:
            self.cx = CANVAS_WIDTH // 2 + int(math.sin(self.time_offset * 1.8) * 215)
            self.cy = 260 + int(math.sin(self.time_offset * 3.4) * 38)

        if self.hurt_timer > 0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
        if self.dash_cooldown > 0:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)

        for p in self.projectiles:
            p.update(dt=dt, target_pos=player_pos, slow_factor=slow_factor)
        self.projectiles = [p for p in self.projectiles if p.alive]

        if self.laser_state == "CHARGING":
            self.laser_timer -= dt
            if self.laser_timer <= 0:
                self.laser_state = "FIRING"
                self.laser_timer = 1.0
                return "LASER_FIRED"
        elif self.laser_state == "FIRING":
            self.laser_timer -= dt
            if self.laser_timer <= 0:
                self.laser_state = "IDLE"
        return None

    # --- Attack Patterns (velocities in px/sec) ---
    def shoot_spread(self, target_x=640, target_y=550):
        spread_angles = [-42, -28, -14, 0, 14, 28, 42] if self.form == 2 else [-30, -10, 10, 30]
        base_angle = math.atan2(target_y - self.cy, target_x - self.cx)
        for ang_deg in spread_angles:
            rad = base_angle + math.radians(ang_deg)
            tx = self.cx + math.cos(rad) * 600
            ty = self.cy + math.sin(rad) * 600
            spd = 360.0 if self.form == 1 else 400.0
            col = (40, 45, 235) if self.form == 1 else (30, 175, 65)
            self.projectiles.append(BossProjectile(self.cx, self.cy + 35, tx, ty, speed=spd, radius=17, color=col))

    def shoot_homing(self, target_x=640, target_y=550):
        offsets = [-90, 0, 90] if self.form == 2 else [-85, 85]
        spd = 250.0 if self.form == 1 else 280.0
        for off in offsets:
            self.projectiles.append(
                BossProjectile(
                    self.cx + off,
                    self.cy + 25,
                    target_x,
                    target_y,
                    speed=spd,
                    radius=20,
                    color=(190, 30, 220),
                    is_homing=True,
                )
            )

    def shoot_meteor_rain(self):
        for _ in range(4):
            mx = random.randint(120, CANVAS_WIDTH - 120)
            my = random.randint(-40, 0)
            spd = random.uniform(310.0, 405.0)
            self.projectiles.append(
                BossProjectile(mx, my, mx, CANVAS_HEIGHT, speed=spd, radius=19, color=(35, 35, 230), is_meteor=True)
            )

    def shoot_spiral_nova(self):
        count = 12
        for i in range(count):
            angle = i * (math.tau / count)
            tx = self.cx + math.cos(angle) * 500
            ty = self.cy + math.sin(angle) * 500
            col = (40, 210, 255) if i % 2 == 0 else (40, 45, 235)
            self.projectiles.append(BossProjectile(self.cx, self.cy, tx, ty, speed=320.0, radius=16, color=col))

    def charge_laser(self, target_x=640):
        if self.laser_state == "IDLE":
            self.laser_state = "CHARGING"
            self.laser_timer = 1.05 if self.form == 2 else 1.15
            if self.form == 1:
                self.laser_targets = [max(130, min(target_x, CANVAS_WIDTH - 130))]
            else:
                self.laser_targets = [
                    max(130, min(target_x - 145, CANVAS_WIDTH - 130)),
                    max(130, min(target_x + 145, CANVAS_WIDTH - 130)),
                ]

    def try_dash(self):
        if self.dash_cooldown <= 0.0:
            self.cx = random.choice([CANVAS_WIDTH // 2 - 260, CANVAS_WIDTH // 2 + 260])
            self.dash_cooldown = 1.8
            self.hit_combo_count = 0
            return True
        return False

    def take_damage(self, dmg: int, pierce_barrier: bool = False) -> str:
        if self.shield_active:
            if pierce_barrier:
                pierce_dmg = int(dmg * 0.70)
                shield_dmg = max(1, dmg - pierce_dmg)
                self.hp = max(0, self.hp - pierce_dmg)
                self.shield_hp -= shield_dmg
                self.hurt_timer = 0.18
                if self.shield_hp <= 0:
                    self.shield_active = False
                    self.shield_hp = 0
                    return "SHIELD_BROKEN"
                return "PIERCE_HIT"
            else:
                self.shield_hp -= dmg
                if self.shield_hp <= 0:
                    self.shield_active = False
                    self.shield_hp = 0
                    return "SHIELD_BROKEN"
                return "SHIELD_HIT"

        self.hp = max(0, self.hp - dmg)
        self.hurt_timer = 0.18
        self.hit_combo_count += 1
        if self.hit_combo_count >= 4:
            self.try_dash()
        return "NORMAL_HIT"

    def draw_geometry(self, img):
        ix, iy = int(self.cx), int(self.cy)
        is_hurt = self.hurt_timer > 0
        pulse = int(math.sin(self.time_offset * 4.5) * 8)

        if self.form == 1:
            # --- STAGE 1: DARK SANTA CLAUS ---
            coat_col = (40, 35, 195) if not is_hurt else (180, 180, 255)
            trim_col = (240, 240, 250)
            outline_col = (40, 210, 255) if not is_hurt else (255, 255, 255)

            # Outer winter aura
            cv2.circle(img, (ix, iy), self.hitbox_radius + pulse, (60, 50, 140), 2)

            # Santa coat shoulders & gift-sack fists
            cv2.ellipse(img, (ix, iy + 55), (96, 46), 0, 180, 360, coat_col, -1)
            cv2.ellipse(img, (ix, iy + 55), (96, 46), 0, 180, 360, outline_col, 3)
            # Belt buckle
            cv2.rectangle(img, (ix - 22, iy + 46), (ix + 22, iy + 68), (20, 20, 28), -1)
            cv2.rectangle(img, (ix - 16, iy + 50), (ix + 16, iy + 64), COLOR_GOLD, 3)

            # Floating dark gift sacks (left & right)
            for sx in (ix - 102, ix + 102):
                cv2.circle(img, (sx, iy + 36), 26, (35, 35, 160), -1)
                cv2.circle(img, (sx, iy + 36), 26, COLOR_GOLD, 2)
                cv2.line(img, (sx, iy + 10), (sx, iy + 62), COLOR_GOLD, 2)

            # Face & Shadowed Hood
            cv2.circle(img, (ix, iy - 6), 66, (32, 26, 42), -1)
            cv2.circle(img, (ix, iy - 6), 66, outline_col, 3)

            # Flowing White-Silver Beard
            beard_pts = np.array(
                [[ix - 58, iy + 4], [ix - 42, iy + 54], [ix, iy + 76], [ix + 42, iy + 54], [ix + 58, iy + 4]],
                np.int32,
            )
            cv2.fillPoly(img, [beard_pts], (235, 238, 248))
            cv2.polylines(img, [beard_pts], True, (180, 185, 205), 2)

            # Sinister Glowing Eyes
            for ex in (ix - 22, ix + 22):
                cv2.ellipse(img, (ex, iy - 12), (14, 9), 0, 0, 360, (12, 12, 18), -1)
                cv2.circle(img, (ex, iy - 12), 6, (35, 190, 255), -1)
                cv2.circle(img, (ex, iy - 12), 3, (255, 255, 255), -1)

            # Iconic Santa Hat with drooping pom-pom
            hat_pts = np.array(
                [[ix - 66, iy - 42], [ix - 12, iy - 128], [ix + 78, iy - 95], [ix + 66, iy - 42]], np.int32
            )
            cv2.fillPoly(img, [hat_pts], coat_col)
            cv2.polylines(img, [hat_pts], True, COLOR_GOLD, 3)
            # White fluffy hat trim
            cv2.rectangle(img, (ix - 72, iy - 52), (ix + 72, iy - 32), trim_col, -1)
            cv2.rectangle(img, (ix - 72, iy - 52), (ix + 72, iy - 32), (180, 190, 210), 2)
            # Pom-pom
            pom_y = iy - 92 + int(math.sin(self.time_offset * 5.0) * 6)
            cv2.circle(img, (ix + 84, pom_y), 16, trim_col, -1)
            cv2.circle(img, (ix + 84, pom_y), 16, COLOR_GOLD, 2)

        else:
            # --- STAGE 2: KRAMPUS SANTA OVERLORD ---
            cloak_col = (35, 20, 155) if not is_hurt else (180, 180, 255)
            wing_col = (195, 35, 150)
            antler_col = (40, 210, 255)

            wing_flap = math.sin(self.time_offset * 5.0) * 24
            w1 = np.array([[ix - 45, iy - 15], [int(ix - 195 + wing_flap), iy - 130], [ix - 75, iy - 65]], np.int32)
            w2 = np.array([[ix - 45, iy + 20], [int(ix - 175 + wing_flap), iy + 72], [ix - 75, iy + 40]], np.int32)
            w3 = np.array([[ix + 45, iy - 15], [int(ix + 195 - wing_flap), iy - 130], [ix + 75, iy - 65]], np.int32)
            w4 = np.array([[ix + 45, iy + 20], [int(ix + 175 - wing_flap), iy + 72], [ix + 75, iy + 40]], np.int32)
            for w in (w1, w2, w3, w4):
                cv2.fillPoly(img, [w], wing_col)
                cv2.polylines(img, [w], True, COLOR_GOLD, 3)

            # Giant Krampus / Reindeer Antlers
            left_antler = np.array([[ix - 45, iy - 65], [ix - 115, iy - 135], [ix - 70, iy - 145], [ix - 25, iy - 85]], np.int32)
            right_antler = np.array([[ix + 45, iy - 65], [ix + 115, iy - 135], [ix + 70, iy - 145], [ix + 25, iy - 85]], np.int32)
            cv2.fillPoly(img, [left_antler], (30, 30, 60))
            cv2.fillPoly(img, [right_antler], (30, 30, 60))
            cv2.polylines(img, [left_antler], True, antler_col, 3)
            cv2.polylines(img, [right_antler], True, antler_col, 3)

            cv2.circle(img, (ix, iy), self.hitbox_radius + pulse, (200, 40, 120), 2)
            cv2.circle(img, (ix, iy), 82, cloak_col, -1)
            cv2.circle(img, (ix, iy), 82, COLOR_GOLD, 4)

            # Frosted Dark Beard
            beard_pts = np.array(
                [[ix - 65, iy + 10], [ix - 46, iy + 68], [ix, iy + 92], [ix + 46, iy + 68], [ix + 65, iy + 10]],
                np.int32,
            )
            cv2.fillPoly(img, [beard_pts], (220, 235, 255))
            cv2.polylines(img, [beard_pts], True, (255, 215, 50), 2)

            # Crowned Dark Santa Hat
            hat_pts = np.array([[ix - 64, iy - 48], [ix, iy - 132], [ix + 64, iy - 48]], np.int32)
            cv2.fillPoly(img, [hat_pts], (30, 25, 210))
            cv2.polylines(img, [hat_pts], True, COLOR_GOLD, 3)
            cv2.rectangle(img, (ix - 70, iy - 58), (ix + 70, iy - 40), (245, 245, 255), -1)

            # Blazing Crimson & Frost Eyes
            for ex in (ix - 26, ix + 26):
                cv2.circle(img, (ex, iy - 12), 14, (12, 10, 20), -1)
                cv2.circle(img, (ex, iy - 12), 9, (40, 60, 255), -1)
                cv2.circle(img, (ex, iy - 12), 4, (255, 255, 255), -1)

            # 4 Orbiting Explosive Ornaments
            for i in range(4):
                r_angle = self.time_offset * 3.5 + i * (math.pi / 2)
                rx = ix + int(math.cos(r_angle) * (self.hitbox_radius + 20))
                ry = iy + int(math.sin(r_angle) * (self.hitbox_radius + 20))
                cv2.circle(img, (rx, ry), 10, (40, 210, 255) if i % 2 == 0 else (40, 40, 240), -1)
                cv2.circle(img, (rx, ry), 4, (255, 255, 255), -1)

        # Frost Barrier Ring
        if self.shield_active:
            shield_r = self.hitbox_radius + 38 + int(math.sin(self.time_offset * 6.0) * 8)
            cv2.circle(img, (ix, iy), shield_r, (255, 225, 40), 4)
            cv2.circle(img, (ix, iy), shield_r - 6, (210, 185, 60), 1)

        # North Star Laser Beams
        for lx in self.laser_targets:
            if self.laser_state == "CHARGING":
                blink = int(math.sin(self.time_offset * 22.0) > 0)
                line_color = (40, 40, 255) if blink else (60, 140, 255)
                cv2.line(img, (ix, iy - 10), (int(lx), CANVAS_HEIGHT), line_color, 3)
                cv2.rectangle(
                    img,
                    (int(lx) - self.laser_beam_w // 2, CANVAS_HEIGHT - 120),
                    (int(lx) + self.laser_beam_w // 2, CANVAS_HEIGHT),
                    (40, 40, 220),
                    2,
                )
            elif self.laser_state == "FIRING":
                beam_half = self.laser_beam_w // 2
                cv2.rectangle(img, (int(lx) - beam_half, 0), (int(lx) + beam_half, CANVAS_HEIGHT), (40, 120, 255), -1)
                cv2.rectangle(
                    img, (int(lx) - beam_half + 24, 0), (int(lx) + beam_half - 24, CANVAS_HEIGHT), (180, 235, 255), -1
                )
                cv2.rectangle(img, (int(lx) - 14, 0), (int(lx) + 14, CANVAS_HEIGHT), (255, 255, 255), -1)

        for p in self.projectiles:
            p.draw(img)

        # Boss HP Bar (Top-center with safe top margin for Thai title)
        bar_w, bar_h = 640, 24
        bar_x = (CANVAS_WIDTH - bar_w) // 2
        bar_y = 52

        cv2.rectangle(img, (bar_x - 4, bar_y - 4), (bar_x + bar_w + 4, bar_y + bar_h + 4), (15, 12, 22), -1)
        cv2.rectangle(img, (bar_x - 4, bar_y - 4), (bar_x + bar_w + 4, bar_y + bar_h + 4), COLOR_CRIMSON, 2)
        draw_arcade_corners(img, bar_x - 5, bar_y - 5, bar_x + bar_w + 5, bar_y + bar_h + 5, COLOR_GOLD, length=12, thickness=2)

        ratio = max(0.0, self.hp / self.max_hp)
        fill_w = int(bar_w * ratio)
        fill_color = (45, 50, 245) if ratio < 0.3 else ((40, 200, 255) if ratio < 0.6 else (70, 225, 95))
        if self.form == 2:
            fill_color = (40, 30, 240) if ratio < 0.3 else (210, 45, 225)
        if fill_w > 0:
            cv2.rectangle(img, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), fill_color, -1)

        if self.shield_active:
            s_ratio = max(0.0, self.shield_hp / self.shield_max)
            s_fill_w = int(bar_w * s_ratio)
            s_bar_y = bar_y + bar_h + 6
            cv2.rectangle(img, (bar_x, s_bar_y), (bar_x + bar_w, s_bar_y + 8), (28, 24, 42), -1)
            cv2.rectangle(img, (bar_x, s_bar_y), (bar_x + s_fill_w, s_bar_y + 8), (255, 220, 40), -1)

    def draw_labels(self, pil_draw):
        bar_y = 52
        if self.form == 1:
            boss_title = "STAGE 1/2  |  DARK SANTA"
            title_col = RGB_GOLD
        else:
            boss_title = "STAGE 2/2  |  KRAMPUS SANTA"
            title_col = RGB_PURPLE

        draw_thai_centered(pil_draw, boss_title, CANVAS_WIDTH // 2, bar_y - 24, font_size=22, color=title_col)
        draw_thai_centered(
            pil_draw, f"{self.hp} / {self.max_hp}", CANVAS_WIDTH // 2, bar_y + 12, font_size=16, color=RGB_WHITE
        )

        if self.shield_active:
            draw_thai_centered(
                pil_draw,
                f"FROST BARRIER  {self.shield_hp} / {self.shield_max}",
                CANVAS_WIDTH // 2,
                bar_y + 52,
                font_size=16,
                color=RGB_CYAN,
            )

        if self.laser_state == "CHARGING":
            warn_y = 132 if self.shield_active else 108
            msg = "WARNING! ลำแสงคู่ — หลบด่วน!" if self.form == 2 else "WARNING! ลำแสงดาวเหนือ — หลบด่วน!"
            draw_thai_centered(pil_draw, msg, CANVAS_WIDTH // 2, warn_y, font_size=22, color=RGB_RED)
