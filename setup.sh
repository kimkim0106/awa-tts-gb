#!/bin/sh
# Python環境と、元エンジンから中間値を書き出すツールを用意する
set -e
cd "$(dirname "$0")"
[ -d venv ] || uv venv -q venv
uv pip install -q --python venv/bin/python -r requirements.txt
venv/bin/python dumpgen.py
clang++ -std=c++20 -O2 ref/dump.cpp ref/awa_hot.cpp -o ref/dump
