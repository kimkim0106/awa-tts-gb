#!/bin/sh
set -e
cd "$(dirname "$0")"; PY="$PWD/venv/bin/python"; [ "$1" = gen ] && { "$PY" gen.py; "$PY" gfx.py; }
cd rom; for f in ram gen gfx engine front main; do rgbasm -Wno-obsolete -o $f.o $f.asm & done; wait
rgblink -n ../awagb.sym -m ../awagb.map -o ../awagb.gb ram.o gen.o gfx.o engine.o front.o main.o
rgbfix -v -p 0 -m 0x1a -r 4 -t AWATTS -c ../awagb.gb; ls -l ../awagb.gb
