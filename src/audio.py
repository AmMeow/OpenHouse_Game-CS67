"""Procedural SFX synthesizer (no external MP3 files required).

Uses numpy + sounddevice when enabled; safely becomes a no-op in headless/QA mode
or on systems without an audio output device.
"""

import numpy as np

try:
    import sounddevice as sd
    _HAS_SD = True
except Exception:
    sd = None
    _HAS_SD = False


class SoundManager:
    def __init__(self, enabled=True, sample_rate=22050):
        self.sample_rate = sample_rate
        self.enabled = bool(enabled and _HAS_SD)
        self._cache = {}
        if self.enabled:
            self._build_sounds()

    def _build_sounds(self):
        sr = self.sample_rate
        # 1. Slash (crisp whoosh)
        t = np.linspace(0, 0.10, int(sr * 0.10), endpoint=False)
        noise = np.random.uniform(-1, 1, t.shape) * np.exp(-t * 28)
        tone = np.sin(2 * np.pi * (520 - 260 * t / 0.10) * t) * np.exp(-t * 20)
        self._cache["slash"] = (0.18 * (0.6 * noise + 0.4 * tone)).astype(np.float32)

        # 2. Critical hit (festive bright chime + punch)
        t = np.linspace(0, 0.18, int(sr * 0.18), endpoint=False)
        s = (np.sin(2 * np.pi * 880 * t) + 0.6 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 14)
        self._cache["crit"] = (0.22 * s).astype(np.float32)

        # 3. Shield hit / block (icy metallic ping)
        t = np.linspace(0, 0.15, int(sr * 0.15), endpoint=False)
        s = (np.sin(2 * np.pi * 1100 * t) + 0.5 * np.sin(2 * np.pi * 1650 * t)) * np.exp(-t * 18)
        self._cache["shield"] = (0.18 * s).astype(np.float32)

        # 4. Player hurt (low impact thud)
        t = np.linspace(0, 0.16, int(sr * 0.16), endpoint=False)
        s = np.sin(2 * np.pi * (160 - 90 * t / 0.16) * t) * np.exp(-t * 15)
        self._cache["hurt"] = (0.28 * s).astype(np.float32)

        # 5. Laser fire (sci-fi holiday beam hum)
        t = np.linspace(0, 0.28, int(sr * 0.28), endpoint=False)
        s = (np.sin(2 * np.pi * 240 * t) + 0.4 * np.sin(2 * np.pi * 485 * t)) * np.exp(-t * 6)
        self._cache["laser"] = (0.20 * s).astype(np.float32)

        # 6. Phase 2 / Awaken fanfare (rising triad)
        t = np.linspace(0, 0.36, int(sr * 0.36), endpoint=False)
        freqs = np.where(t < 0.12, 523.25, np.where(t < 0.24, 659.25, 783.99))
        s = np.sin(2 * np.pi * freqs * t) * np.exp(-np.mod(t, 0.12) * 10)
        self._cache["fanfare"] = (0.20 * s).astype(np.float32)

    def play(self, name: str):
        if not self.enabled:
            return
        wave = self._cache.get(name)
        if wave is None:
            return
        try:
            sd.play(wave, self.sample_rate, blocking=False)
        except Exception:
            # Never crash the game loop on audio errors
            pass
