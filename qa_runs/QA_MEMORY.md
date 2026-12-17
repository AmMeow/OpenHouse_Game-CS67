# QA Memory & Defect Log (`OpenHouse_Game-CS67`)

> สมุดจดข้อผิดพลาดถาวรสำหรับระบบ Automated Visual QA Loop
> ทุกครั้งที่รันเทสต์ AI จะอ่านไฟล์นี้ก่อน เพื่อไม่ให้ทำผิดซ้ำ และบันทึกทุกบั๊กที่พบ+วิธีแก้ไว้ที่นี่

## Baseline Known Bugs Imported from Prototype (`Save_Work/weapon_boss_game.py`)
- [x] **BUG-001 (Exploit):** กดปุ่ม `1-4` ระหว่าง `BATTLE` เปลี่ยนธาตุและรีเลือดเต็มได้ → *Fix:* จำกัดปุ่ม `1-4` ให้ทำงานเฉพาะใน `STATE_FORGE`
- [x] **BUG-002 (Tracking):** `last_valid_hand_pos` ไม่เคยถูกอัปเดต ทำให้เวลาหามือไม่เจอบอสเล็งจุดเดิมตลอด → *Fix:* อัปเดต `last_valid_hand_pos` ทุกเฟรมที่ตรวจพบมือ
- [x] **BUG-003 (State Leak):** `total_damage_dealt` ไม่รีเซ็ตเมื่อเริ่มรอบใหม่ → *Fix:* รวมการรีเซ็ตทั้งหมดไว้ใน `reset_run()`
- [x] **BUG-004 (Physics):** ใช้ `dt = 0.033` แบบ Hardcode ทำให้ความเร็วเพี้ยนตาม FPS → *Fix:* คำนวณ `dt` จริง (หน่วยวินาที) และใช้ความเร็วหน่วย `px/sec`
- [x] **BUG-005 (Element Mismatch):** ธาตุ ICE ไม่ได้สโลว์กระสุนตามคำอธิบาย และ THUNDER Crit ไม่ตรงกับ 55% → *Fix:* ส่ง `slow_factor` เข้า `BossProjectile.update(dt, slow_factor)` และปรับสูตร Crit ให้ตรงกับคำอธิบาย 55%

---

## Automated QA Run History
*(จะถูกบันทึกเพิ่มเติมอัตโนมัติทุกรอบที่รัน Visual QA Loop)*

### Run #1 (2026-12-17) — First Visual QA Loop on Christmas Beta
- **Logic Tests:** 6/6 PASSED
- **Screenshots Inspected:** `01_title.png` through `08_gameover.png`
- **Defects Found:**
  - [x] **BUG-006 (`07_victory.png`):** Combat `floating_texts` and `particles` were not cleared on transition to `STATE_VICTORY` / `STATE_GAMEOVER`, causing old text (`[ STAGE 2 UNLEASHED ]`, `THUNDER SMITE!`) to overlap the Victory banner. → *Fix:* Clear `floating_texts` and `particles` on Victory/GameOver transition.
  - [x] **BUG-007 (`04_battle_stage1.png`, `05_battle_laser_charge.png`, `06_battle_stage2.png`):** Boss `cy` (`210–215`) was too close to the top Boss HP Bar (`y=52..76`), and upward-floating damage texts overlapped the HP bar and Laser Warning. → *Fix:* Lowered Boss `cy` to `255–260`, spawned damage text on Santa's flanks, and clamped battle floating text to `y >= 145`.
  - [x] **BUG-008 (`06_battle_stage2.png`):** `[FROST BARRIER]` label touched the bottom of the cyan shield bar. → *Fix:* Adjusted label Y to `bar_y + 52` and Laser Warning Y to `132` when shield is active.
- **Regression Guard Rule:** Always clear `floating_texts` on state transitions to end screens, and never let battle combat text rise above `y = 145`.

