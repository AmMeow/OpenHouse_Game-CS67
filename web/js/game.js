/**
 * Doodle Blade: Christmas Boss Battle (60 FPS Pixel-Art Web Engine)
 * - Loads sprites from assets/manifest.json (Art-Team ready!)
 * - Connects to Python MediaPipe WebSocket (ws://127.0.0.1:8765) with seamless Mouse fallback
 * - Persists TOP 5 Leaderboard via /api/leaderboard (with localStorage fallback)
 */

const CANVAS_W = 1280;
const CANVAS_H = 720;

const ELEMENTS = {
  FIRE: {
    tag: "FIRE",
    name: "เพลิงเตาผิง",
    color: "#ff5f23",
    maxHp: 100,
    atkBonus: 14,
    critBonus: 0.07,
    gimmick: "เผาผลาญ 25/0.5s + ติดคริระเบิดล้างกระสุน",
    desc: "HP 100 | เผาผลาญ 25 ดาเมจ/0.5s + คลื่นเพลิงล้างกระสุนเมื่อติดคริ",
    prefixes: ["ดาบเพลิงเตาผิง", "หอกดาวเหนือ", "เคียวอัคคีคริสต์มาส"],
  },
  ICE: {
    tag: "ICE",
    name: "เหมันต์คริสต์มาส",
    color: "#32d7ff",
    maxHp: 130,
    atkBonus: 8,
    critBonus: 0.10,
    gimmick: "สโลว์บอส+กระสุน 50% + เกราะหิมะบล็อกฟรี 1 ฮิต",
    desc: "HP 130 (สายแทงค์) | เกราะหิมะบล็อกฟรี 1 ฮิต + สโลว์บอสและกระสุน 50%",
    prefixes: ["ดาบหิมะเหมันต์", "หอกน้ำแข็งขั้วโลก", "เคียวเกล็ดหิมะ"],
  },
  THUNDER: {
    tag: "THUNDER",
    name: "สายฟ้าแสงเหนือ",
    color: "#ffeb00",
    maxHp: 85,
    atkBonus: 10,
    critBonus: 0.37, // 0.18 + 0.37 = 55%
    gimmick: "คริ 55% + ทะลวงบาเรีย 70% + สายฟ้าฟาด Combo x3+",
    desc: "HP 85 (ว่องไว) | คริติคอล 55% ทะลุบาเรีย 70% + สายฟ้าฟาด Combo x3+",
    prefixes: ["หอกแสงเหนือ", "ดาบอัสนีคริสต์มาส", "ศาสตราออโรร่า"],
  },
  TOXIC: {
    tag: "TOXIC",
    name: "พิษมิสเซิลโท",
    color: "#5feb46",
    maxHp: 110,
    atkBonus: 5,
    critBonus: 0.15,
    gimmick: "สะสมพิษ 5 ชั้น (15/0.5s) + ดูดเลือด 1 HP/ครั้ง",
    desc: "HP 110 | พิษกัดกร่อนสูงสุด 5 ชั้น (15 ดาเมจ/0.5s) + ดูดเลือด 1 HP",
    prefixes: ["เคียวมิสเซิลโท", "มีดใบฮอลลี่", "ดาบสนมรกต"],
  },
};

const SUFFIXES = ["พิฆาตซานต้า", "แห่งคืนศักดิ์สิทธิ์", "ผู้พิทักษ์ของขวัญ", "ราชันย์เหมันต์"];
const RANK_COLORS = { "S+": "#ffd166", S: "#ffeb3b", A: "#5ce1e6", B: "#4ade80", C: "#fb923c" };

// ==================== WEB AUDIO CHIPTUNE SFX ====================
class RetroAudio {
  constructor() {
    this.ctx = null;
  }
  _ensure() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) this.ctx = new AC();
    }
    if (this.ctx && this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
    return this.ctx;
  }
  beep(freq, dur, type = "square", gainVal = 0.08, slideTo = null) {
    const ctx = this._ensure();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, now + dur);
    g.gain.setValueAtTime(gainVal, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + dur);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + dur);
  }
  slash(combo = 1) {
    const pitch = Math.min(920, 380 + combo * 35);
    this.beep(pitch, 0.08, "triangle", 0.09, pitch * 0.55);
  }
  crit() {
    this.beep(880, 0.11, "square", 0.08, 1320);
  }
  hurt() {
    this.beep(150, 0.16, "sawtooth", 0.11, 65);
  }
  shield() {
    this.beep(1120, 0.12, "sine", 0.09, 1560);
  }
  laser() {
    this.beep(260, 0.24, "sawtooth", 0.08, 180);
  }
  fanfare() {
    [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
      setTimeout(() => this.beep(f, 0.12, "square", 0.07), i * 85);
    });
  }
}

// ==================== ASSET LOADER (MANIFEST DRIVEN) ====================
class AssetManager {
  constructor() {
    this.manifest = null;
    this.images = {};
    this.pixelArtMode = true;
  }
  async load() {
    try {
      const res = await fetch("assets/manifest.json", { cache: "no-store" });
      this.manifest = await res.json();
      this.pixelArtMode = this.manifest.pixel_art_mode !== false;
      const tasks = [];
      const queue = (key, src) => {
        tasks.push(
          new Promise((resolve) => {
            const img = new Image();
            img.onload = () => {
              this.images[key] = img;
              resolve();
            };
            img.onerror = () => resolve();
            img.src = src;
          })
        );
      };
      if (this.manifest.background?.winter_night) queue("bg", this.manifest.background.winter_night.src);
      if (this.manifest.bosses?.stage1) queue("santa1", this.manifest.bosses.stage1.src);
      if (this.manifest.bosses?.stage2) queue("santa2", this.manifest.bosses.stage2.src);
      if (this.manifest.projectiles?.ornament) queue("ornament", this.manifest.projectiles.ornament.src);
      if (this.manifest.projectiles?.homing) queue("homing", this.manifest.projectiles.homing.src);
      if (this.manifest.projectiles?.gift) queue("gift", this.manifest.projectiles.gift.src);
      await Promise.all(tasks);
    } catch (err) {
      console.warn("Manifest load fallback:", err);
    }
  }
}

