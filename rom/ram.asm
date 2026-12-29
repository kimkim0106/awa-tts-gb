INCLUDE "defs.inc"
SECTION "wram",WRAM0[$C000]
wRing:: ds 768        ; 22ch x 32フレームのリング
wAcc:: ds 256
wAcc2:: ds 64
wF2:: ds 64
wA:: ds 48
wSt:: ds 44
 ds 36
wJv:: ds 34           ; 声の各ビンの減衰
 ds 30
 ds 192              ; スタック (WRAMバンク切替の影響を受けない $C000台に置く)
wStackTop::
 ds 64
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
wLast:: ds ND         ; 最後に声の形を計算したコマの復号出力
IF PRIOR
wLastId:: db
ENDC
IF COART
wIdw:: ds 5           ; 前後2コマの音素番号 (中央が今のコマ)
 ASSERT HIGH(wIdw)==HIGH(wIdw+5)
ENDC
 ds 192-(@-wMisc)
wV:: ds 128           ; 合成中の1コマ (88サンプル)
wN:: ds 128
 ds 640               ; 空き
wLastW:: ds 16         ; 波形メモリ版: 前のコマの波形と雑音
wLastN:: ds 2
wFirst:: db
 ds 109
wMac:: ds 1024
 ds 130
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
hI:: db
hLen:: db
hNT:: ds 2
hMv::
hDi:: db
hCnt::
hOff:: db
hQ:: ds 3
hSt::                 ; 展開と音声合成は同時に走らないので共用
hStep:: ds 2
hMth::
hR16:: ds 2
hCGB:: db
hTh:: ds 2            ; 声の位相
hSeed:: ds 2
hInc:: ds 2           ; 位相の進み
hKof:: db
IF PRIOR
hId:: db              ; 音素番号
ENDC
hNs:: db             ; 雑音の形
hNk:: db             ; 雑音の段
hCorr:: ds 2
hF0:: db
hTmp:: ds 8
hOut:: ds 3
hSP:: ds 2
hFO:: ds 2
hHold:: db            ; 声の形をあと何コマ使い回してよいか
