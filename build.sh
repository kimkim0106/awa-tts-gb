#!/bin/sh
# ./build.sh [gen]  /  MODEL=754b ./build.sh gen  (重みを変えたときは gen が必要)
set -e
# ROMの名前: awa-tts-gb-<wave|pcm>[-2kb|-252b][-128k]
O=awa-tts-gb-pcm
if [ "$VOICE" = wave ]; then O=awa-tts-gb-wave; fi
if [ "$MODEL" != 754b ]; then O=$O-${MODEL:-2kb}; fi
if [ "$SMALL" = 1 ]; then O=$O-128k; fi
cd "$(dirname "$0")"; PY="$PWD/venv/bin/python"; [ "$1" = gen ] && { "$PY" gen.py; [ -f "${UTF8_TEXT:-../utf8_text}/tools/gen_font.py" ] && "$PY" gfx.py || echo "utf8_text がないので、同梱の rom/gfx.asm を使います"; }
cd rom; rm -f ../$O.gb *.o; for f in ram gen gfx engine front main; do rgbasm -Wno-obsolete -o $f.o $f.asm & done; wait
rgblink -n ../$O.sym -m ../$O.map -o ../$O.gb ram.o gen.o gfx.o engine.o front.o main.o
rgbfix -v -p 0 -m 0x1a -r 4 -t AWATTS -c ../$O.gb; rm -f *.o; ls -l ../$O.gb
