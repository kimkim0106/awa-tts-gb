#!/bin/sh
# ./build.sh [gen]  /  MODEL=754b ./build.sh gen  (重みを変えたときは gen が必要)
set -e
O=awagb; [ "$MODEL" = 754b ] && O=awagb754
[ "$VOICE" = wave ] && O=${O}w      # VOICE=wave: 波形メモリ音源とノイズ音源で鳴らす版
[ "$SMALL" = 1 ] && O=${O}s     # SMALL=1: 表を削った128KB版
cd "$(dirname "$0")"; PY="$PWD/venv/bin/python"; [ "$1" = gen ] && { "$PY" gen.py; [ -f "${UTF8_TEXT:-../utf8_text}/tools/gen_font.py" ] && "$PY" gfx.py || echo "utf8_text がないので、同梱の rom/gfx.asm を使います"; }
cd rom; rm -f ../$O.gb *.o; for f in ram gen gfx engine front main; do rgbasm -Wno-obsolete -o $f.o $f.asm & done; wait
rgblink -n ../$O.sym -m ../$O.map -o ../$O.gb ram.o gen.o gfx.o engine.o front.o main.o
rgbfix -v -p 0 -m 0x1a -r 4 -t AWATTS -c ../$O.gb; rm -f *.o; ls -l ../$O.gb