### Run #2 (2026-12-17) — Post-Fix Verification
- **Logic Tests:** 6/6 PASSED
- **Screenshots Re-Inspected:** `04_battle_stage1.png`, `05_battle_laser_charge.png`, `06_battle_stage2.png`, `07_victory.png`
- **Result:** **PASS (0 Critical / 0 Visual Defects)** — All 3 visual bugs from Run #1 verified fixed!

### Run #3 (2026-12-17) — Phase A: Arcade Score, TOP 5 Leaderboard & Calm UX/UI
- **Unit Tests:** 9/9 PASSED (`test_game_logic.py` + `test_leaderboard.py`)
- **Screenshots Inspected:** `01_title.png`, `04_battle_stage1.png`, `07a_victory_name_entry.png`, `07b_victory_submitted.png`
- **Result:** **PASS (0 Visual Defects)** — 2-column Arcade Title & Victory screens, name entry box, live Top 5 highlight, and top-right Score/Time HUD all aligned cleanly with zero overlap.

### Run #4 (2026-12-17) — Pure Python Pygame-CE 60 FPS + Pixel Art Sprites (`manifest.json`)
- **Unit Tests:** 9/9 PASSED (`test_game_logic.py` + `test_leaderboard.py`)
- **Renderer:** `pygame-ce 2.5.8` (Headless `SDL_VIDEODRIVER=dummy`)
- **Screenshots Inspected:** `01_title.png`, `04_battle_stage1.png`, `06_battle_stage2.png`, `07b_victory_submitted.png`
- **Result:** **PASS (0 Visual Defects)** — Zero-hop single-process architecture with native Pygame Thai typography, crisp transparent Pixel Art sprites (`santa_stage1.png`, `santa_stage2.png`, `ornament_bomb.png`, `cursed_orb.png`, `gift_meteor.png`, `bg_winter_night.png`), and clean TOP 5 Leaderboard UI.

### Run #5 (2026-12-18) — Full 8-Bit Retro UI, Bosses, Attack VFX & Victory BGM
- **Unit Tests:** 9/9 PASSED
- **Screenshots Inspected:** `01_title.png`, `04_battle_stage1.png`, `06_battle_stage2.png`, `07b_victory_submitted.png`
- **Result:** **PASS (0 Visual Defects)** — Cohesive 8-bit NES visual language across stepped pixel panels, segmented HP bars, 64x64 quantized Santa bosses, 8-bit pixelated drawn weapon, chunky pixel slash/thunder/laser/octagon-barrier VFX, and 4 full-length 8-bit BGM tracks (`bgm_menu`, `bgm_boss1`, `bgm_boss2`, `bgm_victory`).

### Run #6 (2026-12-18) — Booth Arcade Gameplay & 8-Bit Game Feel Pack
- **Unit Tests:** 10/10 PASSED (`test_game_logic.py` + `test_leaderboard.py` incl. Hardcore x1.5 & Bonus Score)
- **Defect Caught & Fixed During Run:** `UnboundLocalError: FloatingText` in `_update_battle` caused by redundant local imports shadowing the top-level import → removed redundant local imports and re-verified clean.
- **Screenshots Inspected:** `01_title.png`, `02_forge_drawing.png`, `04_battle_stage1.png`
- **Result:** **PASS (0 Visual Defects)** — Verified 8-bit top Christmas string lights, `NORMAL/HARDCORE` toggle, Forge `CLEAR` + `FINISH` touch buttons, floating 8-bit `bonus_gift.png`, and `GRAZE +50` trigger.

### Run #7 (2026-12-18) — Master Volume Slider, Swept Blade Hitbox, 0.8s i-frames & [H] Debug
- **Unit Tests:** 14/14 PASSED (`test_game_logic.py` + `test_leaderboard.py` + `test_physics_and_volume.py`)
- **Screenshots Inspected:** `01_title.png`, `05_hitbox_debug.png`
- **Visual Polish Fixed:** Shortened `[H] HITBOX DEBUG: ON` label at `(22, 62)` so it stays strictly beneath the top-left Volume Slider without touching the Boss HP bar.
- **Result:** **PASS (0 Visual Defects)**

