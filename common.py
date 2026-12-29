"""元の awa-tts から重みと途中の値を取り出す処理と、文の扱い"""
import os
import random
import struct
import subprocess
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get('MODEL') or '2kb'                # 2kb / 754b / 252b
MODEL_FILE = {'2kb': 'awa-voice-2kb.k2fn', '754b': 'awa-voice-754b.a5v2', '252b': 'awa-voice-252b.a26'}[MODEL]

SENTENCES = [
    'はじめまして。きょうはいいてんきですね。',
    "あさのえきわ/ひとがおおくて、かいさつを/でるまでに/ごふんも/かかった。",
    'すもももももももものうち。',
    'げーむぼーいで/しゃべっています!',
    'とうきょうとっきょ/きょかきょく?',
    'ぴかちゅう、きみにきめた!',
]


# 抑揚の下地 (252バイトモデル)。韻律特徴16 → 始点・中間・終点。元の synthesize_pcm の decl などと同じ値
PITCH_PRIOR = np.zeros((16, 3), 'f4')
PITCH_PRIOR[[1, 2, 3, 4, 8, 9, 10]] = [[-.08, -.08, -.09], [.10, .12, .10], [.16, .14, -.04], [-.14] * 3, [-.12] * 3, [-.08] * 3,
                                       [0, .28 * .4, .28]]


def dump(text, wav=None):
    """元のエンジンで text を合成し、重みと途中の値を返す。wav を渡すと音声も保存する"""
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([f'{ROOT}/ref/dump', f'{ROOT}/ref/{MODEL_FILE}', text, os.path.abspath(wav) if wav else 'x.wav'], check=True, cwd=td)
        b = open(td + '/dump.bin', 'rb').read()
    at, o = 0, {}
    while at < len(b):
        n, = struct.unpack_from('<i', b, at)
        name = b[at + 4:at + 4 + n].decode()
        at += 4 + n
        count, = struct.unpack_from('<i', b, at)
        at += 4
        o[name] = np.frombuffer(b, '<i4' if name in ('ids', 'pit', 'dur', 'cfg') else '<f4', count, at).copy()
        at += 4 * count
    D, eh, dh, ek, dk, ch, cn, n_phase, separate, prior = (int(x) for x in o['cfg'])
    if not separate:                                    # エンコーダとデコーダで重みを共有するモデル
        for side in 'ed':
            for w in ('dw', 'w1', 'w2'):
                o[side + w] = o[w]
        eh, ek = dh, dk
    shapes = dict(
        pros=(-1, 16), h=(-1, D), hd=(-1, D), gb=(24, D), art=(56, 24), in_proj=(40, D), pos=(4, D),
        edw=(D, ek), ew1=(D, eh), ew2=(eh, D), ddw=(D, dk), dw1=(D, dh), dw2=(dh, D),
        out_v=(D, ch), out_n=(D, cn), dur_w=(D, 2), f0_h=(D, 3), f0_lin=(16, 3), dur_lin=(16, 2))
    for k, s in shapes.items():
        o[k] = o[k].reshape(s)
    o['coart'] = prior == 2                             # 下地を前後のコマと混ぜるモデル
    if o['coart']:
        o['prior_sh64'] = o['alpha_prior'][0] * o['prior_sh64'].reshape(56, 64)
        o['prior_sn32'] = o['alpha_prior'][1] * o['prior_sn32'].reshape(56, 32)
        o['f0_lin'] = o['f0_lin'] + o['alpha_pros'][0] * PITCH_PRIOR
    o['prior'] = np.zeros((56, ch + cn), 'f4') if prior != 1 else np.concatenate(
        [o['alpha_prior'][0] * o['prior_h'].reshape(56, ch), o['alpha_prior'][1] * o['prior_n'].reshape(56, cn)], 1)
    o['glottal_phase'] = np.where(np.arange(16) < n_phase, o['glottal_phase'], 0)
    return o


# 文字コード: ァ(U+30A1)から順に 0〜89、そのあと記号
SYMBOLS = {'ー': 90, "'": 91, '/': 92, '、': 93, '。': 94, '?': 95, '!': 96}


def tokens(text):
    """文 → ROMの文字コード"""
    out = []
    for c in text:
        if 0x3041 <= ord(c) <= 0x3096:
            c = chr(ord(c) + 0x60)                      # ひらがな → カタカナ
        out.append(SYMBOLS[c] if c in SYMBOLS else ord(c) - 0x30A1)
    return out


KANA = 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん' \
       'がぎぐげござじずぜぞだでどばびぶべぼぱぴぷぺぽ'
COMBO = ['きゃ', 'しゅ', 'ちょ', 'にゃ', 'ひょ', 'りゅ', 'ぎょ', 'じゃ', 'ぴゃ', 'ふぁ', 'てぃ', 'っか', 'っち', 'っぱ', 'ー', 'ん']


def random_text(rng: random.Random):
    s = ''
    for _ in range(rng.randint(1, 30)):
        s += rng.choice(KANA) if rng.random() < .75 else rng.choice(COMBO)
        q = rng.random()
        s += "'" if q < .06 else '/' if q < .12 else '、' if q < .17 else ''
    return s + rng.choice(['', '。', '?', '!', '、'])
