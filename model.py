"""ROMと同じ整数演算をする参照モデル。

ROMの表とコードは gen.py がここの値から作り、tests/ がROMの出力と1バイト単位で照合する。
数値の丸め方を変えると両方が変わる。

  init()            重みを読み、表に使う定数を p に用意する
  run(ids, pros)    音素列 → 音声。途中の値は dbg に入る

環境変数: MODEL=2kb/754b/252b  VOICE=wave  SMALL=1  SIZE='{"rn":16,...}'
"""
import json
import os

import numpy as np

from common import MODEL, ROOT, dump

# ---- 単位と大きさ
D = {'2kb': 22, '754b': 16, '252b': 12}[MODEL]   # ネットワークの幅
R1 = 27                              # 正規化後の 1.0 (8bit)
HQ = 32 * R1                         # 層の間の 1.0 (16bit)
FS, HOP = 8192, 88                   # PCM版の標本化周波数と、1コマの標本数
TMAX = 736                           # コマ数の上限。メモリ量で決まる (tests/rom.py が設定)
KOUT = 5                             # 出力行列の小数部のビット数

WAVE = os.environ.get('VOICE') == 'wave'
SMALL = os.environ.get('SMALL') == '1'

# 表の細かさ。大きいほど正確でROMを使う
#  rn=正規化の段数  rt=層ごとの倍率 (0:答えを全部持つ N:N種の倍率表+足し算)  rs=足し戻しの倍率の種類 (0:出力ごと)
#  conv,w1,w2,ph=重みの代表値の数  cos=余弦表の振幅の細かさ (1natあたり 8か4段)
KNOB = dict(rn=126, rt=0, rs=0, conv=30, w1=12, w2=24, ph=32, cos=8)
if SMALL:
    KNOB.update(rn=16, rt=16, rs=1, ph=5, cos=4)
KNOB.update(json.loads(os.environ.get('SIZE') or '{}'))

HOLD = ({'252b': 30}.get(MODEL, 90), 3)       # 声の形の使い回し: 差がこれ以下なら、最大 (後ろの値-1) コマまで。(0,1) なら毎コマ計算
HFV, HFD = 24, 22    # 高域の雑音: 声より 24/16 nat 下までなら使う / 帯域内より 22/16 nat 以上強ければ専用の形にする
ROT = 18             # 波形メモリ版: 波形の開始位置 (1/32周期)。差し替えの瞬間が目立たないよう、0付近から始める
FT = 2816            # 波形メモリ版: 1コマの長さ (262144Hzのタイマーで)
MIX = np.array([[2, 4, 4, 4, 2], [1, 3, 8, 3, 1], [0, 2, 12, 2, 0]])    # 下地を前後2コマと混ぜる割合 (/16)。母音など/その他/破裂音など
WGAIN = 3.0          # 波形メモリ版: 4bitにするときの増幅

S8 = np.arange(-128, 128)


class Params:
    pass


p = Params()
PEAK = {}            # 途中の値の最大 (桁あふれの監視用)


def note(name, v):
    PEAK[name] = max(PEAK.get(name, 0), int(np.abs(v).max()))


def rnd(x):
    return np.floor(np.asarray(x) + .5).astype(int)


def sat8(x):
    return np.clip(x, -127, 127)


def wrap8(x):
    return ((np.asarray(x) + 128) & 255) - 128


# ==== 定数の準備 ====

def intify(w, axis, near=False):
    """重みを、組ごとに 整数q × 倍率 へ戻す。axis: None=全体 0=列ごと 1=行ごと。near=戻せなければ15段階で近似"""
    w = w.astype(float)
    q = np.zeros(w.shape, int)
    if axis is None:
        groups = [np.index_exp[:]]
    elif axis == 0:
        groups = [np.index_exp[:, j] for j in range(w.shape[1])]
    else:
        groups = [np.index_exp[i] for i in range(w.shape[0])]
    scale = []
    for g in groups:
        v = w[g]
        mx = np.abs(v).max()
        if mx == 0:
            scale.append(0.)
            continue
        for k in range(1, 16):
            r = v / mx * k
            if np.abs(r - np.round(r)).max() < 2e-3 * k / k**0.5 + 1e-3:
                break
        else:
            if not near:
                raise ValueError('整数に戻せない重み')
        q[g] = np.round(r).astype(int)
        scale.append(mx / k)
    return q, np.array(scale)