### Run #8 (2026-12-18) — Exact Drawn-Shape Contour Hitbox & -30% Max Size Penalty
- **Unit Tests:** 15/15 PASSED (added `test_drawn_shape_hitbox_and_30pct_size_penalty_cap`)
- **Defect Caught by Unit Test:** `cv2.CHAIN_APPROX_SIMPLE` compressed straight blades to 4 corners only, leaving gaps in the middle of the blade → switched to `cv2.CHAIN_APPROX_NONE` for uniform 28-point perimeter sampling.
- **Screenshots Inspected:** `05_hitbox_debug.png`
- **Result:** **PASS (0 Visual Defects)** — Green contour polygon and sample dots align pixel-for-pixel with the rotated custom-drawn sword!

### Run #9 (2026-12-18) — Custom Grip Point Picker (`STATE_GRIP`) & Exact Pivot Rotation
- **Unit Tests:** 16/16 PASSED (added `test_custom_grip_pivot_alignment` verifying 0px drift across angles)
- **Screenshots Inspected:** `02b_grip_picker.png`, `05_hitbox_debug.png`
- **Result:** **PASS (0 Visual Defects)** — Player can click/pinch anywhere on their drawn weapon to set the exact grip pivot; both rotated sprite and green contour hitbox pivot accurately around the chosen handle!

### Run #10 (2026-12-18) — Forge Palette & Eraser, Victory Photo Booth, Leaderboard Thumbnails, Custom Santa 1 & 2, Zero Hitstop
- **Unit Tests:** 16/16 PASSED
- **Screenshots Inspected:** `02_forge_drawing.png`, `04_battle_stage1.png`, `06_battle_stage2.png`, `06b_victory_photo.png`, `07b_victory_submitted.png`
- **Result:** **PASS (0 Visual Defects)** — All 8 Forge paint colors + Eraser, custom user-drawn Santa 1 & Angry Santa 2, Victory Photo Booth (`STATE_PHOTO`), End Screen weapon+photo showcase, and TOP 5 Leaderboard thumbnails all verified clean with smooth 60 FPS (Hitstop removed).

### Run #11 (2026-12-18) — Zero-Latency `pygame.mixer.Sound` SFX & Universal Photo Booth
- **Root Cause Fixed (Combat Lag):** `sounddevice.play()` was re-opening Windows WASAPI audio streams on the main thread every hit (50–150ms stutter per slash/hurt/graze). Migrated `SoundManager` to native 16-channel `pygame.mixer.Sound` → **0.0ms main-thread blocking!**
- **Root Cause Fixed (Missing Photo):** Photo Booth (`STATE_PHOTO`) previously triggered only on Stage 2 Victory, leaving Game Over runs with empty `photo_img`. Enabled Photo Booth for both Victory & Game Over with 0.5s anti-skip grace period.
- **Unit Tests:** 16/16 PASSED
- **Result:** **PASS (0 Visual Defects, Zero Combat Stutter)**

### Run #12 (2026-12-18) — Hidden `F3` Admin Leaderboard Manager (`STATE_ADMIN_LB`)
- **Features Verified:** Hidden `F3` admin console with scrollable full entry list, live edit form for Name / Score (auto-recalculates Rank + re-sorts) / Time / Element / Stage, independent `hide_photo` & `hide_weapon` moderation toggles with thumbnail preview, and Delete Entry action.
- **Unit Tests:** 17/17 PASSED (`test_admin_update_hide_and_delete` added to `tests/test_leaderboard.py`)
- **Screenshots Inspected:** `09_admin_leaderboard.png`
- **Result:** **PASS (0 Visual Defects)** — Clean 2-column 8-bit layout, zero text overlap, crisp Thai fonts, clear hide/show toggle states and live status feedback.
