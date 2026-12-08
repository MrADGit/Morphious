"""The "computer" touch on Morphious's voice: crisper edges, a light moving double and a very small room.

Plain numpy on one spoken sentence at a time. Turn it off with "voice_effect": "none" in workspace/settings.json.
"""
import numpy as np

SPEED = 0.97          # a touch calmer while the effect is on
TAIL_S = 0.12         # room for the echo to die away after the last word
_ECHOES = ((17, 0.6), (29, 0.5), (41, 0.4), (59, 0.32), (83, 0.22), (113, 0.14))   # (ms, level)


def shimmer(audio, sr):
    """-> float32 audio, a little longer than the input, about as loud at its peak."""
    if not len(audio):
        return audio
    a = np.concatenate([audio, np.zeros(int(sr * TAIL_S), np.float32)]).astype(np.float32)
    crisp = a.copy()
    crisp[1:] += 0.7 * (a[1:] - a[:-1])
    i = np.arange(len(a))
    delay = (7 + 2.5 * np.sin(2 * np.pi * 0.6 * i / sr)) * sr / 1000
    double = (crisp + 0.55 * np.interp(i - delay, i, crisp, left=0)).astype(np.float32)
    out = double.copy()
    for ms, level in _ECHOES:
        d = int(sr * ms / 1000)
        if d < len(double):
            out[d:] += 0.10 * level * double[:-d]
    peak = float(np.abs(out).max())
    if peak > 0:
        out *= min(0.95, float(np.abs(audio).max()) * 1.15) / peak
    return out
