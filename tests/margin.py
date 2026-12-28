"""途中の値が桁あふれしないか、ランダムな文で確かめる

  venv/bin/python tests/margin.py [文の数] [乱数の種]
"""
import random
import sys

import rom                                                          # noqa: F401  (パスの設定と model.init)
from common import dump, random_text
from rom import model

LIMIT = dict(ct8=127, a8=127, r8=127, voice=127, x=32767, ph=32767, hs=32767, hdec=32767, z=32767)
count = int(sys.argv[1]) if len(sys.argv) > 1 else 60
rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
model.PEAK.clear()
for _ in range(count):
    model.run(*model.features(dump(random_text(rng))))
for k, lim in LIMIT.items():
    print(f"{'OK' if model.PEAK[k] <= lim else 'NG'} {k:6s} 最大 {model.PEAK[k]:6d} / {lim}")
sys.exit(any(model.PEAK[k] > lim for k, lim in LIMIT.items()))
