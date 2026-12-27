# awagb — awa-tts をゲームボーイで動かす試作

`awagb.gb` … MBC5、ROM 512KB。初代はカートリッジRAM 32KB以上が必要、カラーは本体WRAMも使うので無くても動く。初代 / カラー両対応(カラーは倍速モード)。

- 十字キー+A: 入力 / B: 1文字消す / SELECT: 直前の文字を ゛゜小文字・、。？！に切替
- `’` はアクセントの下がり目(その直前の音のあとで下がる)、`／` はアクセント句の区切り
- START: 合成して再生。文を変えなければ2回目はすぐ再生。B: 合成・再生の中断
- 助詞の「は・へ」は「わ・え」と入力。最大40文字
- 音声の長さの上限(起動時に使えるメモリを調べて決める。超えた分は途中まで再生)

  | カートリッジRAM | カラー | 初代 |
  |---|---|---|
  | なし | 約3.0秒 | 動かない |
  | 32KB | 約7.0秒 | 約4.0秒 |
  | 64KB以上 | 約7.9秒 | 約7.9秒 |

## 作り直し方
必要なもの: RGBDS 1.0系、clang、uv、bdf2gb、隣のフォルダの `../utf8_text`

```sh
./setup.sh        # 初回だけ
./build.sh gen    # awagb.gb を生成。アセンブリだけ変えたときは gen 不要
```

- `gbm.py`〜`gbm4.py`: ROMと1バイトまで一致する整数版の参照モデル
- `gen.py`: 重みからテーブルと展開済み行列コードを生成 / `gfx.py`: 文字と画面の文言
- `rom/`: アセンブリ / `ref/`: 元の awa-tts
- `test.py` `one.py` `t_front.py` `t_len.py` `t_margin.py` `t_a3.py` `prof.py`: SameBoyコア(`sbrun.c`)での照合と計測。
  `./sbbuild.sh` でランナーを作り(初回はソースを取得)、`sh all.sh` で実行。`SB_RAM=32768` のようにカートリッジRAMの容量を変えて試せる(0も可)。ブートROMは /Applications/SameBoy.app のものを使う

## 権利
モデルと元コードは sizumita/awa-tts (Apache License 2.0、`ref/LICENSE`)。
画面の文字は美咲ゴシック第2 (Copyright (C) 2002-2021 Num Kadoma、改変・商用を問わず自由に再配布可、無保証。`font/misaki.txt`)。
字の抽出とタイル化には utf8_text の `tools/gen_font.py` と bdf2gb を使う(既定は `../utf8_text`、環境変数 `UTF8_TEXT` で変更可)。
