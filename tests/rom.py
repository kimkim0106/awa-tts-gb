"""ROMをSameBoyのコアで動かす"""
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import model                                                        # noqa: E402
from common import MODEL, dump, tokens                              # noqa: E402

ROM = f"{ROOT}/awa-tts-gb-{'wave' if model.WAVE else 'pcm'}{'' if MODEL == '754b' else '-' + MODEL}{'-128k' if model.SMALL else ''}"
BOOT = os.environ.get('SB_BOOT', '/Applications/SameBoy.app/Contents/Resources')
KB = 1024
model.init()
SYM = {n: (int(b, 16), int(a, 16)) for b, a, n in re.findall(r'^(\w+):(\w+) (\S+)$', open(ROM + '.sym').read(), re.M)}


def addr(name):
    return f'{SYM[name][1]:x}'


def memory(gb, cart):
    """使える4KBブロック数から、コマ数の上限と、本体WRAMの使用ブロック数を求める (rom/main.asm の RamSize と同じ)"""
    n = cart // 4096
    wram = 0 if n >= 16 or gb == 'dmg' else 6
    limits = ((16, 940), (14, 812), (8, 428), (6, 300)) if model.WAVE else ((16, 736), (14, 651), (8, 371), (6, 279))
    return next(frames for blocks, frames in limits if n + wram >= blocks), wram


def emulate(commands, gb, cart, env=()):
    r = subprocess.run([ROOT + '/.cache/sbrun', ROM + '.gb', gb, BOOT], input=commands, capture_output=True, text=True,
                       env={**os.environ, 'SB_RAM': str(cart), **dict(env)})
    if 'CRASH' in r.stdout or 'TIMEOUT' in r.stdout or r.returncode:
        raise RuntimeError(r.stdout[-600:] + r.stderr[-300:])
    return r.stdout


def enter(text):
    """文を入力して START を押す操作"""
    tk = tokens(text)
    at = SYM['wText'][1]
    return ''.join(f'poke {at + i:x} {t}\n' for i, t in enumerate(tk)) + \
        f"poke {addr('wTextLen')} {len(tk)}\npoke {addr('wDirty')} 1\nkey 7 1\nms 60\nkey 7 0\n"


def synthesize(text, gb='cgb', cart=128 * KB, play=False, profile=False):
    """戻り値: 合成時間[秒], 音素などのメモリの中身, 録音(48kHz)"""
    with tempfile.TemporaryDirectory() as td:
        c = 'ms 6000\n' + enter(text) + f"until {addr('wState')} 1 5\nuntil {addr('wState')} 2 400\n"
        if play:
            c += f"audio {td}/audio\nuntil {addr('wState')} 0 30\naudio off\n"
        for name, size in (('wIds', 128), ('wPit', 128), ('wFv', 2048), ('wPcmT', 2)):
            c += f'dump 0 {addr(name)} {size} {td}/{name}\n'
        c += f'raw 0 {td}/cart\nraw 1 {td}/wram\n' + ('prof\n' if profile else '')
        log = emulate(c, gb, cart, {'SB_PROF': td + '/prof'}.items())
        read = lambda n, t='u1': np.fromfile(f'{td}/{n}', t)
        m = {n: read(n) for n in ('wIds', 'wPit', 'wFv')}
        m['frames'] = int(read('wPcmT', '<u2')[0])
        m['sound'] = np.concatenate([read('cart')[:cart], read('wram')[8192:8192 + 4096 * memory(gb, cart)[1]]])
        if profile:
            m['prof'] = open(td + '/prof').read()
        audio = read('audio', '<i2').reshape(-1, 2)[:, 0].astype(float) if play else None
    return float(re.findall(r'ok ([\d.]+) s', log)[1]), m, audio


def expected(text, gb='cgb', cart=128 * KB):
    """参照モデルの結果"""
    model.TMAX = memory(gb, cart)[0]
    o, d = dump(text), {}
    d['q5'] = model.run(*model.features(o), d)
    d.update(ids=o['ids'], pit=o['pit'], fv=model.features(o)[1])
    return d


def compare_front(m, d):
    """前処理(かな→音素、韻律特徴)の食い違い"""
    n = len(d['ids'])
    pairs = dict(音素=(m['wIds'][:n], d['ids']), 高さ=(m['wPit'][:n], d['pit']),
                 韻律=(m['wFv'].view('i1').reshape(-1, 16)[:n], d['fv']))
    return [k for k, (a, b) in pairs.items() if not np.array_equal(a.astype(int), b)]
