"""Entry point for Doodle Blade: Christmas Boss Battle (Pygame-CE + MediaPipe)."""

import time
import cv2
import numpy as np
import pygame

from src.config import CANVAS_WIDTH, CANVAS_HEIGHT
from src.pygame_game import PygameDoodleBlade
from src.tracking.mediapipe_tracker import MediaPipeHandTracker


def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)

    tracker = MediaPipeHandTracker()
    app = PygameDoodleBlade(sound_enabled=True, headless=False)
    clock = pygame.time.Clock()
    last_time = time.perf_counter()

    running = True
    try:
        while running:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            for event in pygame.event.get():
                if not app.handle_pygame_event(event):
                    running = False
                    break
            if not running:
                break

            ok, raw_frame = cap.read()
            if ok:
                raw_frame = cv2.flip(raw_frame, 1)
                rgb = cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB)
                tracking_frame = tracker.process(rgb, dt)
            else:
                raw_frame = None
                tracking_frame = None

            app.update_and_render(raw_frame, tracking_frame, dt)
            pygame.display.flip()
            clock.tick(60)
    finally:
        tracker.close()
        cap.release()
        pygame.quit()


if __name__ == "__main__":
    main()
