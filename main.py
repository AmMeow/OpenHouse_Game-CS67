"""Entry point for Doodle Blade: Christmas Boss Battle (Beta)."""

import time
import cv2
import numpy as np

from src.config import CANVAS_WIDTH, CANVAS_HEIGHT, WINDOW_TITLE
from src.game import DoodleBladeGame
from src.tracking.mediapipe_tracker import MediaPipeHandTracker


def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CANVAS_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CANVAS_HEIGHT)

    tracker = MediaPipeHandTracker()
    game = DoodleBladeGame(sound_enabled=True)

    cv2.namedWindow(WINDOW_TITLE)
    cv2.setMouseCallback(WINDOW_TITLE, game.on_mouse)

    last_time = time.perf_counter()
    try:
        while True:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            success, raw_frame = cap.read()
            if not success:
                raw_frame = np.zeros((CANVAS_HEIGHT, CANVAS_WIDTH, 3), dtype=np.uint8)
            else:
                raw_frame = cv2.flip(raw_frame, 1)

            rgb = cv2.cvtColor(cv2.resize(raw_frame, (CANVAS_WIDTH, CANVAS_HEIGHT)), cv2.COLOR_BGR2RGB)
            tracking_frame = tracker.process(rgb, dt)
            rendered = game.step(raw_frame, tracking_frame, dt)

            cv2.imshow(WINDOW_TITLE, rendered)
            key = cv2.waitKey(1) & 0xFF
            if key != 255:
                if not game.handle_key(key):
                    break
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
