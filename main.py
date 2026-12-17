"""Entry point for Doodle Blade: Christmas Boss Battle (Pygame-CE + MediaPipe)."""

import sys
import time
import cv2
import pygame

from src.config import CANVAS_WIDTH, CANVAS_HEIGHT
from src.pygame_game import PygameDoodleBlade
from src.tracking.mediapipe_tracker import MediaPipeHandTracker


def open_webcam():
    """Reliably open webcam on Windows (tries CAP_DSHOW first, then default backend)."""
    backends = [cv2.CAP_DSHOW, cv2.CAP_ANY] if sys.platform.startswith("win") else [cv2.CAP_ANY]
    for backend in backends:
        cap = cv2.VideoCapture(0, backend)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, CANVAS_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CANVAS_HEIGHT)
            ok, frame = cap.read()
            if ok and frame is not None:
                h, w = frame.shape[:2]
                print(f"[CAMERA] Connected ({w}x{h}) via backend={backend}")
                return cap
            cap.release()
    print("[CAMERA] Warning: Could not open webcam (running in Mouse fallback mode).")
    return None


def main():
    cap = open_webcam()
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

            raw_frame = None
            tracking_frame = None
            if cap is not None:
                ok, frame = cap.read()
                if ok and frame is not None:
                    raw_frame = cv2.flip(frame, 1)
                    rgb = cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB)
                    tracking_frame = tracker.process(rgb, dt)

            app.update_and_render(raw_frame, tracking_frame, dt)
            pygame.display.flip()
            clock.tick(60)
    finally:
        tracker.close()
        if cap is not None:
            cap.release()
        pygame.quit()


if __name__ == "__main__":
    main()
