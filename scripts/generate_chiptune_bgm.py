"""Full multi-section 4-channel NES-style 8-bit Christmas Arcade BGM composer.

Generates 3 rich, ~50-60 second seamlessly looping .wav tracks in assets/audio/:
  1. bgm_menu.wav   - ~58s (32 bars @ 132 BPM) Festive Winter Village Arcade
  2. bgm_boss1.wav  - ~55s (36 bars @ 156 BPM) Dark Santa Boss Battle (8-bit Rock)
  3. bgm_boss2.wav  - ~54s (40 bars @ 178 BPM) Krampus Santa Overlord (8-bit Metal Finale)
"""

import os
import wave
import numpy as np

SR = 22050
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "audio"))
os.makedirs(OUT_DIR, exist_ok=True)

NOTE_MAP = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
    "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}


def note_freq(name: str) -> float:
    if not name or name == "-":
        return 0.0
    if len(name) >= 3 and name[1] in ("#", "b"):
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    midi = (octave + 1) * 12 + NOTE_MAP[pitch]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def shift_octave(seq, delta: int):
    out = []
    for n in seq:
        if not n or n == "-":
            out.append(n)
        elif len(n) >= 3 and n[1] in ("#", "b"):
            out.append(f"{n[:2]}{int(n[2:]) + delta}")
        else:
            out.append(f"{n[0]}{int(n[1:]) + delta}")
    return out


