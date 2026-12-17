"""Decoupled Python CV Backend + HTTP Static & Leaderboard API Server.

- Serves the Web Pixel-Art Frontend (`web/`) on http://localhost:8080
- Exposes REST Leaderboard API (`/api/leaderboard` GET/POST) backed by `data/scores.json`
- Streams real-time MediaPipe hand tracking over WebSocket (`ws://localhost:8765`)
  (Supports `--no-camera` mode for mouse-only / automated browser QA!)
"""

import argparse
import asyncio
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WEB_DIR = os.path.join(ROOT, "web")
sys.path.insert(0, ROOT)

from src.config import CANVAS_WIDTH, CANVAS_HEIGHT
from src.leaderboard import LeaderboardManager

leaderboard = LeaderboardManager()


class GameHTTPHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def log_message(self, format, *args):
        # Keep console clean
        pass

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/leaderboard"):
            self._send_json({"top": leaderboard.get_top(5)})
            return
        super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/leaderboard"):
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
                pos, entry = leaderboard.add_entry(
                    name=data.get("name", "PLAYER"),
                    score=int(data.get("score", 0)),
                    rank=data.get("rank", "C"),
                    element=data.get("element", "FIRE"),
                    stage=int(data.get("stage", 1)),
                    time_sec=float(data.get("time_sec", 0.0)),
                )
                self._send_json({"position": pos, "entry": entry, "top": leaderboard.get_top(5)}, status=201)
            except Exception as e:
                self._send_json({"error": str(e)}, status=400)
            return
        self.send_error(404)


def start_http_server(port: int):
    server = ThreadingHTTPServer(("127.0.0.1", port), GameHTTPHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"[HTTP] Web Game running at http://127.0.0.1:{port}")
    return server


async def run_ws_server(ws_port: int, enable_camera: bool):
    import websockets

    clients = set()

    async def handler(websocket):
        clients.add(websocket)
        try:
            await websocket.wait_closed()
        finally:
            clients.discard(websocket)

    async with websockets.serve(handler, "127.0.0.1", ws_port):
        print(f"[WS] Tracking stream running at ws://127.0.0.1:{ws_port} (camera={'ON' if enable_camera else 'OFF'})")
        if not enable_camera:
            while True:
                await asyncio.sleep(0.5)

        import cv2
        from src.tracking.mediapipe_tracker import MediaPipeHandTracker

        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
        tracker = MediaPipeHandTracker()
        last_t = time.perf_counter()

        try:
            while True:
                now = time.perf_counter()
                dt = max(0.005, min(now - last_t, 0.1))
                last_t = now

                if not clients:
                    await asyncio.sleep(0.05)
                    continue

                ok, raw = cap.read()
                if not ok:
                    await asyncio.sleep(0.03)
                    continue

                flipped = cv2.flip(raw, 1)
                rgb = cv2.cvtColor(flipped, cv2.COLOR_BGR2RGB)
                tf = tracker.process(rgb, dt)

                payload = {
                    "hand_detected": tf.hand_detected,
                    "x": round(tf.pointer_pos[0] / CANVAS_WIDTH, 4) if tf.pointer_pos else None,
                    "y": round(tf.pointer_pos[1] / CANVAS_HEIGHT, 4) if tf.pointer_pos else None,
                    "is_pinching": tf.is_pinching,
                    "hand_angle": round(tf.hand_angle, 1),
                    "depth_m": tf.depth_m,
                }
                msg = json.dumps(payload)
                dead = []
                for ws in list(clients):
                    try:
                        await ws.send(msg)
                    except Exception:
                        dead.append(ws)
                for ws in dead:
                    clients.discard(ws)

                await asyncio.sleep(0.016)
        finally:
            tracker.close()
            cap.release()


def main():
    parser = argparse.ArgumentParser(description="OpenHouse_Game-CS67 Web + CV Server")
    parser.add_argument("--http-port", type=int, default=5500)
    parser.add_argument("--ws-port", type=int, default=8765)
    parser.add_argument("--no-camera", action="store_true", help="Disable webcam (mouse/QA mode)")
    args = parser.parse_args()

    start_http_server(args.http_port)
    asyncio.run(run_ws_server(args.ws_port, enable_camera=not args.no_camera))


if __name__ == "__main__":
    main()
