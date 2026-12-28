"""かな→音素、無声化、韻律特徴を、ランダムな40文で元のエンジンと比べる。合成の中断も40回試すことになる

  venv/bin/python tests/front.py [乱数の種]
"""
import random
import sys
import tempfile

import numpy as np

import rom
from common import dump
from rom import SYM, addr, model

WORDS = ['きょう', 'わ', 'いい', 'てんき', 'です', 'がっこう', 'しゃしん', 'ふぁいる', 'くすり', 'すし', 'ひと', 'つき', 'ちかてつ',
         'らーめん', 'こーひー', 'ぴかちゅう', 'うぃんどう', 'ゔぁいおりん', 'ぱーてぃー', 'じゅぎょう', 'ました', 'きって', 'ほん',
         'んー', 'でゅえっと', 'あした', 'ふくしき', 'すすきの', 'しつもん', 'くゎ', 'とぅ', 'きき', 'ひゃく']


def sentence(rng):
    s = ''
    while len(s) < rng.randint(3, 24):
        w = rng.choice(WORDS)
        if rng.random() < .4:                                       # アクセント記号。小さい字の前には置かない
            k = rng.randint(1, len(w))
            if k == len(w) or w[k] not in 'ゃゅょぁぃぅぇぉゎ':
                w = w[:k] + "'" + w[k:]
        s += w + rng.choice(['', '', '', '/', '、', '。', '?', '!'])
    return s[:30]


rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
texts = [sentence(rng) for _ in range(40)]
bad = 0
with tempfile.TemporaryDirectory() as td:
    c = 'ms 6000\n'
    for i, t in enumerate(texts):
        c += rom.enter(t) + 'ms 300\n'
        for n, size in (('wIds', 128), ('wPit', 128), ('wFv', 2048)):
            c += f'dump 0 {addr(n)} {size} {td}/{i}{n}\n'
        c += f"key 5 1\nuntil {addr('wState')} 0 30\nkey 5 0\nms 100\n"
    rom.emulate(c, 'cgb', 0)
    for i, t in enumerate(texts):
        o = dump(t)
        ng = rom.compare_front({n: np.fromfile(f'{td}/{i}{n}', 'u1') for n in ('wIds', 'wPit', 'wFv')},
                               dict(ids=o['ids'], pit=o['pit'], fv=model.features(o)[1]))
        if ng:
            bad += 1
            print('NG', t, ng)
print(f'前処理 {len(texts) - bad}/{len(texts)} 一致')
sys.exit(bad > 0)
