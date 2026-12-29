# awa-tts-gb

日本語の超小型音声合成 [awa-tts](https://github.com/sizumita/awa-tts) を、ゲームボーイ本体のCPUだけで動かすROM。
ひらがなを入力すると、754バイトのニューラルネットで音声を計算して喋る。

## ROM

| | 波形メモリ版(おすすめ) | PCM版 |
|---|---|---|
| ファイル | `awa-tts-gb-wave.gb` | `awa-tts-gb-pcm.gb` |
| 鳴らし方 | 波形メモリ音源 + ノイズ音源 | パルス音源2つをDAC代わりに使う |
| 音 | 澄んでいる | 高い音が混ざる |

1秒喋るのに、カラーで約3秒、初代で約6秒の計算時間がかかる(エミュレータでの実測)。

ビルド済みのROMは [Releases](https://github.com/kimkim0106/awa-tts-gb/releases) にある。

## 動く環境

- ゲームボーイ / ゲームボーイカラー(実機での確認はカラーのみ)
- カートリッジ: MBC5、ROM 256KB以上
- カートリッジRAM: 初代は32KB以上が必要。カラーはなくても動く

喋れる長さはメモリの量で決まる(波形メモリ版 / PCM版)。

| カートリッジRAM | カラー | 初代 |
|---|---|---|
| なし | 3.2秒 / 3.0秒 | - |
| 32KB | 8.7秒 / 7.0秒 | 4.6秒 / 4.0秒 |
| 64KB以上 | 10秒 / 7.9秒 | 10秒 / 7.9秒 |

## 使い方

| ボタン | 動作 |
|---|---|
| 十字キー + A | 文字を入力(最大40文字) |
| B | 1文字消す / 合成・再生を止める |
| SELECT | 直前の文字を濁点・半濁点・小文字、`、。？！` に切り替える |
| START | 喋る |

- 助詞の「は」「へ」は「わ」「え」と入力する
- `’` は声の下がり目、`／` は句の区切り。入れると抑揚が自然になる

## ビルド

RGBDS 1.0系、clang、uv が必要。

```sh
./setup.sh                              # 初回だけ
MODEL=754b VOICE=wave ./build.sh gen    # 波形メモリ版
MODEL=754b ./build.sh gen               # PCM版
MODEL=252b VOICE=wave ./build.sh gen    # 252バイトモデルの波形メモリ版
```

`MODEL` は `754b`、`252b`、`2kb`(省いたとき)から選ぶ。`252b` は awa-tts で実験扱いのモデルで、合成は754バイト版より約1割速い。
`SMALL=1` を付けると128KBのROMになる(波形メモリ版のみ確認済み)。

## 中身

- `rom/`: アセンブリ
- `model.py`: ROMと同じ計算をする参照モデル
- `gen.py`: `model.py` の値から、計算用の表と行列計算のコードを生成
- `calib.py`: 8bit計算の倍率を測る(モデルを変えたとき)
- `gfx.py`: 画面の文字。変更には非公開の utf8_text と bdf2gb が必要なので、変換済みの `rom/gfx.asm` を同梱
- `tests/`: ROMをSameBoyのコアで動かし、参照モデルと照合する

## テスト

macOS用。`/Applications/SameBoy.app` のブートROMを使う。`MODEL` などの変数は、ビルドしたときと同じものを付ける。

```sh
./tests/build_runner.sh                                      # 初回だけ
MODEL=754b VOICE=wave venv/bin/python tests/check.py         # ROMの出力を参照モデルと照合
MODEL=754b VOICE=wave venv/bin/python tests/front.py         # かなの読み取り
MODEL=754b VOICE=wave venv/bin/python tests/margin.py        # 桁あふれの余裕
MODEL=754b VOICE=wave venv/bin/python tests/quality.py       # 元の音声との差
MODEL=754b VOICE=wave venv/bin/python tests/prof.py          # 処理ごとの時間
```

## 参考

FFTを使わない合成と波形メモリ音源での再生は、awa-tts の Tier 1 / Tier 2 を参考にした。

ここに至るまでの経緯と実測の数字は [docs/history.md](docs/history.md) にある。

## ライセンス

Apache License 2.0

- [awa-tts](https://github.com/sizumita/awa-tts) のソースとモデルを `ref/` に無改変で含む(Apache License 2.0)
- 画面の文字は [美咲フォント](https://littlelimit.net/misaki.htm)(Copyright (C) 2002-2021 Num Kadoma)

任天堂および awa-tts の公式のものではない。
