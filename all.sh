mkdir -p out
venv/bin/python prof.py > out/prof.log 2>&1 &
for a in "0 cgb 0" "1 cgb 0" "2 dmg 1" "3 cgb 1" "4 dmg 0" "5 cgb 0"; do venv/bin/python one.py $a 2>&1 | grep -v SDL | tail -3 & done; wait; grep -v SDL out/prof.log | tail -26