def snap(W, n):
    """重みの大きさを n 種類以下の代表値にまとめる → (代表値, 符号付きの番号。0は重みなし)"""
    v = np.sort(np.abs(W[W != 0]))
    u = v[np.r_[True, np.diff(v) > 1e-6 * v[1:]]]
    if len(u) <= n:
        c = u
    else:
        c = np.exp(np.linspace(np.log(u[0]), np.log(u[-1]), n))
        for _ in range(60):
            k = np.abs(np.log(v)[:, None] - np.log(c)[None]).argmin(1)
            c = np.array([v[k == i].mean() if (k == i).any() else c[i] for i in range(n)])
    k = np.abs(np.abs(W)[..., None] - c).argmin(-1)
    return c, np.where(W == 0, 0, np.sign(W) * (k + 1)).astype(int)


def init_norm():
    """正規化と、層ごとの倍率・ずらし"""
    g, b = p.o['gb'][:12], p.o['gb'][12:]
    p.sq = rnd((S8 + .5)**2)
    p.rt = np.stack([sat8(rnd(S8[None] * (1 + g[l])[:, None] + b[l][:, None] * R1)) for l in range(12)])
    if KNOB['rt']:                       # 倍率の表 + 足し算
        c, k = snap(1 + g, KNOB['rt'])
        used = np.unique(k[k != 0])      # 符号ごとに別の表
        p.RTb = rnd(b * R1)
        p.RTt = np.stack([np.clip(rnd(S8 * np.sign(q) * c[abs(q) - 1]), -127, 127) for q in used])
        p.RTk = np.where(k == 0, -1, np.searchsorted(used, k))
        p.rt = np.stack([np.stack([
            sat8((p.RTt[p.RTk[l, d]] if p.RTk[l, d] >= 0 else 0 * S8) + p.RTb[l, d])
            for d in range(D)]) for l in range(12)])
    r = np.exp(np.linspace(np.log(13.), np.log(129.), KNOB['rn']))
    p.RN = np.clip(rnd((S8 + .5)[None] * R1 / r[:, None]), -127, 127)
    rms = np.sqrt(np.maximum(np.arange(1400) * 256 + 128, 1) / D)
    p.RNI = np.abs(np.log(rms)[:, None] - np.log(r)[None]).argmin(1)


def init_encoder():
    """音素ごとに動く部分。回数が少ないので16bitの積和"""
    o = p.o
    p.edw, sdw = intify(o['edw'], 1, o['coart'])
    p.ew1, sw1 = intify(o['ew1'], None)
    p.ew2, sw2 = intify(o['ew2'], 0)
    p.fe = rnd(sdw * 256)
    f2 = sw2 * sw1[0] * (8 * HQ * 32 / R1)
    n = np.maximum(np.ceil(f2 / 255), 1).astype(int)    # 倍率が8bitに収まらない列は、整数側を大きくする
    p.ew2 = p.ew2 * n
    p.fe2 = rnd(f2 / n)
    assert max(p.fe.max(), p.fe2.max()) < 256


def init_decoder():
    """コマごとに動く部分。積を表の段階で丸め、8bitで足す。最終値が±127に収まる倍率は calib.py で測る"""
    o = p.o
    if o['coart']:
        dw = o['ddw'].astype(float)                     # 固定の小数なので、そのまま代表値にまとめる
    else:
        dw, sdw = intify(o['ddw'], 1)
        dw = dw * sdw[:, None]
    w1, sw1 = intify(o['dw1'], None)
    w2, sw2 = intify(o['dw2'], 0)
    cal = json.load(open(f'{ROOT}/calib_{MODEL}.json'))
    CS, AS, amax = cal['CS'], cal['AS'], np.array(cal['amax'], float)
    p.C8, p.C8k = snap(dw / CS, KNOB['conv'])
    p.W18, p.W18k = snap(w1 / AS * CS, KNOB['w1'])
    g = 112. / amax * AS / 8
    back = sw2 * sw1[0] * 8 * HQ / R1 * AS / 8 / g      # 足し戻すときの倍率
    p.RSk = np.arange(D)
    if KNOB['rs']:                                      # N種に揃え、重み側で帳尻を合わせる
        lv = np.exp(np.linspace(np.log(back.max()), np.log(back[back > 0].min()), KNOB['rs']))[::-1]
        p.RSk = np.array([int(np.searchsorted(lv, x * (1 - 1e-9))) if x > 0 else 0 for x in back])
        g = np.where(back > 0, g * back / lv[p.RSk], g)
        back = lv
    p.W28, p.W28k = snap(w2 * g[None], KNOB['w2'])
    p.RS8 = np.stack([rnd(S8 * x) for x in back])


