"""ROMの出力が参照モデルと1バイトも違わないか、機種とメモリ量を変えて確かめる

  venv/bin/python tests/check.py            決まった文で一通り
  venv/bin/python tests/check.py 'ぶんしょう'  好きな文で
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import rom
from common import SENTENCES as S
from rom import KB, model

LONG = 'らーめん、かれーらいす、おむらいす。みそしる、たまごやき、やきざかな。おちゃ、おかし。'
CASES = [(S[0], 'cgb', 128 * KB, True), (S[3], 'cgb', 0, True), (S[2], 'dmg', 32 * KB, True),
         (S[5], 'dmg', 128 * KB, False), (S[4], 'cgb', 8 * KB, False), (LONG, 'cgb', 32 * KB, True)]


def playback(audio, q5):
    """PCM版の録音と、鳴るはずの波形との相関 (区間ごとの最小)"""
    t = np.arange(int(len(q5) / model.FS * 48000)) / 48000
    want = q5[np.minimum((t * model.FS).astype(int), len(q5) - 1)].astype(float)
    n, worst = 3600, 1.
    for s in range(4800, len(want) - 6000, 14400):
        y = want[s:s + n]
        if y.std() > 1:
            worst = min(worst, max(-np.corrcoef(audio[s + l:s + l + n], y)[0, 1] for l in range(140, 200)))
    return worst


def check(case, want):
    text, gb, cart, play = case
    sec, m, audio = rom.synthesize(text, gb, cart, play)
    bad = rom.compare_front(m, want)
    T = want['frames']
    if m['frames'] != T:
        bad.append(f"コマ数 {m['frames']}")
    elif model.WAVE:
        got = m['sound'][:T * 32].reshape(-1, 32)[:, :23]
        if not np.array_equal(got, np.array([list(x) for x in want['wave']])):
            bad.append('音源の設定')
    elif not np.array_equal(m['sound'][:T * model.HOP], want['pcm']):
        bad.append('音声')
    length = T * model.HOP / model.FS
    extra = ''
    if play and not model.WAVE:
        r = playback(audio, want['q5'])
        extra = f' 再生の相関 {r:.3f}'
        if r < .9:
            bad.append('再生')
    if play and abs(len(audio) / 48000 - length) > .1:
        bad.append(f'再生時間 {len(audio) / 48000:.2f}秒')
    print(f"{'NG ' + ' '.join(bad) if bad else 'OK'}  {gb} RAM{cart // KB}KB  {length:.1f}秒の音声を {sec:.1f}秒で合成{extra}  {text[:14]}", flush=True)
    return not bad


cases = [(t, gb, ram, True) for t in sys.argv[1:] for gb, ram in (('cgb', 128 * KB), ('dmg', 32 * KB))] or CASES
wants = [rom.expected(*c[:3]) for c in cases]
with ThreadPoolExecutor(4) as ex:
    sys.exit(not all(ex.map(check, cases, wants)))
