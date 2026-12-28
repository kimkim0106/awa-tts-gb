"""デコーダの8bit積和の倍率を測り、calib_<MODEL>.json に書く。新しいモデルでは --init を付ける"""
import json
import random
import sys

import numpy as np

import model
from common import MODEL, ROOT, dump, random_text
from model import D, PEAK

path = f'{ROOT}/calib_{MODEL}.json'
if '--init' in sys.argv:
    json.dump(dict(CS=1.65, AS=19., amax=[9000] * D), open(path, 'w'))
rng = random.Random(77)
inputs = [model.features(dump(random_text(rng))) for _ in range(60)]
original = model.mac8
for step in range(3):
    cal = json.load(open(path))
    model.init()
    PEAK.clear()
    peak = np.zeros(D)

    def record(x, c, K, name=None):
        if name == 'r8':
            W = np.where(K == 0, 0, np.sign(K) * c[np.abs(K) - 1])
            np.maximum(peak, np.abs(x @ W).max(0), out=peak)
        return original(x, c, K, name)

    model.mac8 = record
    for x in inputs:
        model.run(*x)
    model.mac8 = original
    print(step, PEAK)
    cal['CS'] *= PEAK['ct8'] / 100
    cal['AS'] *= PEAK['a8'] / 100
    cal['amax'] = (np.array(cal['amax']) * np.maximum(peak, 1) / 97).round(1).tolist()
    json.dump(cal, open(path, 'w'))
