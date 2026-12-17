"""Visual effects: particles, floating damage text, and ambient Christmas snow."""

import math
import random
import cv2
from src.config import CANVAS_WIDTH, CANVAS_HEIGHT, RGB_YELLOW


class Snowflake:
    """Ambient gentle snowfall for the Christmas theme."""

    def __init__(self):
        self.x = random.uniform(0, CANVAS_WIDTH)
        self.y = random.uniform(0, CANVAS_HEIGHT)
        self.vy = random.uniform(35.0, 95.0)       # px/sec
        self.drift_phase = random.uniform(0, math.tau)
        self.drift_amp = random.uniform(12.0, 32.0)
        self.radius = random.choice([1, 2, 2, 3])
        self.color = random.choice([(255, 250, 240), (245, 230, 210), (255, 240, 220)])

    def update(self, dt: float):
        self.drift_phase += dt * 1.8
        self.y += self.vy * dt
        self.x += math.sin(self.drift_phase) * self.drift_amp * dt
        if self.y > CANVAS_HEIGHT + 8:
            self.y = -8.0
            self.x = random.uniform(0, CANVAS_WIDTH)
        if self.x < -10:
            self.x = CANVAS_WIDTH + 10
        elif self.x > CANVAS_WIDTH + 10:
            self.x = -10

    def draw(self, img):
        cv2.circle(img, (int(self.x), int(self.y)), self.radius, self.color, -1)


class Particle:
    def __init__(self, x, y, vx, vy, color, radius=5, life=0.7, gravity=180.0):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)       # px/sec
        self.vy = float(vy)       # px/sec
        self.color = color
        self.radius = radius
        self.max_life = max(0.05, float(life))
        self.life = self.max_life
        self.gravity = float(gravity)

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.life -= dt
        return self.life > 0

    def draw(self, img):
        if self.life <= 0:
            return
        alpha = max(0.0, self.life / self.max_life)
        cur_radius = max(1, int(self.radius * alpha))
        cv2.circle(img, (int(self.x), int(self.y)), cur_radius, self.color, -1)


class FloatingText:
    def __init__(self, text, x, y, color=RGB_YELLOW, font_size=26, duration=0.9, vy=-85.0):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.font_size = font_size
        self.duration = max(0.1, float(duration))
        self.elapsed = 0.0
        self.vy = float(vy)  # px/sec

    def update(self, dt: float) -> bool:
        self.y += self.vy * dt
        self.elapsed += dt
        return self.elapsed < self.duration

    def draw(self, pil_draw, draw_centered_fn):
        alpha = max(0.0, 1.0 - (self.elapsed / self.duration))
        if alpha <= 0:
            return
        r, g, b = self.color
        cur_col = (int(r * alpha), int(g * alpha), int(b * alpha))
        draw_centered_fn(
            pil_draw,
            self.text,
            int(self.x),
            int(self.y),
            font_size=self.font_size,
            color=cur_col,
            glow=(0, 0, 0),
        )
