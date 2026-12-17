---
name: python-cv-gamedev
description: Engineering best practices for Python + OpenCV + Computer Vision games: real delta-time physics, pluggable tracker abstraction (MediaPipe/RTMLib/Depth), clean state machines, and deterministic testing.
---

# Python CV Game Development Skill

Use this skill when writing or refactoring game architecture, physics, tracking, or rendering code.

## 1. Frame-Rate Independence (Real Delta Time)
- Never hardcode `dt = 0.033` in updates.
- Compute real `dt = min(now - last_time, 0.1)` in the main loop and pass `dt` to every `update(dt)` method (boss movement, projectiles, particles, floating text, DoT timers, laser timers).
- Scale velocities in **pixels per second** (not pixels per frame) so 30 FPS and 60 FPS play identically.

## 2. Pluggable Tracking Abstraction
- Game logic must NEVER depend directly on `mediapipe` or `cv2.VideoCapture`.
- All input flows through a normalized `TrackingFrame` dataclass (`hand_detected`, `pointer_pos`, `wrist_pos`, `is_pinching`, `hand_angle`, `depth_m`, `body_center`).
- Implement `BaseTracker` subclasses:
  - `MediaPipeHandTracker` (Beta CPU default)
  - `MockScriptedTracker` (Automated QA & Headless Testing)
  - Future: `RTMLibWholeBodyTracker`, `DepthCameraTracker`
- Apply light smoothing (e.g. exponential / One-Euro filter) to raw landmarks to reduce webcam jitter without adding sluggish lag.

## 3. State Hygiene & Zero-Leak Resets
- Every transition to a new run (`TITLE/VICTORY/GAMEOVER -> FORGE`) must call a single `reset_run()` method that resets: `boss`, `player_hp`, `combo_count`, `total_damage_dealt`, `particles`, `floating_texts`, `slash_trail`, and all elemental timers/stacks.
- Guard keyboard shortcuts by `self.state` (e.g., `1-4` element switching is ONLY allowed in `STATE_FORGE`, never during `STATE_BATTLE`).

## 4. Systematic Debugging & Verification
- Before fixing a bug, reproduce it with a unit test or headless scenario.
- After fixing, re-run the full test suite (`pytest`) and visual QA runner to ensure zero regressions.