def init_phoneme():
    """入力の埋め込み、継続長、抑揚、コマへの展開"""
    o = p.o
    p.EMB = rnd(o['art'] @ o['in_proj'][:24] * 1024)
    p.PR = rnd(o['in_proj'][24:] * 1024 / 64)
    # [エンコーダ出力, 韻律] → 長さ2, 抑揚3
    tau = [float(np.clip(np.log1p(np.exp(x)), .15, 5)) for x in o['f0_tau']]
    k = np.arange(-5, 6)
    p.SM = rnd(15 * np.exp(-np.abs(k) / np.where(k < 0, tau[0], tau[1])))
    DU = 40                                             # 長さの対数の単位
    FU = 128 * 1024 / 15 / p.SM.sum()                   # 抑揚の単位。平滑化のあと (acc>>2)*15>>8 で 1/128 になる
    unit = np.array([DU * 32, DU * 32, FU * 32, FU * 32, FU * 32])
    p.PH = np.concatenate([rnd(np.concatenate([o['dur_w'], o['f0_h']], 1) * unit / R1),
                           rnd(np.concatenate([o['dur_lin'], o['f0_lin']], 1) * unit / 64)])
    p.DB = rnd((o['bd56'] + o['durb'][0]) * DU * 32 + 16)
    p.DB1 = int(rnd(o['durb'][1] * DU * 32))
    p.durt = np.clip(rnd(np.expm1(np.arange(256) / DU)), 1, 127)     # 1音素の上限 127コマ (約1.4秒)
    # 音素の中の位置: 始点 ST0 から1コマごとに DL を足し、端からの距離 POSe を加える
    pos = o['pos'] * R1 * 64
    start = rnd(pos[1][None] + np.log1p(np.arange(256))[:, None] * .25 * pos[2])
    slope = rnd(pos[0] - pos[1])
    p.POSe = rnd(np.arange(9)[:, None] * .125 * pos[3])
    p.STEP = np.array([0] + [65536 // d if d > 1 else 65535 for d in range(1, 256)])
    p.DL = np.array([[(int(v) * int(s)) >> 16 for v in slope] for s in p.STEP])
    p.ST0 = start + (p.DL >> 1)
    r = (np.arange(256) + .5) / 256
    p.BZ = np.stack([rnd((1 - r)**2 * 255), rnd(2 * r * (1 - r) * 255), rnd(r * r * 255)], 1)


def mel(f):
    """周波数 → メル軸の位置 (12kHz で 1)"""
    return np.log1p(f / 700) / np.log1p(12000 / 700)


def spectrum(curve):
    """周波数 → 対数振幅の曲線(行ごと)から、33ビン(0〜4096Hz)の対数振幅と最小位相を求める"""
    M = 2048
    h = M // 2
    f = np.arange(h + 1) * 12000 / h
    B = curve(f)
    c = np.fft.irfft(B, axis=1)
    mp = np.zeros((len(B), M))
    mp[:, 0] = c[:, 0]
    mp[:, 1:h] = 2 * c[:, 1:h]
    mp[:, h] = c[:, h]
    ph = np.fft.rfft(mp, axis=1).imag
    fb = np.arange(33) * FS / 64
    at = lambda A: np.stack([np.interp(fb, f, a) for a in A])
    return at(B), at(ph)


def basis():
    """ケプストラム係数から、声の対数振幅と最小位相、雑音の対数振幅への線形写像"""
    B, Ph = spectrum(lambda f: np.cos(np.arange(p.nh)[:, None] * (mel(f) * np.pi)))
    fb = np.arange(33) * FS / 64
    w = 2 * np.pi * fb / 24000
    glottal = sum(2 * p.o['glottal_phase'][i] / (1 + (i + 1) / 4) * np.sin((i + 1) * w) for i in range(16))
    return B, Ph, np.cos(np.arange(p.nn)[:, None] * (mel(fb) * np.pi)), glottal


def init_output():
    """デコーダ出力 → 声の対数振幅33, 位相33, 雑音の形の得点, 雑音の平均(帯域内/高域), 抑揚の微調整"""
    o = p.o
    f = 2**KOUT
    B, Ph, Bn, glottal = basis()
    sv = np.array([3.] + [1.5 / (1 + .25 * k) for k in range(1, p.nh)])
    sn = np.array([2.5] + [1.2 / (1 + .28 * k) for k in range(1, p.nn)])
    mean, nmean = o['mcep_mean'][:p.nh], o['mcep_mean'][p.nh:p.nh + p.nn]
    level = np.log(1.155 / (1.03 * np.sqrt(FS / 200 * 3) / 3))       # 雑音と声の音量の比
    Wv, Wn = o['out_v'] * sv, o['out_n'] * sn
    Bn = Bn[:, ::2]
    # 雑音の形の代表。最後の1つは高域用: 4〜12kHz の雑音(サ行など)を、出せる帯域に移して鳴らす
    shapes = np.array(json.load(open(f'{ROOT}/noise_shapes.json')))
    p.NK = len(shapes)
    fh = np.arange(4000, 12001, 125.)
    Bh = np.cos(np.arange(p.nn)[:, None] * mel(fh) * np.pi).mean(1)
    high = np.interp(np.arange(17), [0, 6, 9, 12, 14, 16], [-4, -3, -1.2, .4, .9, .8])
    high -= .5 * np.log(np.exp(2 * high).mean())
    Sc = shapes - shapes.mean(1, keepdims=True)
    SU = 5. if o['coart'] else 12.                      # 得点の単位。混ぜるモデルは下地を8bitで持つので粗くする
    nb = nmean @ Bn + level
    bp = mean @ Ph + glottal
    p.OUT = rnd(np.concatenate([
        (Wv @ B) * 16, np.zeros((D, 33)), (Wn @ Bn) @ Sc.T * SU, (Wn @ Bn).mean(1, keepdims=True) * 16,
        Wn @ Bh[:, None] * 16, o['f0_d'][:, None] * 128], 1) / R1 * f)
    bias = rnd(np.concatenate([
        mean @ B * 16, np.zeros(33), (Sc @ nb - (Sc**2).sum(1) / 2) * SU, [nb.mean() * 16],
        [(nmean @ Bh + level) * 16], [o['f0_bias'][0] * 128 - 64]]) * f + f / 2)
    # 位相は8bitの折り返しで足せる。前半と後半の列は別バンクに置くので、代表値も別
    W = (Wv @ Ph) * 256 / 2 / np.pi / R1
    W = np.where(np.abs(W) * 127 < .5, 0, W)
    p.PH8 = [snap(W[:D // 2], KNOB['ph']), snap(W[D // 2:], KNOB['ph'])]
    # 音素ごとの声の形の下地 (754/252バイトモデル)。ないモデルでは全部同じ
    p.coart = o['coart']
    if p.coart:                                         # メル軸に等間隔の表で渡される
        curve = lambda t, f: np.stack([np.interp(mel(f), np.linspace(0, 1, t.shape[1]), x) for x in t])
        pvB, pvPh = spectrum(lambda f: curve(o['prior_sh64'], f))
        pnB, pnH = curve(o['prior_sn32'], np.arange(17) * 256.), curve(o['prior_sn32'], fh).mean(1)
    else:
        pv, pn = o['prior'][:, :p.nh], o['prior'][:, p.nh:]
        pvB, pvPh, pnB, pnH = pv @ B, pv @ Ph, pn @ Bn, pn @ Bh
    p.prior = p.coart or bool(o['prior'].any())
    prior = np.concatenate([pvB * 16, np.zeros((56, 33)), pnB @ Sc.T * SU, pnB.mean(1, keepdims=True) * 16,
                            pnH[:, None] * 16, np.zeros((56, 1))], 1)
    p.OUTB = bias
    p.OUTBP = bias[None] + rnd(prior * f)
    p.PHBP = rnd((np.angle(np.exp(1j * bp)) + pvPh) * 256 / 2 / np.pi) & 255
    if p.coart:                                         # 8bitで持ち、割合ごとの表で掛けて足す
        p.PR8 = rnd(prior)
        assert np.abs(p.PR8).max() < 128, np.abs(p.PR8).max()
        p.MX = np.stack([rnd(S8 * k * f / 16) for k in range(1, 17)])
        p.MIXC = np.ones(56, int)
        p.MIXC[[*range(8, 13), 24, *range(28, 32), 35, 45, 46, 47]] = 0
        p.MIXC[[18, 19, 22, 23, 26, 27, 33, 36, *range(38, 42), 43, 44, *range(49, 53)]] = 2
    shapes = np.concatenate([shapes, [high]])
    p.NMAX = rnd(shapes.max(1) * 16)                    # 形ごとの 平均→最大, 平均→実効値
    p.NOFS = rnd(-shapes.mean(1) * 16)
    return shapes


def init_voice(shapes):
    """倍音と雑音の表"""
    AMAX, AT = 800 if p.coart else 930, 112.            # 252バイトモデルは波形の山が高いので控えめに
    per = 2**(-(S8 + 64) / 128 * np.log2(np.e)) * FS / 200           # 抑揚 → 周期[標本]
    p.INC = rnd(65536 / per)                                         # 1標本の位相の進み (65536=1周)
    # 倍音の振幅 = 2*64*AMAX/周期/128 * e^(-減衰/16)。段 k の表は AT*e^(-k/8) (cos=4 なら /4)
    CQ = KNOB['cos']
    p.CSH = 1 if CQ == 8 else 2
    p.KN = 38 * CQ // 8
    p.KOF = np.maximum(rnd(-16 * np.log(AMAX / per / AT)), 0)
    a = np.arange(256) * 2 * np.pi / 256
    p.COS = np.stack([rnd(AT * np.exp(-k / CQ) * np.cos(a)) for k in range(p.KN)])
    # 音量の圧縮: 最大音量(1/16nat) → 出力の段。大きい音は比1/2、小さい音は急に絞る
    top, knee, below = 12, 6.5, 2.5
    d = (top - S8) / 16.
    y = np.where(d < 0, 0, np.where(d < knee, d * .5, knee * .5 + (d - knee) * below))
    p.comp = np.clip(rnd(255 - y * 16), 0, 255)
    # 雑音の波形と音量 (PCM版)
    rng = np.random.default_rng(3)
    n = 512
    nw = []
    for c in shapes:
        X = np.exp(np.interp(np.linspace(0, 16, n // 2 + 1), np.arange(17), c)) * np.exp(2j * np.pi * rng.random(n // 2 + 1))
        X[0] = 0
        x = np.fft.irfft(X)
        nw.append(np.clip(rnd(x / np.sqrt((x**2).mean()) * 32), -127, 127))
    nw[-1] = rnd(nw[-1] * .75)
    p.NW = np.array(nw)
    p.NLN = 26
    r0 = AMAX * 64 * .5 / 128
    p.NL = np.stack([np.clip(128 + rnd(S8 / 32 * r0 * np.exp(-k / 8 - 1.)), 0, 255) for k in range(p.NLN)])
    # PCM版: 声+雑音 → パルス音源2つの音量 (31段階)
    x = (np.arange(512) - 256) / 128.
    p.q5 = rnd(15 * np.tanh(x * 2.8))
    p.TQ = (((p.q5 + 16) >> 1) << 4) | ((p.q5 + 15) >> 1)
    # 波形メモリ版: 周波数レジスタ, 4bit化, ノイズ音源の速さ(4096〜32768Hz)と音量
    p.WP = rnd(per * 8)
    p.Q4 = np.clip(rnd(7.5 + 7.5 * np.tanh(S8 / 128. * WGAIN)), 0, 15)
    p.NR43 = [0x60, 0x60, 0x50, 0x70, 0x70, 0x60, 0x43, 0x60, 0x40]
    p.NV = np.clip(rnd(2 * r0 * np.exp(-np.arange(p.NLN) / 8 - 1.) * WGAIN * 7.5 / 128), 0, 15)


def init():
    p.o = dump('あ')                                    # 重みはどの文でも同じ
    p.nh, p.nn = p.o['out_v'].shape[1], p.o['out_n'].shape[1]
    init_norm()
    init_encoder()
    init_decoder()
    init_phoneme()
    init_voice(init_output())


# ==== ネットワーク ====

def norm(h):
    """16bit → 実効値を揃えた8bit"""
    top = np.bitwise_or.reduce(np.where(h < 0, ~h, h), axis=1)
    sh = np.zeros(len(h), int)
    for i, o in enumerate(top):
        while sh[i] < 14 and not ((o << sh[i]) & 0x4000):
            sh[i] += 1
    m = (h << sh[:, None]) >> 8
    S = p.sq[m + 128].sum(1)
    return p.RN[p.RNI[S >> 8][:, None], m + 128]


def taps(T, K, layer):
    """畳み込みの各タップについて (番号, 書く側のコマ, 読む側のコマ)"""
    dil = 1 << (layer % 3)
    for j in range(K):
        s = np.arange(T) + (j - K // 2) * dil
        ok = (s >= 0) & (s < T)
        yield j, ok, s[ok]


def modulate(h, layer):
    return np.take_along_axis(p.rt[layer].T, norm(h) + 128, 0)


def encoder(h):
    for l in range(4):
        r = modulate(h, l)
        acc = np.zeros(h.shape, int)
        for j, ok, s in taps(len(h), p.edw.shape[1], l):
            acc[ok] += r[s] * p.edw[:, j]
        ct = sat8(np.sign(acc) * ((np.abs(acc) * p.fe + 128) >> 8))
        a = np.minimum(np.maximum(ct @ p.ew1 + 4, 0) >> 3, 254)
        a2 = a @ p.ew2
        h = h + np.sign(a2) * ((np.abs(a2) * p.fe2 + 16) >> 5)
    return norm(h)


def mac8(x, c, K, name=None):
    """8bitの積和。x[コマ,入力] K[入力,出力]=代表値の番号。負の重みは -x で表を引く"""
    s = np.zeros((len(x), K.shape[1]), int)
    for i in range(K.shape[0]):
        for sign in (1, -1):
            out = np.nonzero(K[i] * sign > 0)[0]
            if len(out):
                s[:, out] += rnd(wrap8(sign * x[:, i])[:, None] * c[np.abs(K[i][out]) - 1][None])
    if name:
        note(name, s)
    return wrap8(s)


def decoder(h):
    for l in range(8):
        r = modulate(h, 4 + l)
        acc = np.zeros(h.shape, int)
        for j, ok, s in taps(len(h), p.C8k.shape[1], l):
            k = p.C8k[:, j]
            acc[ok] += np.where(k == 0, 0, np.sign(k) * rnd(r[s] * p.C8[np.abs(k) - 1]))
        note('ct8', acc)
        a = np.maximum(mac8(wrap8(acc), p.W18, p.W18k, 'a8'), 0)
        a2 = mac8(a, p.W28, p.W28k, 'r8')
        h = h + np.take_along_axis(p.RS8[p.RSk].T, a2 + 128, 0)
        note('hdec', h)
    return norm(h)


def expand(ids, ph, dur, q):
    """音素 → コマ。戻り値: デコーダ入力, 抑揚, コマごとの音素"""
    frames, pitch, fid = [], [], []
    for i in range(len(ids)):
        n = int(dur[i])
        if n == 0:
            continue
        st = ph[i] * 64 + p.ST0[n]
        r = int(p.STEP[n]) >> 1
        for off in range(n):
            if len(frames) >= TMAX:
                break
            frames.append(st + p.POSe[min(off, n - 1 - off, 8)])
            fid.append(ids[i])
            st = st + p.DL[n]
            s = sum(int(np.sign(q[i][c])) * (abs(int(q[i][c])) * int(p.BZ[r >> 8][c])) for c in range(3))
            pitch.append(int(np.clip((s + 128) >> 8, -127, 127)))
            r = (r + int(p.STEP[n])) & 65535
    return np.array(frames), np.array(pitch), np.array(fid)


def blend(fid):
    """出力の下地。前後2コマの音素の下地を混ぜる。割合は中央の音素で決まり、同じ音素が続く分はまとめる"""
    if not p.coart:
        return p.OUTBP[fid]
    T = len(fid)
    out = np.tile(p.OUTB, (T, 1))
    for t in range(T):
        around = fid[np.clip(np.arange(t - 2, t + 3), 0, T - 1)]
        share = 0
        for i in range(5):
            share += int(MIX[p.MIXC[fid[t]], i])
            if i == 4 or around[i + 1] != around[i]:
                if share:
                    out[t] += p.MX[share - 1][p.PR8[around[i]] + 128]
                share = 0
    return out


def pick(hd, fid):
    """声の形を計算し直すコマを選ぶ。戻り値: コマごとの、使う計算結果の番号"""
    src = np.zeros(len(hd), int)
    last = 0
    for t in range(len(hd)):
        same = fid is None or fid[t] == fid[last]
        if not (t and t - last < HOLD[1] and same and np.abs(hd[t] - hd[last]).sum() <= HOLD[0]):
            last = t
        src[t] = last
    return src


# ==== 声を作る ====

def harmonics(shape, inc, kof, count):
    """聞こえる倍音を順に返す: (番号m, 位相の進み, 声の形の位相, 余弦表)"""
    phase, jv = shape
    st = 0
    for m in range(1, count + 1):
        st += inc
        if st >= 125 * 256:                             # 4kHz付近まで
            return
        b = (st + 256) >> 9                             # 半ビン単位の位置
        w = int(jv[b >> 1])
        if b & 1:
            w = (w + int(jv[(b >> 1) + 1])) >> 1
        k = (kof + w) >> p.CSH
        if k < p.KN:
            yield m, st, int(phase[(st + 512) >> 10]), p.COS[k]


class PcmVoice:
    """8192Hzの音声を作る"""

    def __init__(self):
        self.th, self.seed, self.out, self.count = 0, 1, [], []

    def frame(self, shape, ns, nk, inc, kof, f0):
        v = np.full(HOP, 128)
        n = 0
        for m, st, ph, cos in harmonics(shape, inc, kof, 16):
            # 8標本ごとに16bitの位相へ合わせ直し、間は8bitで進める
            start = (m * self.th + (ph << 8)) & 65535
            step = (st + 128) >> 8
            phase = ((start + np.repeat(np.arange(11), 8) * 8 * st) >> 8) + np.tile(np.arange(8), 11) * step
            v = v + cos[phase & 255]
            n += 1
        self.count.append(n)
        note('voice', v - 128)
        self.th = (self.th + HOP * inc) & 65535
        self.seed = (self.seed * 5 + 0x3611) & 0xffff
        noise = 128
        if nk < p.NLN:
            noise = p.NL[nk][p.NW[ns][((self.seed >> 7) + np.arange(HOP)) & 511] + 128]
        self.out.append((v & 255) + noise)


class WaveVoice:
    """波形メモリ音源とノイズ音源の設定を作る。1コマ: 波形16, NR33, NR34, 長さ2, NR42, NR43, 更新フラグ"""

    def __init__(self):
        self.rest, self.wave, self.noise, self.out = 0, None, None, []

    def frame(self, shape, ns, nk, inc, kof, f0):
        v = np.full(32, 128)
        for m, st, ph, cos in harmonics(shape, inc, kof, 15):
            v = v + cos[(ph + (ROT + np.arange(32)) * m * 8) & 255]
        g = p.Q4[v & 255]
        wave = bytes((g[::2] << 4 | g[1::2]).tolist())
        # 周期の切れ目で差し替わるように、長さを周期の整数倍にする。余りは次のコマへ
        P = int(p.WP[f0 + 128])
        dur = 0
        self.rest += FT
        while True:
            self.rest -= 4 * P
            dur += 4 * P
            if self.rest < 2 * P:
                break
        freq = 2048 - P
        vol = int(p.NV[nk]) if nk < p.NLN else 0
        noise = (vol << 4, p.NR43[ns]) if vol else (8, 0)
        flag = (wave != self.wave) | ((noise != self.noise) << 1)
        self.wave, self.noise = wave, noise
        self.out.append(wave + bytes([freq & 255, (freq >> 8) | (0x80 if flag & 1 else 0), dur & 255, dur >> 8, *noise, flag]))


def run(ids, pros, dbg=None, fdur=None):
    """ids=音素列, pros=韻律特徴(1.0=64) → 31段階の音声。fdur で音素の長さを指定できる"""
    x = p.EMB[ids] + pros @ p.PR
    note('x', x)
    ph = encoder(norm(x) * 32)
    # 音素の長さと抑揚
    z = np.concatenate([ph, pros], 1) @ p.PH
    note('ph', z)
    on = ~np.isin(ids, [3, 5, 6, 7]) | (z[:, 1] + p.DB1 > 0)
    dur = np.where(on, p.durt[np.clip((z[:, 0] + p.DB[ids]) >> 5, 0, 255)], 0)
    if fdur is not None:
        dur = fdur
    h, pitch, fid = expand(ids, ph, dur, sat8((z[:, 2:] + 16) >> 5))
    note('hs', h)
    T = len(h)
    hd = decoder(norm(h) * 32)
    # 出力の行列
    src = pick(hd, fid if p.prior else None)
    z = hd @ p.OUT + blend(fid)
    note('z', z)
    zk = z >> KOUT
    amp = np.clip(zk[:, :33], -112, 112)
    phase = (mac8(hd[:, :D // 2], *p.PH8[0]) + mac8(hd[:, D // 2:], *p.PH8[1]) + p.PHBP[fid]) & 255
    score = z[:, 66:66 + p.NK]
    low, high = (np.clip(zk[:, 66 + p.NK + i], -112, 112) for i in (0, 1))
    # 抑揚: 前後5コマで均し、コマごとの微調整を足す
    pad = np.concatenate([np.zeros(5, int), pitch, np.zeros(5, int)])
    acc = sum(p.SM[k] * pad[k:k + T] for k in range(11))
    f0 = np.clip((((acc >> 2) * 15) >> 8) + zk[src, 66 + p.NK + 2], -127, 127)
    pcm, wave = PcmVoice(), WaveVoice()
    for t in range(T):
        if src[t] == t:                                 # 使い回すコマは高さ(f0)だけ変える
            a = amp[t] - (f0[t] >> 4)
            mv = int(a[1:].max())
            ns = int(score[t].argmax())
            nl = int(low[t]) + int(p.NOFS[ns])
            hi = int(high[t])
            if hi > nl and hi > max(mv - HFV, -128):
                if hi - nl >= HFD:
                    ns = p.NK
                nl = hi
            mx = max(mv, min(nl + int(p.NMAX[ns]), 127))
            down = 255 - int(p.comp[mx + 128])
            shape = phase[t], np.minimum(np.maximum(mx - a, 0) + down, 255)     # 位相と、最大からの減衰(1/16nat)
            nk = max(min(mx - nl + down, 255) - 16, 0) >> 1
        args = shape, ns, nk, int(p.INC[f0[t] + 128]), int(p.KOF[f0[t] + 128]), int(f0[t])
        pcm.frame(*args)
        wave.frame(*args)
    ix = np.concatenate(pcm.out)
    if dbg is not None:
        dbg.update(ph=ph, dur=dur, hd=hd, f0=f0, z=z, src=src, frames=T, pcm=p.TQ[ix], wave=wave.out, harmonics=np.array(pcm.count))
    return p.q5[ix]


def features(o):
    """dump の結果 → run の入力"""
    return o['ids'], rnd(o['pros'] * 64)
