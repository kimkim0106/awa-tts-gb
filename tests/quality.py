"""整数版(PCM)が元の awa-tts の音声とどれだけ違うか。帯域ごとの音量差[dB]。±0.1dB は測り方の揺れ"""
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

import rom                                                          # noqa: F401
from common import SENTENCES, dump
from rom import model

CENTER = np.array([350, 600, 850, 1150, 1500, 1900, 2300, 2700, 3100, 3500, 3850])
WIDTH = np.array([200, 200, 220, 250, 300, 320, 320, 320, 320, 320, 300])


def envelope(x):
    n, hop = 256, .005 * model.FS
    w = np.hanning(n)
    S = np.abs(np.fft.rfft(np.stack([x[int(i * hop):int(i * hop) + n] * w for i in range(int((len(x) - n) / hop))]), axis=1))**2
    f = np.fft.rfftfreq(n, 1 / model.FS)
    return 10 * np.log10(np.stack([S[:, abs(f - a) < b].mean(1) for a, b in zip(CENTER, WIDTH)], 1) + 1e-9)


def distance(a, b):
    A, B = envelope(a), envelope(b)
    n = min(len(A), len(B))
    A, B = (X[np.linspace(0, len(X) - 1, n).round().astype(int)] for X in (A, B))
    on = A.max(1) > A.max() - 35
    gain, floor = np.median((A - B)[on]), A.max() - 45
    d = np.maximum(A, floor) - np.maximum(B + gain, floor)
    return np.sqrt((d[on]**2).mean())


total = []
for s in SENTENCES:
    with tempfile.NamedTemporaryFile(suffix='.wav') as f:
        o = dump(s, f.name)
        ref = resample_poly(wavfile.read(f.name)[1] / 32768., model.FS, 24000)
    total.append(distance(ref, model.run(*model.features(o), fdur=o['dur']).astype(float)))
    print(f'{total[-1]:.2f}dB  {s}')
print(f'平均 {np.mean(total):.2f}dB')