// ==================== HELPER FUNCTIONS ====================
function formatMMSS(sec) {
  const s = Math.max(0, Math.floor(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function calcArcadeScore(totalDamage, maxCombo, clearTime, hp, maxHp, victory, stage) {
  const dmgPts = Math.max(0, Math.floor(totalDamage));
  const comboPts = Math.max(0, Math.floor(maxCombo)) * 120;
  const stagePts = victory ? 2000 : stage >= 2 ? 500 : 0;
  const speedPts = victory ? Math.max(0, Math.floor((180 - Math.max(0, clearTime)) * 25)) : 0;
  const hpPts = victory ? Math.floor(Math.max(0, Math.min(1, hp / Math.max(1, maxHp))) * 1500) : 0;
  const total = dmgPts + comboPts + stagePts + speedPts + hpPts;
  let rank = "C";
  if (victory && total >= 11000) rank = "S+";
  else if (victory && total >= 8500) rank = "S";
  else if (total >= 6500) rank = "A";
  else if (total >= 3500) rank = "B";
  return { total, rank, dmgPts, comboPts, stagePts, speedPts, hpPts };
}

// ==================== MAIN GAME CLASS ====================
class PixelArcadeGame {
  constructor() {
    this.canvas = document.getElementById("game-canvas");
    this.ctx = this.canvas.getContext("2d");
    this.audio = new RetroAudio();
    this.assets = new AssetManager();

    // Offscreen forge drawing canvas
    this.forgeCanvas = document.createElement("canvas");
    this.forgeCanvas.width = CANVAS_W;
    this.forgeCanvas.height = CANVAS_H;
    this.forgeCtx = this.forgeCanvas.getContext("2d");

    this.state = "TITLE";
    this.stateTime = 0;
    this.elapsed = 0;

    this.currentElement = "FIRE";
    this.weapon = null;
    this.prevDrawPos = null;

    this.playerMaxHp = 100;
    this.playerHp = 100;
    this.combo = 0;
    this.maxCombo = 0;
    this.totalDamage = 0;
    this.battleTime = 0;

    // Elemental timers
    this.lastHitTime = -10;
    this.lastBossAtkTime = 0;
    this.lastLaserTick = -10;
    this.lastHurtTime = -10;
    this.burnTimer = 0;
    this.lastBurnTick = -10;
    this.poisonStacks = 0;
    this.lastPoisonTick = -10;
    this.iceShieldReady = false;

    // Entities
    this.boss = this._createBoss();
    this.particles = [];
    this.floatTexts = [];
    this.slashTrail = [];
    this.thunderBolts = [];
    this.snowflakes = Array.from({ length: 44 }, () => ({
      x: Math.random() * CANVAS_W,
      y: Math.random() * CANVAS_H,
      vy: 30 + Math.random() * 65,
      size: Math.random() < 0.65 ? 3 : 5,
      phase: Math.random() * Math.PI * 2,
    }));

    // Gentle screen shake
    this.shakeTimer = 0;
    this.shakeAmp = 0;

    // Tracking input (WebSocket + Mouse fallback)
    this.wsConnected = false;
    this.wsInput = { hand_detected: false, x: 0.5, y: 0.7, is_pinching: false, hand_angle: 0 };
    this.mousePos = { x: 640, y: 500 };
    this.mouseDown = false;
    this.lastValidHand = { x: 640, y: 520 };
    this.handDetected = false;

    // Leaderboard
    this.topScores = [];
    this.finalScoreInfo = null;
    this.scoreSubmitted = false;
    this.submittedEntry = null;

    this._bindUI();
    this._connectWS();
  }

  _createBoss() {
    return {
      form: 1,
      maxHp: 2500,
      hp: 2500,
      cx: CANVAS_W / 2,
      cy: 255,
      radius: 110,
      t: 0,
      hurtTimer: 0,
      shieldMax: 400,
      shieldHp: 0,
      shieldActive: false,
      laserState: "IDLE",
      laserTimer: 0,
      laserTargets: [640],
      laserW: 126,
      hitCombo: 0,
      dashCd: 0,
      projectiles: [],
    };
  }

  async init() {
    await this.assets.load();
    await this.fetchLeaderboard();
    this.setState("TITLE");
    let last = performance.now();
    const loop = (now) => {
      const dt = Math.min(0.08, Math.max(0.001, (now - last) / 1000));
      last = now;
      this.update(dt);
      this.render();
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  _connectWS() {
    try {
      const ws = new WebSocket("ws://127.0.0.1:8765");
      ws.onopen = () => {
        this.wsConnected = true;
        const pill = document.getElementById("tracker-pill");
        pill.textContent = "INPUT: WEBCAM READY";
        pill.classList.add("pill-cam");
      };
      ws.onmessage = (ev) => {
        try {
          this.wsInput = JSON.parse(ev.data);
        } catch {}
      };
      ws.onclose = () => {
        this.wsConnected = false;
        const pill = document.getElementById("tracker-pill");
        pill.textContent = "INPUT: MOUSE MODE";
        pill.classList.remove("pill-cam");
        setTimeout(() => this._connectWS(), 3000);
      };
      ws.onerror = () => ws.close();
    } catch {}
  }

  async fetchLeaderboard() {
    try {
      const res = await fetch("/api/leaderboard");
      if (res.ok) {
        const data = await res.json();
        this.topScores = data.top || [];
        this._renderLeaderboards();
        return;
      }
    } catch {}
    const local = localStorage.getItem("doodle_blade_scores");
    this.topScores = local ? JSON.parse(local) : [];
    this._renderLeaderboards();
  }

  async submitLeaderboardScore() {
    if (this.scoreSubmitted || !this.finalScoreInfo) return;
    const inputEl = document.getElementById("player-name-input");
    const rawName = (inputEl.value || "PLAYER").trim().toUpperCase().replace(/[^A-Z0-9 _-]/g, "").slice(0, 10) || "PLAYER";
    const payload = {
      name: rawName,
      score: this.finalScoreInfo.total,
      rank: this.finalScoreInfo.rank,
      element: this.weapon ? this.weapon.element : this.currentElement,
      stage: this.boss.form,
      time_sec: Number(this.battleTime.toFixed(1)),
    };

    let pos = 1;
    try {
      const res = await fetch("/api/leaderboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const data = await res.json();
        pos = data.position;
        this.topScores = data.top || [];
        this.submittedEntry = data.entry;
      }
    } catch {
      this.topScores.push(payload);
      this.topScores.sort((a, b) => b.score - a.score);
      this.topScores = this.topScores.slice(0, 5);
      localStorage.setItem("doodle_blade_scores", JSON.stringify(this.topScores));
      pos = this.topScores.indexOf(payload) + 1;
      this.submittedEntry = payload;
    }

    this.scoreSubmitted = true;
    this.audio.crit();
    document.getElementById("name-entry-box").classList.add("hidden");
    document.getElementById("post-submit-box").classList.remove("hidden");
    document.getElementById("submit-msg").textContent = `บันทึกสถิติแล้ว! อันดับที่ #${pos}`;
    this._renderLeaderboards();
  }

  _renderLeaderboards() {
    const renderInto = (elId) => {
      const box = document.getElementById(elId);
      if (!box) return;
      if (!this.topScores.length) {
        box.innerHTML = `<div class="lb-empty">ยังไม่มีสถิติผู้เล่น<br/>มาทำลายสถิติคนแรกกันเลย!</div>`;
        return;
      }
      box.innerHTML = this.topScores
        .slice(0, 5)
        .map((e, i) => {
          const isMe =
            this.submittedEntry &&
            e.name === this.submittedEntry.name &&
            e.score === this.submittedEntry.score &&
            e.time_sec === this.submittedEntry.time_sec;
          const cls = isMe ? "lb-row lb-me" : i === 0 ? "lb-row lb-top1" : "lb-row";
          const col = RANK_COLORS[e.rank] || "#fff";
          return `
            <div class="${cls}">
              <div class="lb-pos">#${i + 1}</div>
              <div class="lb-rank" style="color:${col}">${e.rank}</div>
              <div>
                <div class="lb-name">${e.name}</div>
                <div class="lb-meta">${e.element} • ${formatMMSS(e.time_sec)}</div>
              </div>
              <div class="lb-score">${Number(e.score).toLocaleString()}</div>
            </div>
          `;
        })
        .join("");
    };
    renderInto("title-leaderboard");
    renderInto("end-leaderboard");
  }

  _bindUI() {
    const toCanvasPos = (ev) => {
      const rect = this.canvas.getBoundingClientRect();
      return {
        x: ((ev.clientX - rect.left) / rect.width) * CANVAS_W,
        y: ((ev.clientY - rect.top) / rect.height) * CANVAS_H,
      };
    };

    this.canvas.addEventListener("pointermove", (ev) => {
      this.mousePos = toCanvasPos(ev);
    });
    this.canvas.addEventListener("pointerdown", (ev) => {
      this.mousePos = toCanvasPos(ev);
      this.mouseDown = true;
    });
    window.addEventListener("pointerup", () => {
      this.mouseDown = false;
      this.prevDrawPos = null;
    });

    document.getElementById("btn-start").addEventListener("click", () => this.resetRun());
    document.getElementById("btn-clear").addEventListener("click", () => this.clearForge());
    document.getElementById("btn-finish").addEventListener("click", () => this.finishForge());
    document.getElementById("btn-submit-score").addEventListener("click", () => this.submitLeaderboardScore());
    document.getElementById("btn-restart").addEventListener("click", () => this.resetRun());

    document.querySelectorAll(".elem-tab").forEach((btn) => {
      btn.addEventListener("click", () => this.selectElement(btn.dataset.elem));
    });

    document.getElementById("player-name-input").addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        this.submitLeaderboardScore();
      }
      ev.stopPropagation();
    });

    window.addEventListener("keydown", (ev) => {
      if (this.state === "TITLE" && ev.code === "Space") {
        ev.preventDefault();
        this.resetRun();
      } else if (this.state === "FORGE") {
        if (ev.code === "Space") {
          ev.preventDefault();
          this.finishForge();
        } else if (ev.key === "c" || ev.key === "C") {
          this.clearForge();
        } else if (["1", "2", "3", "4"].includes(ev.key)) {
          this.selectElement(["FIRE", "ICE", "THUNDER", "TOXIC"][Number(ev.key) - 1]);
        }
      } else if ((this.state === "VICTORY" || this.state === "GAMEOVER") && this.scoreSubmitted && ev.code === "Space") {
        ev.preventDefault();
        this.resetRun();
      }
    });
  }

  selectElement(key) {
    if (!ELEMENTS[key]) return;
    this.currentElement = key;
    document.querySelectorAll(".elem-tab").forEach((b) => b.classList.toggle("active", b.dataset.elem === key));
    const el = ELEMENTS[key];
    const desc = document.getElementById("forge-elem-desc");
    desc.style.color = el.color;
    desc.textContent = `[${el.tag}] ${el.name} — ${el.desc}`;
  }

  clearForge() {
    this.forgeCtx.clearRect(0, 0, CANVAS_W, CANVAS_H);
    this.prevDrawPos = null;
  }

  resetRun() {
    this.clearForge();
    this.boss = this._createBoss();
    this.combo = 0;
    this.maxCombo = 0;
    this.totalDamage = 0;
    this.battleTime = 0;
    this.particles = [];
    this.floatTexts = [];
    this.slashTrail = [];
    this.thunderBolts = [];
    this.burnTimer = 0;
    this.poisonStacks = 0;
    this.lastHitTime = -10;
    this.lastLaserTick = -10;
    this.lastHurtTime = -10;
    this.finalScoreInfo = null;
    this.scoreSubmitted = false;
    this.submittedEntry = null;
    this.selectElement(this.currentElement);
    this.setState("FORGE");
  }

  finishForge() {
    const el = ELEMENTS[this.currentElement];
    // Extract bounding box from forgeCanvas
    const imgData = this.forgeCtx.getImageData(0, 0, CANVAS_W, CANVAS_H).data;
    let minX = CANVAS_W, minY = CANVAS_H, maxX = 0, maxY = 0, count = 0;
    for (let y = 0; y < CANVAS_H; y += 2) {
      for (let x = 0; x < CANVAS_W; x += 2) {
        if (imgData[(y * CANVAS_W + x) * 4 + 3] > 20) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
          count++;
        }
      }
    }

    const sprite = document.createElement("canvas");
    let diag = 220;
    if (count < 25) {
      // Crisp default Pixel Holiday Blade
      sprite.width = 140;
      sprite.height = 280;
      const sctx = sprite.getContext("2d");
      sctx.fillStyle = el.color;
      sctx.fillRect(62, 24, 16, 196);
      sctx.fillStyle = "#ffffff";
      sctx.fillRect(66, 28, 8, 186);
      sctx.fillStyle = "#ffd166";
      sctx.fillRect(34, 212, 72, 14);
      sctx.fillStyle = "#dc2626";
      sctx.fillRect(62, 226, 16, 42);
      count = 160;
    } else {
      const pad = 16;
      const x1 = Math.max(0, minX - pad);
      const y1 = Math.max(0, minY - pad);
      const w = Math.min(CANVAS_W - x1, maxX - minX + pad * 2);
      const h = Math.min(CANVAS_H - y1, maxY - minY + pad * 2);
      sprite.width = Math.max(20, w);
      sprite.height = Math.max(20, h);
      const sctx = sprite.getContext("2d");
      sctx.shadowColor = el.color;
      sctx.shadowBlur = 14;
      sctx.drawImage(this.forgeCanvas, x1, y1, w, h, 0, 0, w, h);
      diag = Math.hypot(w, h);
    }

    const baseAtk = 24 + Math.floor(Math.min(count * 4, 1500) / 45) + el.atkBonus;
    const calcAtk = (this.currentElement === "TOXIC" ? baseAtk * 0.8 : baseAtk) * 0.85;
    const atk = Math.max(this.currentElement === "TOXIC" ? 14 : 18, Math.min(Math.floor(calcAtk), 55));
    const crit = Number((0.18 + el.critBonus).toFixed(2));
    const reach = Math.max(90, Math.min(Math.floor(diag * 0.75), 185));
    const name =
      el.prefixes[Math.floor(Math.random() * el.prefixes.length)] +
      SUFFIXES[Math.floor(Math.random() * SUFFIXES.length)];

    this.weapon = { sprite, element: this.currentElement, el, atk, crit, reach, maxHp: el.maxHp, name };
    this.playerMaxHp = el.maxHp;
    this.playerHp = el.maxHp;
    this.iceShieldReady = this.currentElement === "ICE";

    document.getElementById("awaken-name").textContent = name;
    document.getElementById("awaken-name").style.color = el.color;
    document.getElementById("awaken-gimmick").textContent = el.gimmick;
    document.getElementById("awaken-stats").textContent = `HP ${el.maxHp}  |  ATK ${atk}  |  CRIT ${Math.round(crit * 100)}%`;

    this.audio.fanfare();
    this.setState("AWAKEN");
  }

  setState(next) {
    this.state = next;
    this.stateTime = 0;
    const map = {
      TITLE: "screen-title",
      FORGE: "screen-forge",
      AWAKEN: "screen-awaken",
      BATTLE: "screen-battle",
      VICTORY: "screen-end",
      GAMEOVER: "screen-end",
    };
    document.querySelectorAll(".overlay-screen").forEach((s) => s.classList.remove("active"));
    const activeEl = document.getElementById(map[next]);
    if (activeEl) activeEl.classList.add("active");
    if (next === "TITLE") this._renderLeaderboards();
  }

  _enterEndScreen(victory) {
    this.floatTexts = [];
    this.particles = [];
    this.finalScoreInfo = calcArcadeScore(
      this.totalDamage,
      this.maxCombo,
      this.battleTime,
      this.playerHp,
      this.playerMaxHp,
      victory,
      this.boss.form
    );
    this.scoreSubmitted = false;
    this.submittedEntry = null;

    const titleEl = document.getElementById("end-title");
    titleEl.textContent = victory ? "MERRY VICTORY!" : "GAME OVER";
    titleEl.style.color = victory ? "#ffd166" : "#ef4444";

    const rankEl = document.getElementById("end-rank");
    rankEl.textContent = `RANK ${this.finalScoreInfo.rank}`;
    rankEl.style.color = RANK_COLORS[this.finalScoreInfo.rank] || "#fff";

    document.getElementById("end-score").textContent = `SCORE ${this.finalScoreInfo.total.toLocaleString()}`;
    document.getElementById("end-stats").textContent = `เวลา ${formatMMSS(this.battleTime)}  •  Max Combo x${this.maxCombo}  •  ดาเมจ ${this.totalDamage.toLocaleString()}`;
    document.getElementById("end-bonus").textContent = victory
      ? `โบนัสเคลียร์ +${this.finalScoreInfo.stagePts.toLocaleString()}  •  ความเร็ว +${this.finalScoreInfo.speedPts.toLocaleString()}  •  HP +${this.finalScoreInfo.hpPts.toLocaleString()}`
      : `ไปถึง STAGE ${this.boss.form}/2 — ลองใหม่อีกรอบ!`;

    document.getElementById("name-entry-box").classList.remove("hidden");
    document.getElementById("post-submit-box").classList.add("hidden");
    const inp = document.getElementById("player-name-input");
    inp.value = "";

    this.setState(victory ? "VICTORY" : "GAMEOVER");
    this._renderLeaderboards();
    if (victory) this.audio.fanfare();
    setTimeout(() => inp.focus(), 60);
  }

  _getPointer() {
    if (this.wsConnected && this.wsInput.hand_detected && this.wsInput.x != null) {
      const pt = { x: this.wsInput.x * CANVAS_W, y: this.wsInput.y * CANVAS_H };
      this.handDetected = true;
      this.lastValidHand = pt;
      return { pos: pt, pinching: !!this.wsInput.is_pinching, angle: this.wsInput.hand_angle || 0 };
    }
    this.handDetected = true;
    this.lastValidHand = this.mousePos;
    return { pos: this.mousePos, pinching: this.mouseDown, angle: 0 };
  }

  triggerShake(dur = 0.08, amp = 3) {
    this.shakeTimer = Math.max(this.shakeTimer, Math.min(dur, 0.18));
    this.shakeAmp = Math.max(this.shakeAmp, Math.min(amp, 5));
  }

  update(dt) {
    this.elapsed += dt;
    this.stateTime += dt;

    for (const s of this.snowflakes) {
      s.phase += dt * 1.6;
      s.y += s.vy * dt;
      s.x += Math.sin(s.phase) * 18 * dt;
      if (s.y > CANVAS_H + 6) {
        s.y = -6;
        s.x = Math.random() * CANVAS_W;
      }
    }

    const input = this._getPointer();

    if (this.state === "FORGE") {
      if (input.pinching && input.pos.y > 105 && input.pos.y < 605 && input.pos.x > 45 && input.pos.x < CANVAS_W - 45) {
        const col = ELEMENTS[this.currentElement].color;
        if (this.prevDrawPos) {
          this.forgeCtx.strokeStyle = col;
          this.forgeCtx.lineWidth = 14;
          this.forgeCtx.lineCap = "round";
          this.forgeCtx.beginPath();
          this.forgeCtx.moveTo(this.prevDrawPos.x, this.prevDrawPos.y);
          this.forgeCtx.lineTo(input.pos.x, input.pos.y);
          this.forgeCtx.stroke();
        }
        this.prevDrawPos = { ...input.pos };
      } else {
        this.prevDrawPos = null;
      }
    } else if (this.state === "AWAKEN") {
      const rem = Math.max(1, 3 - Math.floor(this.stateTime));
      document.getElementById("awaken-countdown").textContent = `GET READY... ${rem}`;
      if (this.stateTime >= 2.4) {
        this.lastBossAtkTime = this.elapsed;
        this.setState("BATTLE");
      }
    } else if (this.state === "BATTLE") {
      this.battleTime += dt;
      this._updateBattle(dt, input);
    }

    // Update particles & floatTexts
    this.particles = this.particles.filter((p) => {
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vy += 200 * dt;
      p.life -= dt;
      return p.life > 0;
    });
    this.floatTexts = this.floatTexts.filter((ft) => {
      ft.y -= 75 * dt;
      if (ft.y < 145) ft.y = 145;
      ft.elapsed += dt;
      return ft.elapsed < ft.dur;
    });
    this.thunderBolts = this.thunderBolts.filter((b) => this.elapsed < b.exp);
    if (this.shakeTimer > 0) this.shakeTimer = Math.max(0, this.shakeTimer - dt);
  }

  _updateBattle(dt, input) {
    const b = this.boss;
    const now = this.elapsed;
    const slowMod = this.weapon.element === "ICE" && now - this.lastHitTime < 2.0 ? 0.5 : 1.0;

    // Boss movement
    const spd = b.form === 2 ? 1.25 : 1.12;
    b.t += 1.35 * dt * slowMod * spd;
    if (b.form === 1) {
      b.cx = CANVAS_W / 2 + Math.sin(b.t * 1.5) * 180;
      b.cy = 255 + Math.cos(b.t * 2.3) * 28;
    } else {
      b.cx = CANVAS_W / 2 + Math.sin(b.t * 1.8) * 220;
      b.cy = 260 + Math.sin(b.t * 3.2) * 36;
    }
    if (b.hurtTimer > 0) b.hurtTimer = Math.max(0, b.hurtTimer - dt);
    if (b.dashCd > 0) b.dashCd = Math.max(0, b.dashCd - dt);

    // Boss projectiles
    for (const p of b.projectiles) {
      p.age += dt;
      if (p.kind === "homing") {
        if (p.age >= 3.2) p.alive = false;
        const dx = this.lastValidHand.x - p.x;
        const dy = this.lastValidHand.y - p.y;
        const d = Math.hypot(dx, dy) + 1e-5;
        const steer = Math.min(1, 1.8 * dt);
        p.vx += ((dx / d) * p.speed - p.vx) * steer;
        p.vy += ((dy / d) * p.speed - p.vy) * steer;
      }
      p.x += p.vx * dt * slowMod;
      p.y += p.vy * dt * slowMod;
      if (p.x < -60 || p.x > CANVAS_W + 60 || p.y < -60 || p.y > CANVAS_H + 60) p.alive = false;
    }
    b.projectiles = b.projectiles.filter((p) => p.alive);

    // Laser state machine
    if (b.laserState === "CHARGING") {
      b.laserTimer -= dt;
      if (b.laserTimer <= 0) {
        b.laserState = "FIRING";
        b.laserTimer = 0.95;
        this.audio.laser();
        this.triggerShake(0.12, 3);
      }
    } else if (b.laserState === "FIRING") {
      b.laserTimer -= dt;
      if (b.laserTimer <= 0) b.laserState = "IDLE";
    }

    // Boss attack cadence
    const interval = b.form === 2 ? 1.35 : 1.7;
    if (now - this.lastBossAtkTime >= interval) {
      this._triggerBossAttack();
      this.lastBossAtkTime = now;
    }

    // DoTs & Ice shield regen
    if (this.weapon.element === "FIRE" && this.burnTimer > 0) {
      this.burnTimer = Math.max(0, this.burnTimer - dt);
      if (now - this.lastBurnTick >= 0.5) {
        this.lastBurnTick = now;
        this._damageBoss(25, false);
        this.floatTexts.push({ text: "BURN -25", x: b.cx + (Math.random() - 0.5) * 90, y: b.cy, color: "#fb923c", size: 20, elapsed: 0, dur: 0.7 });
      }
    }
    if (this.weapon.element === "TOXIC" && this.poisonStacks > 0 && now - this.lastPoisonTick >= 0.5) {
      this.lastPoisonTick = now;
      const pd = this.poisonStacks * 3;
      this._damageBoss(pd, false);
      this.floatTexts.push({ text: `POISON -${pd}`, x: b.cx + (Math.random() - 0.5) * 80, y: b.cy + 25, color: "#4ade80", size: 20, elapsed: 0, dur: 0.7 });
    }
    if (this.weapon.element === "ICE" && !this.iceShieldReady && now - this.lastHurtTime >= 3.8) {
      this.iceShieldReady = true;
      this.audio.shield();
    }

    // Player slash & collision
    const hp = input.pos;
    let speed = 0;
    if (this.slashTrail.length) {
      const prev = this.slashTrail[this.slashTrail.length - 1];
      speed = Math.hypot(hp.x - prev.x, hp.y - prev.y) / dt;
    }
    this.slashTrail.push({ x: hp.x, y: hp.y });
    if (this.slashTrail.length > 9) this.slashTrail.shift();

    const bossDist = Math.hypot(hp.x - b.cx, hp.y - b.cy);
    if (bossDist < b.radius + this.weapon.reach * 0.8 && speed > 420 && now - this.lastHitTime >= 0.16) {
      this._playerSlash(hp, now);
    }

    for (const p of b.projectiles) {
      if (p.alive && Math.hypot(hp.x - p.x, hp.y - p.y) < p.r + 8) {
        p.alive = false;
        const dmg = p.kind === "gift" ? 16 : p.kind === "homing" ? 14 : 10;
        this._damagePlayer(dmg, hp, now, `-${dmg} HP`);
      }
    }

    if (b.laserState === "FIRING") {
      for (const lx of b.laserTargets) {
        if (Math.abs(hp.x - lx) < b.laserW / 2 && now - this.lastLaserTick >= 0.35) {
          this.lastLaserTick = now;
          this._damagePlayer(16, hp, now, "LASER -16");
        }
      }
    }

    // Stage transitions
    if (b.hp <= 0) {
      if (b.form === 1) {
        b.form = 2;
        b.maxHp = 3100;
        b.hp = 3100;
        b.shieldMax = 450;
        b.shieldHp = 450;
        b.shieldActive = true;
        b.projectiles = [];
        b.laserState = "IDLE";
        const heal = Math.floor(this.playerMaxHp * 0.45);
        this.playerHp = Math.min(this.playerMaxHp, this.playerHp + heal);
        this.audio.fanfare();
        this.triggerShake(0.18, 5);
        this.floatTexts.push({ text: "STAGE 2! KRAMPUS SANTA", x: CANVAS_W / 2, y: 290, color: "#ffd166", size: 28, elapsed: 0, dur: 1.8 });
      } else {
        this._enterEndScreen(true);
        return;
      }
    } else if (this.playerHp <= 0) {
      this._enterEndScreen(false);
      return;
    }

    this._syncBattleHUD();
  }

  _triggerBossAttack() {
    const b = this.boss;
    const tx = this.lastValidHand.x;
    const ty = this.lastValidHand.y;
    const r = Math.random();
    if (b.form === 1) {
      if (r < 0.35) {
        if (b.laserState === "IDLE") {
          b.laserState = "CHARGING";
          b.laserTimer = 1.15;
          b.laserTargets = [Math.max(130, Math.min(tx, CANVAS_W - 130))];
        }
      } else if (r < 0.72) {
        this._spawnSpread(tx, ty);
      } else {
        this._spawnHoming(tx, ty);
      }
    } else {
      if (r < 0.25) {
        for (let i = 0; i < 4; i++) {
          b.projectiles.push({
            kind: "gift", x: 120 + Math.random() * (CANVAS_W - 240), y: -25,
            vx: (Math.random() - 0.5) * 80, vy: 310 + Math.random() * 90,
            speed: 350, r: 20, age: 0, alive: true,
          });
        }
      } else if (r < 0.45 && b.laserState === "IDLE") {
        b.laserState = "CHARGING";
        b.laserTimer = 1.05;
        b.laserTargets = [Math.max(130, Math.min(tx - 145, CANVAS_W - 130)), Math.max(130, Math.min(tx + 145, CANVAS_W - 130))];
      } else if (r < 0.65) {
        for (let i = 0; i < 12; i++) {
          const ang = (i * Math.PI * 2) / 12;
          b.projectiles.push({ kind: "ornament", x: b.cx, y: b.cy, vx: Math.cos(ang) * 310, vy: Math.sin(ang) * 310, speed: 310, r: 17, age: 0, alive: true });
        }
      } else if (r < 0.85) {
        this._spawnSpread(tx, ty);
      } else {
        this._spawnHoming(tx, ty);
      }
    }
  }

  _spawnSpread(tx, ty) {
    const b = this.boss;
    const angles = b.form === 2 ? [-42, -28, -14, 0, 14, 28, 42] : [-30, -10, 10, 30];
    const base = Math.atan2(ty - b.cy, tx - b.cx);
    const spd = b.form === 2 ? 390 : 350;
    for (const deg of angles) {
      const rad = base + (deg * Math.PI) / 180;
      b.projectiles.push({ kind: "ornament", x: b.cx, y: b.cy + 30, vx: Math.cos(rad) * spd, vy: Math.sin(rad) * spd, speed: spd, r: 18, age: 0, alive: true });
    }
  }

  _spawnHoming(tx, ty) {
    const b = this.boss;
    const offs = b.form === 2 ? [-90, 0, 90] : [-85, 85];
    const spd = b.form === 2 ? 275 : 245;
    for (const off of offs) {
      const dx = tx - (b.cx + off), dy = ty - (b.cy + 25), d = Math.hypot(dx, dy) + 1e-5;
      b.projectiles.push({ kind: "homing", x: b.cx + off, y: b.cy + 25, vx: (dx / d) * spd, vy: (dy / d) * spd, speed: spd, r: 19, age: 0, alive: true });
    }
  }

  _damageBoss(dmg, pierce) {
    const b = this.boss;
    this.totalDamage += dmg;
    if (b.shieldActive) {
      if (pierce) {
        const pDmg = Math.floor(dmg * 0.7);
        b.hp = Math.max(0, b.hp - pDmg);
        b.shieldHp -= Math.max(1, dmg - pDmg);
        b.hurtTimer = 0.16;
        if (b.shieldHp <= 0) {
          b.shieldActive = false;
          b.shieldHp = 0;
          return "SHIELD_BROKEN";
        }
        return "PIERCE_HIT";
      }
      b.shieldHp -= dmg;
      if (b.shieldHp <= 0) {
        b.shieldActive = false;
        b.shieldHp = 0;
        return "SHIELD_BROKEN";
      }
      return "SHIELD_HIT";
    }
    b.hp = Math.max(0, b.hp - dmg);
    b.hurtTimer = 0.16;
    b.hitCombo++;
    if (b.hitCombo >= 4 && b.dashCd <= 0) {
      b.cx = Math.random() < 0.5 ? CANVAS_W / 2 - 260 : CANVAS_W / 2 + 260;
      b.dashCd = 1.8;
      b.hitCombo = 0;
    }
    return "NORMAL";
  }

  _playerSlash(hp, now) {
    const w = this.weapon;
    const b = this.boss;
    const isCrit = Math.random() < w.crit;
    const mult = Math.min(2.0, 1.0 + this.combo * 0.1);
    let dmg = Math.floor((isCrit ? w.atk * 1.5 : w.atk) * mult);
    if (w.element === "TOXIC") dmg = Math.floor(dmg * 0.8) + this.poisonStacks * 2;
    dmg = Math.max(8, dmg + Math.floor(Math.random() * 6 - 2));

    const res = this._damageBoss(dmg, w.element === "THUNDER");
    this.combo++;
    this.maxCombo = Math.max(this.maxCombo, this.combo);
    this.lastHitTime = now;

    if (isCrit) {
      this.audio.crit();
      this.triggerShake(0.08, 3);
    } else {
      this.audio.slash(this.combo);
    }

    for (let i = 0; i < 12; i++) {
      this.particles.push({
        x: hp.x, y: hp.y,
        vx: (Math.random() - 0.5) * 440, vy: (Math.random() - 0.5) * 440,
        color: w.el.color, size: 6, life: 0.42, maxLife: 0.42,
      });
    }

    if (w.element === "FIRE") {
      this.burnTimer = 3.2;
      if (isCrit) {
        let cleared = 0;
        for (const p of b.projectiles) {
          if (Math.hypot(p.x - b.cx, p.y - b.cy) < 230) {
            p.alive = false;
            cleared++;
          }
        }
        if (cleared > 0) this.floatTexts.push({ text: `FLAME NOVA x${cleared}`, x: b.cx, y: b.cy - 40, color: "#fb923c", size: 22, elapsed: 0, dur: 0.8 });
      }
    }
    if (w.element === "THUNDER" && this.combo >= 3) {
      const sd = 32 + Math.floor(Math.random() * 16);
      this._damageBoss(sd, false);
      this.floatTexts.push({ text: `SMITE +${sd}`, x: b.cx + 95, y: b.cy - 30, color: "#ffeb00", size: 22, elapsed: 0, dur: 0.75 });
      const pts = [{ x: b.cx + (Math.random() - 0.5) * 50, y: 0 }];
      for (let sy = 50; sy < b.cy; sy += 45) pts.push({ x: b.cx + (Math.random() - 0.5) * 60, y: sy });
      pts.push({ x: b.cx, y: b.cy });
      this.thunderBolts.push({ pts, exp: now + 0.16 });
    }
    if (w.element === "TOXIC") {
      this.poisonStacks = Math.min(5, this.poisonStacks + 1);
      if (this.playerHp < this.playerMaxHp) {
        this.playerHp = Math.min(this.playerMaxHp, this.playerHp + 1);
        this.floatTexts.push({ text: "+1 HP", x: hp.x, y: hp.y - 36, color: "#4ade80", size: 18, elapsed: 0, dur: 0.65 });
      }
    }

    const sideX = b.cx + (Math.random() < 0.5 ? -105 : 105);
    const label = res === "SHIELD_BROKEN" ? "BARRIER BROKEN!" : res === "PIERCE_HIT" ? `PIERCE -${dmg}` : `${isCrit ? "CRIT " : ""}-${dmg}`;
    this.floatTexts.push({
      text: label,
      x: Math.max(130, Math.min(CANVAS_W - 130, sideX)),
      y: Math.max(170, b.cy + (Math.random() - 0.5) * 40),
      color: isCrit ? "#ffd166" : "#f87171",
      size: isCrit ? 26 : 21,
      elapsed: 0,
      dur: 0.8,
    });
  }

  _damagePlayer(dmg, hp, now, label) {
    if (this.weapon.element === "ICE" && this.iceShieldReady) {
      this.iceShieldReady = false;
      this.lastHurtTime = now;
      this.audio.shield();
      this.floatTexts.push({ text: "BLOCKED!", x: hp.x, y: hp.y - 40, color: "#5ce1e6", size: 22, elapsed: 0, dur: 0.75 });
      return;
    }
    this.playerHp = Math.max(0, this.playerHp - dmg);
    this.combo = 0;
    this.lastHurtTime = now;
    this.audio.hurt();
    this.triggerShake(0.1, 4);
    this.floatTexts.push({ text: label, x: hp.x, y: hp.y - 32, color: "#ef4444", size: 22, elapsed: 0, dur: 0.75 });
  }

  _syncBattleHUD() {
    const b = this.boss;
    document.getElementById("boss-title").textContent = b.form === 1 ? "STAGE 1/2 • DARK SANTA" : "STAGE 2/2 • KRAMPUS SANTA";
    const hpFill = document.getElementById("boss-hp-fill");
    hpFill.style.width = `${Math.max(0, (b.hp / b.maxHp) * 100)}%`;
    hpFill.className = `bar-fill ${b.form === 1 ? "hp-stage1" : "hp-stage2"}`;
    document.getElementById("boss-hp-text").textContent = `${b.hp} / ${b.maxHp}`;

    const sw = document.getElementById("boss-shield-wrap");
    if (b.shieldActive) {
      sw.classList.remove("hidden");
      document.getElementById("boss-shield-fill").style.width = `${(b.shieldHp / b.shieldMax) * 100}%`;
      document.getElementById("boss-shield-text").textContent = `FROST BARRIER  ${b.shieldHp} / ${b.shieldMax}`;
    } else {
      sw.classList.add("hidden");
    }

    const lw = document.getElementById("laser-warning");
    if (b.laserState === "CHARGING") {
      lw.classList.remove("hidden");
      lw.textContent = b.form === 2 ? "WARNING! ลำแสงดาวเหนือคู่ — หลบด่วน!" : "WARNING! ลำแสงดาวเหนือ — หลบด่วน!";
    } else {
      lw.classList.add("hidden");
    }

    const liveScore = this.totalDamage + this.maxCombo * 120 + (b.form >= 2 ? 500 : 0);
    document.getElementById("hud-score").textContent = liveScore.toLocaleString();
    document.getElementById("hud-time").textContent = formatMMSS(this.battleTime);

    document.getElementById("player-hp-text").textContent = `${this.playerHp} / ${this.playerMaxHp}`;
    document.getElementById("player-hp-fill").style.width = `${(this.playerHp / Math.max(1, this.playerMaxHp)) * 100}%`;
    document.getElementById("hud-combo").textContent = `x${this.combo} COMBO`;

    const w = this.weapon;
    const g = document.getElementById("hud-gimmick");
    if (w.element === "ICE") g.textContent = this.iceShieldReady ? "FROST SHIELD READY" : "SHIELD RECHARGING...";
    else if (w.element === "FIRE") g.textContent = this.burnTimer > 0 ? `BURN ${this.burnTimer.toFixed(1)}s` : "CRIT = FLAME NOVA";
    else if (w.element === "THUNDER") g.textContent = `PIERCE 70% • SMITE ${Math.min(3, this.combo)}/3`;
    else g.textContent = `POISON ${this.poisonStacks}/5 • LEECH +1`;

    const wp = document.getElementById("hud-weapon-name");
    wp.textContent = w.name;
    wp.style.color = w.el.color;
  }

  render() {
    const ctx = this.ctx;
    ctx.save();
    ctx.imageSmoothingEnabled = !this.assets.pixelArtMode;

    if (this.shakeTimer > 0 && this.state === "BATTLE") {
      ctx.translate((Math.random() - 0.5) * this.shakeAmp * 2, (Math.random() - 0.5) * this.shakeAmp * 2);
    }

    // 1. Background
    if (this.assets.images.bg) {
      ctx.drawImage(this.assets.images.bg, 0, 0, CANVAS_W, CANVAS_H);
      ctx.fillStyle = "rgba(10, 14, 28, 0.38)";
      ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);
    } else {
      ctx.fillStyle = "#101322";
      ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);
    }

    // 2. Pixel Snowflakes
    ctx.fillStyle = "rgba(255, 250, 240, 0.85)";
    for (const s of this.snowflakes) {
      ctx.fillRect(Math.floor(s.x), Math.floor(s.y), s.size, s.size);
    }

    // 3. State-specific Canvas visuals
    const input = this._getPointer();
    if (this.state === "FORGE") {
      ctx.drawImage(this.forgeCanvas, 0, 0);
      // Draw pixel cursor
      ctx.strokeStyle = ELEMENTS[this.currentElement].color;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(input.pos.x, input.pos.y, 13, 0, Math.PI * 2);
      ctx.stroke();
    } else if (this.state === "AWAKEN" && this.weapon) {
      ctx.save();
      ctx.translate(CANVAS_W / 2, 355);
      ctx.strokeStyle = this.weapon.el.color;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, 0, 155, 0, Math.PI * 2);
      ctx.stroke();
      ctx.rotate(this.stateTime * 2.2);
      const sw = this.weapon.sprite.width;
      const sh = this.weapon.sprite.height;
      const sc = Math.min(220 / sw, 220 / sh, 1.1);
      ctx.drawImage(this.weapon.sprite, (-sw * sc) / 2, (-sh * sc) / 2, sw * sc, sh * sc);
      ctx.restore();
    } else if (this.state === "BATTLE") {
      this._renderBattleCanvas(ctx, input);
    }

    // 4. Pixel Particles
    for (const p of this.particles) {
      ctx.globalAlpha = Math.max(0, p.life / p.maxLife);
      ctx.fillStyle = p.color;
      ctx.fillRect(Math.floor(p.x - p.size / 2), Math.floor(p.y - p.size / 2), p.size, p.size);
    }
    ctx.globalAlpha = 1;

    // 5. Floating Damage Texts
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (const ft of this.floatTexts) {
      ctx.globalAlpha = Math.max(0, 1 - ft.elapsed / ft.dur);
      ctx.font = `700 ${ft.size}px "Press Start 2P", "Kanit", sans-serif`;
      ctx.lineWidth = 5;
      ctx.strokeStyle = "#000";
      ctx.strokeText(ft.text, ft.x, ft.y);
      ctx.fillStyle = ft.color;
      ctx.fillText(ft.text, ft.x, ft.y);
    }
    ctx.globalAlpha = 1;
    ctx.restore();
  }

  _renderBattleCanvas(ctx, input) {
    const b = this.boss;

    // Lasers
    for (const lx of b.laserTargets) {
      if (b.laserState === "CHARGING") {
        ctx.strokeStyle = Math.sin(this.elapsed * 26) > 0 ? "#ef4444" : "#fb923c";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(b.cx, b.cy);
        ctx.lineTo(lx, CANVAS_H);
        ctx.stroke();
        ctx.strokeRect(lx - b.laserW / 2, CANVAS_H - 110, b.laserW, 110);
      } else if (b.laserState === "FIRING") {
        ctx.fillStyle = "rgba(56, 189, 248, 0.75)";
        ctx.fillRect(lx - b.laserW / 2, 0, b.laserW, CANVAS_H);
        ctx.fillStyle = "rgba(255, 255, 255, 0.9)";
        ctx.fillRect(lx - 18, 0, 36, CANVAS_H);
      }
    }

    // Boss Sprite (Pixel Art from manifest!)
    const bossImg = b.form === 1 ? this.assets.images.santa1 : this.assets.images.santa2;
    const size = b.form === 1 ? (this.assets.manifest?.bosses?.stage1?.display_size || 240) : (this.assets.manifest?.bosses?.stage2?.display_size || 270);
    ctx.save();
    if (b.hurtTimer > 0) ctx.filter = "brightness(1.85)";
    if (bossImg) {
      ctx.drawImage(bossImg, Math.floor(b.cx - size / 2), Math.floor(b.cy - size / 2), size, size);
    } else {
      ctx.fillStyle = b.form === 1 ? "#dc2626" : "#9333ea";
      ctx.beginPath();
      ctx.arc(b.cx, b.cy, 85, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    // Boss Frost Barrier
    if (b.shieldActive) {
      ctx.strokeStyle = "#5ce1e6";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(b.cx, b.cy, b.radius + 34 + Math.sin(this.elapsed * 6) * 5, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Projectiles (Pixel Art Sprites!)
    for (const p of b.projectiles) {
      if (p.kind === "homing" && p.age > 2.35 && Math.floor(p.age * 20) % 2 === 0) continue;
      const spr = this.assets.images[p.kind];
      if (spr) {
        const ps = p.r * 2.4;
        ctx.drawImage(spr, Math.floor(p.x - ps / 2), Math.floor(p.y - ps / 2), ps, ps);
      } else {
        ctx.fillStyle = p.kind === "gift" ? "#ef4444" : p.kind === "homing" ? "#d946ef" : "#f59e0b";
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#ffd166";
        ctx.lineWidth = 3;
        ctx.stroke();
      }
    }

    // Thunder bolts
    for (const bolt of this.thunderBolts) {
      ctx.strokeStyle = "#ffeb00";
      ctx.lineWidth = 5;
      ctx.beginPath();
      bolt.pts.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
      ctx.stroke();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // Slash Trail + Drawn Weapon on Hand
    if (this.slashTrail.length > 1) {
      ctx.strokeStyle = this.weapon.el.color;
      ctx.lineCap = "round";
      for (let i = 1; i < this.slashTrail.length; i++) {
        ctx.lineWidth = i * 2;
        ctx.beginPath();
        ctx.moveTo(this.slashTrail[i - 1].x, this.slashTrail[i - 1].y);
        ctx.lineTo(this.slashTrail[i].x, this.slashTrail[i].y);
        ctx.stroke();
      }
    }

    if (this.weapon) {
      ctx.save();
      ctx.translate(input.pos.x, input.pos.y);
      ctx.rotate((-input.angle * Math.PI) / 180);
      const sw = this.weapon.sprite.width * 0.72;
      const sh = this.weapon.sprite.height * 0.72;
      ctx.drawImage(this.weapon.sprite, -sw / 2, -sh + 12, sw, sh);
      ctx.restore();
    }

    // Player Dodge Core Dot
    ctx.strokeStyle = this.weapon.el.color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(input.pos.x, input.pos.y, 13, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.arc(input.pos.x, input.pos.y, 5, 0, Math.PI * 2);
    ctx.fill();

    if (this.weapon.element === "ICE" && this.iceShieldReady) {
      ctx.fillStyle = "#5ce1e6";
      for (let i = 0; i < 4; i++) {
        const ang = this.elapsed * 4.2 + (i * Math.PI) / 2;
        ctx.fillRect(input.pos.x + Math.cos(ang) * 26 - 4, input.pos.y + Math.sin(ang) * 26 - 4, 8, 8);
      }
    }
  }
}

window.addEventListener("DOMContentLoaded", () => {
  window.__GAME__ = new PixelArcadeGame();
  window.__GAME__.init();
});