def pulse_wave(freq: float, n_samples: int, duty: float = 0.25, vol: float = 0.20, decay: float = 3.6, vibrato: bool = False) -> np.ndarray:
    if freq <= 0:
        return np.zeros(n_samples, dtype=np.float32)
    t = np.arange(n_samples, dtype=np.float32) / SR
    if vibrato and n_samples > int(SR * 0.18):
        vib = 1.0 + 0.008 * np.sin(2.0 * np.pi * 6.5 * t) * np.clip((t - 0.08) * 8.0, 0.0, 1.0)
        phase = np.cumsum(freq * vib) / SR
    else:
        phase = t * freq
    w = np.where((phase % 1.0) < duty, 1.0, -1.0).astype(np.float32)
    env = np.exp(-t * decay).astype(np.float32)
    fade = min(64, n_samples // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return w * env * vol


def triangle_wave(freq: float, n_samples: int, vol: float = 0.27) -> np.ndarray:
    if freq <= 0:
        return np.zeros(n_samples, dtype=np.float32)
    t = np.arange(n_samples, dtype=np.float32) / SR
    phase = (t * freq) % 1.0
    w = (4.0 * np.abs(phase - 0.5) - 1.0).astype(np.float32)
    fade = min(48, n_samples // 4)
    if fade > 0:
        w[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return w * vol


def drum_hit(kind: str, n_samples: int, vol: float = 0.16) -> np.ndarray:
    t = np.arange(n_samples, dtype=np.float32) / SR
    if kind == "K":
        freq = 150.0 * np.exp(-t * 28.0) + 38.0
        phase = np.cumsum(freq) / SR
        return (np.sin(2.0 * np.pi * phase) * np.exp(-t * 23.0) * vol * 1.55).astype(np.float32)
    if kind == "S":
        noise = np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
        return (noise * np.exp(-t * 26.0) * vol).astype(np.float32)
    if kind == "H":
        noise = np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
        return (noise * np.exp(-t * 60.0) * vol * 0.55).astype(np.float32)
    if kind == "B":  # Sleigh bell
        bell = (
            np.sin(2.0 * np.pi * 3520 * t)
            + 0.7 * np.sin(2.0 * np.pi * 4698 * t)
            + 0.4 * np.random.uniform(-1.0, 1.0, n_samples)
        )
        return (bell * np.exp(-t * 22.0) * vol * 0.45).astype(np.float32)
    if kind == "C":  # Crash cymbal
        noise = np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
        return (noise * np.exp(-t * 9.0) * vol * 0.9).astype(np.float32)
    return np.zeros(n_samples, dtype=np.float32)


def make_arp(chords_per_bar):
    """Expand list of (n1, n2, n3, n4) chords into 16th-note arpeggio steps (1 bar = 16 steps)."""
    out = []
    for chord in chords_per_bar:
        for _ in range(4):
            out.extend(chord)
    return out


def make_bass(roots_per_bar, pattern="bounce"):
    """Generate 16th-note driving bassline per bar."""
    out = []
    for root in roots_per_bar:
        hi = shift_octave([root], 1)[0]
        if pattern == "bounce":
            out.extend([root, "-", hi, "-", root, "-", hi, "-", root, "-", hi, "-", root, "-", hi, "-"])
        elif pattern == "rock":
            out.extend([root, hi, root, hi, root, hi, root, "-", root, hi, root, hi, root, "-", hi, root])
        elif pattern == "metal":
            out.extend([root, root, hi, root, root, root, hi, root, root, root, hi, root, hi, root, hi, root])
        elif pattern == "half":
            out.extend([root, "-", "-", "-", hi, "-", "-", "-", root, "-", "-", "-", hi, "-", "-", "-"])
    return out


def render_song(bpm: float, sections):
    """Render list of sections (each dict has lead, arp, bass, drums, duty, decay)."""
    step_sec = 60.0 / bpm / 4.0
    step_len = int(round(SR * step_sec))
    chunks = []

    for sec in sections:
        lead = sec["lead"]
        arp = sec["arp"]
        bass = sec["bass"]
        drums = sec["drums"]
        duty_lead = sec.get("duty_lead", 0.25)
        duty_arp = sec.get("duty_arp", 0.125)
        lead_decay = sec.get("lead_decay", 3.8)
        lead_vol = sec.get("lead_vol", 0.21)
        arp_vol = sec.get("arp_vol", 0.11)
        bass_vol = sec.get("bass_vol", 0.26)
        vib = sec.get("vibrato", True)

        n_steps = len(lead)
        buf = np.zeros(n_steps * step_len, dtype=np.float32)
        for i in range(n_steps):
            s0 = i * step_len
            s1 = s0 + step_len
            nl = lead[i]
            na = arp[i % len(arp)]
            nb = bass[i % len(bass)]
            nd = drums[i % len(drums)]

            if nl != "-":
                hold = 1
                while i + hold < n_steps and lead[i + hold] == "-" and hold < 4:
                    hold += 1
                dur_n = min(len(buf) - s0, hold * step_len)
                buf[s0:s0 + dur_n] += pulse_wave(note_freq(nl), dur_n, duty=duty_lead, vol=lead_vol, decay=lead_decay, vibrato=vib)
            if na != "-":
                buf[s0:s1] += pulse_wave(note_freq(na), step_len, duty=duty_arp, vol=arp_vol, decay=10.5)
            if nb != "-":
                buf[s0:s1] += triangle_wave(note_freq(nb), step_len, vol=bass_vol)
            if nd != "-":
                buf[s0:s1] += drum_hit(nd, step_len, vol=0.15)
        chunks.append(buf)

    full = np.concatenate(chunks)
    peak = float(np.max(np.abs(full))) + 1e-6
    full = np.tanh(full / peak * 1.18) * 0.74
    return (full * 32767.0).astype(np.int16)


def save_wav(filename: str, pcm: np.ndarray):
    path = os.path.join(OUT_DIR, filename)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Generated {filename}: {len(pcm) / SR:.1f}s")


# =========================================================================
# 1. BGM MENU (~58s, 32 bars @ 132 BPM): Festive Winter Village Arcade
# =========================================================================
def build_menu_bgm():
    d_main = ["K", "-", "B", "-", "S", "-", "B", "-", "K", "-", "B", "B", "S", "-", "B", "-"]
    d_fill = ["K", "-", "B", "-", "S", "-", "B", "-", "K", "S", "K", "S", "S", "S", "C", "-"]
    d_soft = ["K", "-", "B", "-", "H", "-", "B", "-", "K", "-", "B", "-", "S", "-", "B", "-"]

    # Intro (4 bars): Sparkling sleigh bells & festive motif
    intro_lead = [
        "G5", "-", "C6", "-", "B5", "-", "G5", "-", "A5", "-", "F5", "-", "D5", "-", "G5", "-",
        "E5", "-", "G5", "-", "C6", "-", "D6", "-", "E6", "-", "-", "-", "-", "-", "-", "-",
        "F5", "-", "A5", "-", "C6", "-", "A5", "-", "G5", "-", "E5", "-", "C5", "-", "E5", "-",
        "D5", "-", "F5", "-", "G5", "-", "B5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
    ]
    intro = {
        "lead": intro_lead,
        "arp": make_arp([("C4","E4","G4","C5"), ("G3","B3","D4","G4"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4")]),
        "bass": make_bass(["C2", "G2", "F2", "G2"], "half"),
        "drums": d_soft * 3 + d_fill,
        "duty_lead": 0.25, "lead_decay": 3.5,
    }

    # Section A (8 bars): Main joyful Christmas arcade theme
    a_lead = [
        "E5", "-", "E5", "-", "E5", "-", "-", "-", "E5", "-", "E5", "-", "E5", "-", "-", "-",
        "E5", "-", "G5", "-", "C5", "-", "D5", "-", "E5", "-", "-", "-", "G5", "-", "E5", "-",
        "F5", "-", "F5", "-", "F5", "-", "F5", "-", "F5", "-", "E5", "-", "E5", "-", "E5", "-",
        "E5", "-", "D5", "-", "D5", "-", "E5", "-", "D5", "-", "-", "-", "G5", "-", "-", "-",
        "E5", "-", "E5", "-", "E5", "-", "-", "-", "G5", "-", "A5", "-", "G5", "-", "E5", "-",
        "D5", "-", "E5", "-", "F5", "-", "G5", "-", "A5", "-", "-", "-", "G5", "-", "F5", "-",
        "E5", "-", "G5", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-",
        "D5", "-", "G5", "-", "B5", "-", "G5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_a = {
        "lead": a_lead,
        "arp": make_arp([
            ("C4","E4","G4","C5"), ("C4","E4","G4","C5"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4"),
            ("C4","E4","G4","C5"), ("F3","A3","C4","F4"), ("C4","E4","G4","C5"), ("G3","B3","D4","G4"),
        ]),
        "bass": make_bass(["C2", "C2", "F2", "G2", "C2", "F2", "C2", "G2"], "bounce"),
        "drums": d_main * 7 + d_fill,
        "duty_lead": 0.25, "lead_decay": 3.8,
    }

    # Section B (8 bars): Cozy A-minor / F-major winter wonderland bridge
    b_lead = [
        "A5", "-", "-", "-", "G5", "-", "E5", "-", "C5", "-", "D5", "-", "E5", "-", "-", "-",
        "F5", "-", "-", "-", "E5", "-", "D5", "-", "C5", "-", "-", "-", "A4", "-", "-", "-",
        "D5", "-", "F5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-", "C5", "-",
        "B4", "-", "D5", "-", "G5", "-", "A5", "-", "B5", "-", "-", "-", "G5", "-", "-", "-",
        "A5", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "E5", "-", "C5", "-", "E5", "-",
        "F5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "C5", "-", "D5", "-", "E5", "-",
        "F5", "-", "E5", "-", "D5", "-", "C5", "-", "B4", "-", "C5", "-", "D5", "-", "E5", "-",
        "G5", "-", "F5", "-", "E5", "-", "D5", "-", "G5", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_b = {
        "lead": b_lead,
        "arp": make_arp([
            ("A3","C4","E4","A4"), ("F3","A3","C4","F4"), ("D3","F3","A3","D4"), ("G3","B3","D4","G4"),
            ("A3","C4","E4","A4"), ("F3","A3","C4","F4"), ("D3","F3","A3","D4"), ("G3","B3","D4","G4"),
        ]),
        "bass": make_bass(["A1", "F2", "D2", "G2", "A1", "F2", "D2", "G2"], "bounce"),
        "drums": d_soft * 4 + d_main * 3 + d_fill,
        "duty_lead": 0.50, "lead_decay": 3.0,
    }

    # Section C (8 bars): High-energy festive arcade reprise + sparkle
    c_lead = [
        "C6", "-", "G5", "A5", "G5", "-", "E5", "-", "C6", "-", "D6", "-", "E6", "-", "C6", "-",
        "D6", "-", "B5", "-", "G5", "-", "B5", "-", "C6", "-", "-", "-", "G5", "-", "-", "-",
        "A5", "-", "C6", "-", "F6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-",
        "G5", "-", "A5", "-", "B5", "-", "C6", "-", "D6", "-", "-", "-", "G5", "-", "-", "-",
        "E6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-",
        "F5", "-", "G5", "-", "A5", "-", "B5", "-", "C6", "-", "D6", "-", "E6", "-", "-", "-",
        "F6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "B5", "-",
        "C6", "-", "-", "-", "G5", "-", "E5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_c = {
        "lead": c_lead,
        "arp": make_arp([
            ("C4","E4","G4","C5"), ("G3","B3","D4","G4"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4"),
            ("C4","E4","G4","C5"), ("F3","A3","C4","F4"), ("D3","F3","G3","B3"), ("C4","E4","G4","C5"),
        ]),
        "bass": make_bass(["C2", "G2", "F2", "G2", "C2", "F2", "G2", "C2"], "rock"),
        "drums": d_main * 7 + d_fill,
        "duty_lead": 0.25, "lead_decay": 4.2,
    }

    # Outro bridge (4 bars) back into Intro seamlessly
    outro = {
        "lead": [
            "G5", "-", "E5", "-", "C5", "-", "E5", "-", "G5", "-", "A5", "-", "G5", "-", "-", "-",
            "F5", "-", "D5", "-", "B4", "-", "D5", "-", "G5", "-", "-", "-", "-", "-", "-", "-",
            "E5", "-", "G5", "-", "C6", "-", "G5", "-", "A5", "-", "F5", "-", "D5", "-", "F5", "-",
            "G5", "-", "B5", "-", "D6", "-", "B5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([("C4","E4","G4","C5"), ("G3","B3","D4","G4"), ("C4","E4","F4","A4"), ("G3","B3","D4","G4")]),
        "bass": make_bass(["C2", "G2", "F2", "G2"], "bounce"),
        "drums": d_main * 3 + d_fill,
        "duty_lead": 0.25, "lead_decay": 3.8,
    }

    save_wav("bgm_menu.wav", render_song(132, [intro, sec_a, sec_b, sec_c, outro]))


# =========================================================================
# 2. BOSS STAGE 1 (~55s, 36 bars @ 156 BPM): Dark Santa 8-bit Rock
# =========================================================================
def build_boss1_bgm():
    d_rock = ["K", "-", "B", "K", "S", "-", "B", "-", "K", "K", "B", "-", "S", "-", "B", "H"]
    d_fill = ["K", "-", "B", "K", "S", "-", "K", "S", "S", "K", "S", "S", "C", "-", "S", "S"]
    d_brk  = ["K", "-", "-", "-", "B", "-", "-", "-", "K", "-", "K", "-", "S", "-", "B", "-"]

    # Intro (4 bars): Dark Santa arrival fanfare
    intro = {
        "lead": [
            "D5", "-", "-", "-", "A4", "-", "-", "-", "Bb4", "-", "A4", "-", "G4", "-", "F4", "-",
            "E4", "-", "A4", "-", "C#5", "-", "E5", "-", "A5", "-", "-", "-", "-", "-", "-", "-",
            "D5", "-", "F5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-", "C#5", "-",
            "D5", "-", "-", "-", "E5", "-", "F5", "-", "G5", "-", "A5", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([("D4","F4","A4","D5"), ("A3","C#4","E4","A4"), ("Bb3","D4","F4","Bb4"), ("A3","C#4","E4","A4")]),
        "bass": make_bass(["D2", "A1", "Bb1", "A1"], "half"),
        "drums": d_brk * 3 + d_fill,
        "duty_lead": 0.50, "lead_decay": 4.2,
    }

    # Section A (8 bars): Main Dark Santa driving rock theme
    a_lead = [
        "D5", "-", "F5", "A5", "G5", "-", "F5", "-", "E5", "-", "C#5", "-", "A4", "-", "-", "-",
        "D5", "-", "F5", "A5", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "-", "-",
        "Bb5", "-", "A5", "G5", "F5", "-", "D5", "-", "C5", "-", "E5", "G5", "C6", "-", "Bb5", "-",
        "A5", "-", "G5", "F5", "E5", "-", "C#5", "-", "D5", "-", "-", "-", "A5", "-", "-", "-",
        "D5", "-", "F5", "A5", "D6", "-", "C6", "-", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-",
        "E5", "-", "G5", "Bb5", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-", "C#5", "-",
        "Bb4", "-", "D5", "F5", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "G5", "-",
        "A5", "-", "-", "-", "C#6", "-", "-", "-", "D6", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_a = {
        "lead": a_lead,
        "arp": make_arp([
            ("D4","F4","A4","D5"), ("A3","C#4","E4","A4"), ("Bb3","D4","F4","Bb4"), ("C4","E4","G4","C5"),
            ("D4","F4","A4","D5"), ("G3","Bb3","D4","G4"), ("Bb3","D4","F4","Bb4"), ("A3","C#4","E4","A4"),
        ]),
        "bass": make_bass(["D2", "A1", "Bb1", "C2", "D2", "G1", "Bb1", "A1"], "rock"),
        "drums": d_rock * 7 + d_fill,
        "duty_lead": 0.50, "lead_decay": 4.8,
    }

    # Section B (8 bars): Heroic chorus (F Major -> C -> Dm -> A7)
    b_lead = [
        "F5", "-", "A5", "-", "C6", "-", "-", "-", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-",
        "E5", "-", "G5", "-", "C6", "-", "-", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-",
        "D5", "-", "F5", "-", "A5", "-", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-", "D5", "-",
        "E5", "-", "G5", "-", "A5", "-", "C#6", "-", "A5", "-", "-", "-", "-", "-", "-", "-",
        "F5", "-", "A5", "-", "C6", "-", "D6", "-", "C6", "-", "Bb5", "-", "A5", "-", "G5", "-",
        "G5", "-", "A5", "-", "Bb5", "-", "C6", "-", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-",
        "E5", "-", "F5", "-", "G5", "-", "A5", "-", "Bb5", "-", "A5", "-", "G5", "-", "E5", "-",
        "A5", "-", "-", "-", "G5", "-", "E5", "-", "D5", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_b = {
        "lead": b_lead,
        "arp": make_arp([
            ("F3","A3","C4","F4"), ("C4","E4","G4","C5"), ("D4","F4","A4","D5"), ("A3","C#4","E4","A4"),
            ("F3","A3","C4","F4"), ("G3","Bb3","D4","G4"), ("C4","E4","G4","C5"), ("A3","C#4","E4","A4"),
        ]),
        "bass": make_bass(["F2", "C2", "D2", "A1", "F2", "G1", "C2", "A1"], "rock"),
        "drums": d_rock * 7 + d_fill,
        "duty_lead": 0.25, "lead_decay": 3.6,
    }

    # Section C (8 bars): Tense breakdown + rising 16th-note Christmas solo!
    c_lead = [
        "D5", "F5", "A5", "F5", "D5", "F5", "A5", "F5", "C#5", "E5", "A5", "E5", "C#5", "E5", "A5", "E5",
        "D5", "G5", "Bb5", "G5", "D5", "G5", "Bb5", "G5", "C#5", "E5", "G5", "A5", "C#6", "-", "-", "-",
        "D6", "C6", "Bb5", "A5", "G5", "F5", "E5", "D5", "E5", "F5", "G5", "A5", "Bb5", "A5", "G5", "F5",
        "E5", "G5", "Bb5", "C#6", "E6", "-", "C#6", "-", "A5", "-", "-", "-", "-", "-", "-", "-",
        "F5", "A5", "D6", "A5", "F5", "A5", "D6", "A5", "G5", "Bb5", "D6", "Bb5", "G5", "Bb5", "D6", "Bb5",
        "E5", "G5", "C6", "G5", "E5", "G5", "C6", "G5", "F5", "A5", "C6", "A5", "E5", "G5", "A5", "C#6",
        "D6", "-", "A5", "-", "F5", "-", "A5", "-", "Bb5", "-", "G5", "-", "E5", "-", "G5", "-",
        "A5", "Bb5", "C#6", "D6", "E6", "-", "C#6", "-", "D6", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_c = {
        "lead": c_lead,
        "arp": make_arp([
            ("D4","F4","A4","D5"), ("G3","Bb3","D4","G4"), ("Bb3","D4","F4","Bb4"), ("A3","C#4","E4","A4"),
            ("D4","F4","A4","D5"), ("G3","Bb3","D4","G4"), ("C4","E4","G4","C5"), ("A3","C#4","E4","A4"),
        ]),
        "bass": make_bass(["D2", "G1", "Bb1", "A1", "D2", "G1", "C2", "A1"], "metal"),
        "drums": d_brk * 2 + d_rock * 5 + d_fill,
        "duty_lead": 0.125, "lead_decay": 6.0,
    }

    # Section A' Climax (8 bars): Octave-boosted intense finale
    sec_a_climax = dict(sec_a)
    sec_a_climax["lead"] = shift_octave(a_lead[:64], 1) + a_lead[64:]
    sec_a_climax["drums"] = d_rock * 7 + d_fill
    sec_a_climax["duty_lead"] = 0.50

    save_wav("bgm_boss1.wav", render_song(156, [intro, sec_a, sec_b, sec_c, sec_a_climax]))


# =========================================================================
# 3. BOSS STAGE 2 (~54s, 40 bars @ 178 BPM): Krampus Overlord 8-bit Metal
# =========================================================================
def build_boss2_bgm():
    d_metal = ["K", "K", "B", "K", "S", "K", "B", "K", "K", "K", "B", "S", "S", "K", "H", "B"]
    d_fill  = ["K", "K", "S", "K", "S", "S", "K", "S", "S", "S", "K", "S", "C", "-", "S", "S"]
    d_organ = ["K", "-", "-", "-", "C", "-", "B", "-", "K", "-", "K", "-", "S", "-", "B", "-"]

    # Intro (4 bars): Gothic organ storm warning
    intro = {
        "lead": [
            "E5", "-", "-", "-", "B5", "-", "-", "-", "C6", "-", "-", "-", "B5", "-", "A5", "-",
            "G5", "-", "F#5", "-", "E5", "-", "D#5", "-", "B4", "-", "-", "-", "-", "-", "-", "-",
            "E5", "G5", "B5", "E6", "D#6", "-", "B5", "-", "C6", "-", "A5", "-", "F#5", "-", "D#5", "-",
            "E5", "F#5", "G5", "A5", "B5", "C6", "D#6", "F#6", "E6", "-", "-", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([("E4","G4","B4","E5"), ("C4","E4","G4","C5"), ("A3","C4","E4","A4"), ("B3","D#4","F#4","B4")]),
        "bass": make_bass(["E2", "C2", "A1", "B1"], "half"),
        "drums": d_organ * 3 + d_fill,
        "duty_lead": 0.50, "lead_decay": 3.5,
    }

    # Section A (8 bars): Blazing Krampus Metal Riff (E Harmonic Minor)
    a_lead = [
        "E5", "G5", "B5", "E6", "D#6", "-", "B5", "-", "C6", "B5", "A5", "G5", "F#5", "-", "D#5", "-",
        "E5", "F#5", "G5", "A5", "B5", "-", "E6", "-", "F#6", "-", "D#6", "-", "B5", "-", "-", "-",
        "C6", "-", "B5", "A5", "G5", "-", "E5", "-", "A5", "-", "G5", "F#5", "E5", "-", "D#5", "-",
        "B4", "E5", "G5", "B5", "D#6", "-", "B5", "-", "E6", "-", "-", "-", "B5", "-", "-", "-",
        "G6", "-", "F#6", "E6", "D#6", "-", "B5", "-", "E6", "-", "D#6", "C6", "B5", "-", "G5", "-",
        "A5", "-", "C6", "E6", "D#6", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "F#5", "-",
        "E5", "G5", "B5", "E6", "G6", "-", "F#6", "-", "E6", "-", "D#6", "-", "C6", "-", "B5", "-",
        "A5", "-", "F#5", "-", "D#5", "-", "B4", "-", "E5", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_a = {
        "lead": a_lead,
        "arp": make_arp([
            ("E4","G4","B4","E5"), ("E4","G4","B4","E5"), ("C4","E4","G4","C5"), ("B3","D#4","F#4","B4"),
            ("E4","G4","B4","E5"), ("A3","C4","E4","A4"), ("C4","E4","G4","C5"), ("B3","D#4","F#4","B4"),
        ]),
        "bass": make_bass(["E2", "E2", "C2", "B1", "E2", "A1", "C2", "B1"], "metal"),
        "drums": d_metal * 7 + d_fill,
        "duty_lead": 0.50, "duty_arp": 0.25, "lead_decay": 5.5,
    }

    # Section B (8 bars): Tragic-Epic Winter Storm Chorus
    b_lead = [
        "C6", "-", "-", "-", "G5", "-", "C6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-",
        "B5", "-", "-", "-", "G5", "-", "E5", "-", "G5", "-", "A5", "-", "B5", "-", "-", "-",
        "A5", "-", "-", "-", "E5", "-", "A5", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-",
        "F#5", "-", "A5", "-", "B5", "-", "D#6", "-", "B5", "-", "-", "-", "-", "-", "-", "-",
        "C6", "-", "E6", "-", "G6", "-", "F#6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-",
        "B5", "-", "E6", "-", "G6", "-", "F#6", "-", "E6", "-", "B5", "-", "G5", "-", "B5", "-",
        "A5", "-", "C6", "-", "E6", "-", "C6", "-", "B5", "-", "D#6", "-", "F#6", "-", "D#6", "-",
        "E6", "-", "-", "-", "B5", "-", "G5", "-", "E6", "-", "-", "-", "-", "-", "-", "-",
    ]
    sec_b = {
        "lead": b_lead,
        "arp": make_arp([
            ("C4","E4","G4","C5"), ("G3","B3","D4","G4"), ("A3","C4","E4","A4"), ("B3","D#4","F#4","B4"),
            ("C4","E4","G4","C5"), ("E4","G4","B4","E5"), ("A3","C4","E4","A4"), ("B3","D#4","F#4","B4"),
        ]),
        "bass": make_bass(["C2", "G1", "A1", "B1", "C2", "E2", "A1", "B1"], "metal"),
        "drums": d_metal * 7 + d_fill,
        "duty_lead": 0.25, "lead_decay": 3.8,
    }

    # Section C (12 bars): Blistering 16th-note Chiptune Guitar Shred Solo!
    c_lead = [
        "G5","B5","E6","B5","G5","B5","E6","B5","F#5","A5","D6","A5","F#5","A5","D6","A5",
        "E5","G5","C6","G5","D#5","F#5","B5","F#5","E5","G5","B5","E6","G6","-","F#6","-",
        "E6","D#6","C6","B5","A5","G5","F#5","E5","D#5","F#5","A5","B5","D#6","F#6","A6","-",
        "G6","F#6","E6","D#6","E6","B5","G5","E5","B5","-","E6","-","G6","-","-","-",
        "C6","E6","G6","E6","C6","E6","G6","E6","B5","D#6","F#6","D#6","B5","D#6","F#6","D#6",
        "A5","C6","E6","C6","A5","C6","E6","C6","G5","B5","E6","B5","F#5","A5","D#6","A5",
        "E5","G5","B5","E6","F#6","E6","D#6","B5","C6","B5","A5","G5","F#5","G5","A5","B5",
        "C6","D6","E6","F#6","G6","F#6","E6","D#6","E6","-","-","-","B5","-","-","-",
        # Final 4-bar ascending storm build-up
        "E5","-","G5","-","B5","-","E6","-","F#5","-","A5","-","C6","-","F#6","-",
        "G5","-","B5","-","E6","-","G6","-","A5","-","C6","-","F#6","-","A6","-",
        "B5","D#6","F#6","B6","A6","F#6","D#6","B5","B5","D#6","F#6","B6","A6","F#6","D#6","B5",
        "E6","-","D#6","-","E6","-","G6","-","F#6","-","D#6","-","B5","-","-","-",
    ]
    sec_c = {
        "lead": c_lead,
        "arp": make_arp([
            ("E4","G4","B4","E5"), ("C4","E4","G4","C5"), ("B3","D#4","F#4","B4"), ("E4","G4","B4","E5"),
            ("C4","E4","G4","C5"), ("B3","D#4","F#4","B4"), ("A3","C4","E4","A4"), ("B3","D#4","F#4","B4"),
            ("E4","G4","B4","E5"), ("A3","C4","F#4","A4"), ("B3","D#4","F#4","B4"), ("B3","D#4","F#4","B4"),
        ]),
        "bass": make_bass(["E2","C2","B1","E2","C2","B1","A1","B1","E2","A1","B1","B1"], "metal"),
        "drums": d_metal * 11 + d_fill,
        "duty_lead": 0.125, "duty_arp": 0.25, "lead_decay": 6.5,
    }

    # Final A' Reprise (8 bars): Maximum adrenaline finale
    sec_a_fin = dict(sec_a)
    sec_a_fin["drums"] = d_metal * 7 + d_fill

    save_wav("bgm_boss2.wav", render_song(178, [intro, sec_a, sec_b, sec_c, sec_a_fin]))


# =========================================================================
# 4. VICTORY THEME (~32s, 20 bars @ 144 BPM): Triumphant 8-bit Christmas Fanfare
# =========================================================================
def build_victory_bgm():
    d_cel = ["K", "-", "B", "-", "S", "-", "B", "B", "K", "-", "B", "-", "S", "-", "B", "H"]
    d_fan = ["K", "-", "B", "-", "K", "-", "B", "-", "S", "-", "S", "S", "C", "-", "B", "-"]

    # Iconic 4-bar NES Victory Fanfare Intro
    intro = {
        "lead": [
            "C5", "-", "E5", "-", "G5", "-", "C6", "-", "G5", "-", "C6", "-", "-", "-", "-", "-",
            "A5", "-", "C6", "-", "F6", "-", "E6", "-", "D6", "-", "-", "-", "-", "-", "-", "-",
            "B5", "-", "D6", "-", "G6", "-", "F6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-",
            "C6", "-", "-", "-", "G5", "-", "E5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([("C4","E4","G4","C5"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4"), ("C4","E4","G4","C5")]),
        "bass": make_bass(["C2", "F2", "G2", "C2"], "bounce"),
        "drums": d_fan * 4,
        "duty_lead": 0.25, "lead_decay": 3.2,
    }

    # Celebratory 8-bar Christmas Parade Melody (C Major)
    sec_a = {
        "lead": [
            "G5", "-", "C6", "-", "C6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-", "A5", "-",
            "A5", "-", "D6", "-", "D6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-", "G5", "-",
            "G5", "-", "E6", "-", "E6", "-", "F6", "-", "E6", "-", "D6", "-", "C6", "-", "A5", "-",
            "G5", "-", "G5", "-", "A5", "-", "D6", "-", "B5", "-", "C6", "-", "-", "-", "-", "-",
            "E6", "-", "D6", "-", "C6", "-", "G5", "-", "A5", "-", "B5", "-", "C6", "-", "G5", "-",
            "F5", "-", "A5", "-", "C6", "-", "F6", "-", "E6", "-", "D6", "-", "C6", "-", "-", "-",
            "D6", "-", "C6", "-", "B5", "-", "A5", "-", "G5", "-", "A5", "-", "B5", "-", "D6", "-",
            "C6", "-", "-", "-", "E6", "-", "-", "-", "G6", "-", "-", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([
            ("C4","E4","G4","C5"), ("D4","F4","A4","D5"), ("E4","G4","C5","E5"), ("G3","B3","D4","G4"),
            ("C4","E4","G4","C5"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4"), ("C4","E4","G4","C5"),
        ]),
        "bass": make_bass(["C2", "D2", "E2", "G2", "C2", "F2", "G2", "C2"], "bounce"),
        "drums": d_cel * 7 + d_fan,
        "duty_lead": 0.25, "lead_decay": 3.4,
    }

    # Sparkling 8-bar Encore Loop
    sec_b = {
        "lead": [
            "C6", "-", "B5", "-", "A5", "-", "G5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-",
            "D5", "-", "F5", "-", "A5", "-", "C6", "-", "B5", "-", "G5", "-", "D5", "-", "G5", "-",
            "E5", "-", "G5", "-", "C6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-", "A5", "-",
            "G5", "-", "B5", "-", "D6", "-", "G6", "-", "E6", "-", "-", "-", "-", "-", "-", "-",
            "F6", "-", "E6", "-", "D6", "-", "C6", "-", "E6", "-", "D6", "-", "C6", "-", "B5", "-",
            "A5", "-", "C6", "-", "F6", "-", "A6", "-", "G6", "-", "-", "-", "E6", "-", "-", "-",
            "D6", "-", "F6", "-", "B5", "-", "D6", "-", "C6", "-", "E6", "-", "G5", "-", "C6", "-",
            "G5", "-", "B5", "-", "D6", "-", "G6", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
        ],
        "arp": make_arp([
            ("C4","E4","G4","C5"), ("D3","F3","A3","D4"), ("C4","E4","G4","C5"), ("G3","B3","D4","G4"),
            ("F3","A3","C4","F4"), ("F3","A3","C4","F4"), ("G3","B3","D4","G4"), ("C4","E4","G4","C5"),
        ]),
        "bass": make_bass(["C2", "G1", "C2", "G2", "F2", "F2", "G2", "C2"], "rock"),
        "drums": d_cel * 7 + d_fan,
        "duty_lead": 0.50, "lead_decay": 3.2,
    }

    save_wav("bgm_victory.wav", render_song(144, [intro, sec_a, sec_b]))


if __name__ == "__main__":
    build_menu_bgm()
    build_boss1_bgm()
    build_boss2_bgm()
    build_victory_bgm()
