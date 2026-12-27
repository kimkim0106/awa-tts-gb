SECTION "wram",WRAM0[$C000]
wRing:: ds 768        ; 22ch x 32フレームのリング
wAcc:: ds 256
wAcc2:: ds 64
wF2:: ds 64
wA:: ds 48
wSt:: ds 44
 ds 36
wReL:: ds 64          ; FFTは各ページ先頭64バイトだけを使う
 ds 192              ; スタック (WRAMバンク切替の影響を受けない $C000台に置く)
wStackTop::
wReH:: ds 64
wMisc::
wText:: ds 48
wTextLen:: db
wState:: db           ; 0=入力 1=合成 2=再生
wDirty:: db
wCurX:: db
wCurY:: db
wKeys:: db
wPrev:: db
wRep:: db
wProg:: ds 3
wPInc:: ds 2
wBar:: db
wPcmT:: ds 2
wTMax:: ds 2
wTrunc:: db
wLm:: ds 34
wLn:: ds 34
wFO:: ds 2            ; 復号フレームの開始位置
wNBlk:: db
wMap:: ds 32          ; 4KBブロック表: 0-31=カートリッジ(8KBバンク*2+半分), $80+n=本体WRAMバンクn
wLast:: ds 22         ; 最後に声の形を計算したコマの復号出力
 ds 192-(@-wMisc)
wImL:: ds 256
wImH:: ds 256
wHv:: ds 128
wHn:: ds 64
wHnN:: ds 64
wOlaL:: ds 256
wOlaH:: ds 256
wMac:: ds 768
wHv2:: ds 130
wDl:: ds 44
 ds 82
SECTION "wram2",WRAMX[$D000],BANK[1]
wIds:: ds 256
wPit:: ds 256
wMp0:: ds 256
wMp1:: ds 256
wHigh:: ds 256
wBrk:: ds 256
wFalls:: ds 256
wFv:: ds 2048
SECTION "hram",HRAM[$FF80]
hM:: ds 22
hX:: ds 38
hTap:: ds 7
hFP:: ds 2
hT:: ds 2
hTt:: ds 2
hR:: ds 2
hLay:: db
hNL:: db
hLix:: db
hEnc:: db
hDil:: db
hLook:: db
hSign:: db
hRnd:: ds 2
hI:: db
hJ:: db
hLen:: db
hNT:: ds 2
hDi:: db
hOff:: db
hQ:: ds 3
hStep:: ds 2
hR16:: ds 2
hCGB:: db
hPos:: ds 2
hSeed:: ds 2
hOB:: db
hF0:: db
hTmp:: ds 8
hOut:: ds 3
hSP:: ds 2
hFO:: ds 2
hHold:: db            ; 声の形をあと何コマ使い回してよいか
hHalf:: db            ; 半サンプル版の波形を作成済みか
