INCLUDE "defs.inc"
DEF LA EQU %10010001       ; BG on, タイル$8000系
DEF MAXT EQU 40
SECTION "vbl",ROM0[$40]
 reti
SECTION "head",ROM0[$100]
 nop
 jp Start
 ds $150-@,0
Start:
 di
 ld sp,wStackTop
 ld b,a
 ld a,1
 ldh [rSVBK],a
 ld a,$0a
 ld [$0000],a
 xor a
 ld [$3000],a
 ld c,0
 ld a,b
 cp $11
 jr nz,.dmg
 inc c
 ldh a,[rKEY1]        ; 倍速へ
 bit 7,a
 jr nz,.dmg
 ld a,$30
 ldh [rP1],a
 ld a,1
 ldh [rKEY1],a
 stop
.dmg ld a,c
 ldh [hCGB],a
 xor a
 ldh [rIF],a
 ldh [rNR52],a
.v ldh a,[rLY]
 cp 144
 jr nz,.v
 xor a
 ldh [rLCDC],a
 ld a,BANK(UiInit)
 ld [$2000],a
 jp UiInit
SECTION "homeui",ROM0
; 進行 1目盛り。B で中断
ProgInit::
 xor a
 ld [wProg],a
 ld [wProg+1],a
 ld [wBar],a
 ; inc = 65535/(5*T/2) を 1/... : 1回= 65535*4/(10T) (4回に1回加算)
 ldh a,[hT]
 ld l,a
 ldh a,[hT+1]
 ld h,a
 ld d,h
 ld e,l
 add hl,hl
 add hl,hl
 add hl,de            ; 5T
 srl h
 rr l                 ; 2.5T
 ld d,h
 ld e,l
 ld hl,65535
 call Div16
 ld a,l
 ld [wPInc],a
 ld a,h
 ld [wPInc+1],a
 xor a
 ld [wProg+2],a
 ret
Progress::
 ld hl,wProg+2
 inc [hl]
 ld a,[hl]
 and 3
 ret nz
 ld hl,wProg
 ld a,[wPInc]
 add [hl]
 ld [hl+],a
 ld a,[wPInc+1]
 adc [hl]
 ld [hl],a
 ; 80段階
 ld h,0
 ld l,a
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl            ; 16a
 add hl,hl            ; 32a
 ld d,h
 ld e,l
 add hl,hl
 add hl,hl            ; 128a
 add hl,de            ; 160a
.bar ld a,[wBar]
 cp h
 jr nc,.key
 inc a
 ld [wBar],a
 push hl
 call DrawBar
 pop hl
 jr .bar
.key ld a,$10
 ldh [rP1],a
 ldh a,[rP1]
 ldh a,[rP1]
 ldh a,[rP1]
 bit 1,a
 ret nz
 ldh a,[hSP]          ; Bで中断
 ld l,a
 ldh a,[hSP+1]
 ld h,a
 ld sp,hl
 ld a,BANK(UiInit)
 ld [$2000],a
 scf
 ret
; 棒グラフの先端 (A=1..160) UIバンクの表を使う
DrawBar: dec a
 ld b,a
 ld a,BANK(BarTile)
 ld [$2000],a
 ld a,b
 and 7
 add LOW(BarTile)
 ld l,a
 ld a,0
 adc HIGH(BarTile)
 ld h,a
 ld c,[hl]
 ld a,b
 srl a
 srl a
 srl a
 add LOW($9800+32*7)
 ld l,a
 ld h,HIGH($9800+32*7)
 call VWait
 ld [hl],a
 ei
 ret
VWait: di
 ldh a,[rSTAT]
 and 2
 jr z,.r
 ei
 nop
 jr VWait
.r ld a,c
 ret
DoSynth::
 ld [hSP],sp
 call Synth
 ld a,BANK(UiInit)
 ld [$2000],a
 or a
 ret                  ; CF=0
; ===== 再生: 2つのパルス音源の音量を直接DACとして使う =====
Play::
IF WAVE
; ===== 波形メモリ(CH3)と雑音(CH4)で鳴らす。声の周期の切れ目で設定を差し替える
 di
 ld a,$80
 ldh [rNR52],a
 ld a,$77
 ldh [rNR50],a
 ld a,$cc
 ldh [rNR51],a
 xor a
 ldh [$ff1a],a
 ldh [$ff1b],a
 ldh [$ff20],a
 ld a,$20
 ldh [$ff1c],a
 xor a
 ldh [hOut+2],a
 call MapBlk
 ld h,a
 ld l,0
 ld a,[wPcmT]
 ldh [hNT],a
 ld a,[wPcmT+1]
 ldh [hNT+1],a
 xor a
 ldh [rTMA],a
 ldh [rTIMA],a
 ldh [rIF],a
 ld b,a               ; B=タイマーの桁上がり
 ld d,a
 ld e,a               ; DE=次に差し替える時刻
 ld a,5
 ldh [rTAC],a
.wf ld a,l
 or 22
 ld l,a
 ld c,[hl]            ; C=更新フラグ
 and $e0
 ld l,a
 call WaitT
 bit 0,c
 jr z,.nw
 xor a
 ldh [$ff1a],a
FOR I,16
 ld a,[hl+]
 ldh [$ff30+I],a
ENDR
 ld a,$80
 ldh [$ff1a],a
 jr .fq
.nw ld a,l
 add 16
 ld l,a
.fq ld a,[hl+]
 ldh [$ff1d],a
 ld a,[hl+]
 ldh [$ff1e],a
 push bc
 ld a,[hl+]
 ld c,a
 ld a,[hl+]
 ld b,a
 ldh a,[hCGB]         ; 倍速中はタイマーも2倍
 or a
 jr z,.sp
 sla c
 rl b
.sp ld a,e
 add c
 ld e,a
 ld a,d
 adc b
 ld d,a
 pop bc
 bit 1,c
 jr z,.nn
 ld a,[hl+]
 ldh [$ff21],a
 ld a,[hl+]
 ldh [$ff22],a
 ld a,$80
 ldh [$ff23],a
.nn ld a,l
 and $e0
 add 32
 ld l,a
 jr nz,.nb2
 inc h
 ld a,h
 and $0f
 jr nz,.nb2
 ldh a,[hOut+2]
 inc a
 ldh [hOut+2],a
 call MapBlk
 ld h,a
 ld l,0
.nb2 ld a,$10
 ldh [rP1],a
 ldh a,[rP1]
 ldh a,[rP1]
 bit 1,a
 jr z,.wstop
 ldh a,[hNT]
 sub 1
 ldh [hNT],a
 ldh a,[hNT+1]
 sbc 0
 ldh [hNT+1],a
 ld a,[hNT]
 ld c,a
 ldh a,[hNT+1]
 or c
 jp nz,.wf
 call WaitT
.wstop jp PlayEnd
; 時刻 DE まで待つ (B:TIMA)
WaitT: ldh a,[rIF]
 and 4
 jr z,.n
 xor a
 ldh [rIF],a
 inc b
.n ldh a,[rTIMA]
 sub e
 ld a,b
 sbc d
 bit 7,a
 jr nz,WaitT
 ret
ENDC
 ld a,$80
 ldh [rNR52],a
 ld a,$77
 ldh [rNR50],a
 ld a,$33
 ldh [rNR51],a
 xor a
 ldh [rNR10],a
 ldh [rNR13],a
 ldh [rNR23],a
 ld a,$c0
 ldh [rNR11],a
 ldh [rNR21],a
 ld a,$88
 ldh [rNR12],a
 ld a,$78
 ldh [rNR22],a
 ld a,$80
 ldh [rNR14],a
 ldh [rNR24],a
 ; デューティ位相が 1 段進んで High になるまで約3000サイクル待つ
 ld bc,3000/7
 ldh a,[hCGB]
 or a
 jr z,.w
 ld bc,6000/7
.w dec bc
 ld a,b
 or c
 jr nz,.w
 di
 ldh a,[hCGB]
 or a
 ld a,-32
 jr z,.t
 ld a,-64
.t ldh [rTMA],a
 ldh [rTIMA],a
 ld a,5
 ldh [rTAC],a
 ld a,4
 ldh [rIE],a
 xor a
 ldh [hOut+2],a
 call MapBlk
 ld h,a
 ld l,0
 ld a,[wPcmT]
 ld e,a
 ld a,[wPcmT+1]
 ld d,a
.frame ld b,88
.s ld a,[hl+]
 ld c,a
 and $f0
 or 8
 halt
 nop
 ldh [rNR12],a
 ld a,$80
 ldh [rNR14],a
 ld a,c
 swap a
 and $f0
 or 8
 ldh [rNR22],a
 ld a,$80
 ldh [rNR24],a
 xor a
 ldh [rIF],a
 ld a,l
 or a
 jr nz,.nb
 ld a,h
 and $0f
 jr nz,.nb
 ldh a,[hOut+2]
 inc a
 ldh [hOut+2],a
 call MapBlk
 ld h,a
 ld l,0
.nb dec b
 jr nz,.s
 ld a,$10
 ldh [rP1],a
 ldh a,[rP1]
 ldh a,[rP1]
 bit 1,a
 jr z,.stop
 dec de
 ld a,d
 or e
 jr nz,.frame
.stop
PlayEnd: xor a
 ldh [rTAC],a
 ldh [rNR52],a
 ldh [rIF],a
 ld a,1
 ldh [rIE],a
 ei
 ret

SECTION "ui",ROMX,BANK[B_UI]
UiInit::
 ld hl,$8000
 ld bc,$2000
 call Clear
 ld hl,$c000
 ld bc,$05c0          ; スタックの使用中部分を避ける
 call Clear
 ld hl,$c600
 ld bc,$1a00
 call Clear
 ld hl,$ff80
 ld b,$7e
 ldh a,[hCGB]
 ld c,a
 xor a
.h ld [hl+],a
 dec b
 jr nz,.h
 ld a,c
 ldh [hCGB],a
 ld hl,$8010          ; 字形 (タイル0は空白)
 ld de,Font
 ld bc,FONTN*8
.fl ld a,[de]
 inc de
 ld [hl+],a
 ld [hl+],a
 dec bc
 ld a,b
 or c
 jr nz,.fl
 ; 一覧 5段 : 行9,11,.. 列1,3,..
 ld hl,$9800+32*9+1
 ld de,Grid
 ld c,5
.gr ld b,10
.gc ld a,[de]
 inc de
 push hl
 call TokToTile
 pop hl
 ld [hl+],a
 inc hl
 dec b
 jr nz,.gc
 push de
 ld de,64-20
 add hl,de
 pop de
 dec c
 jr nz,.gr
 ; 初期文
 ld de,InitText
 ld hl,wText
 ld c,0
.it ld a,[de]
 cp 255
 jr z,.id
 ld [hl+],a
 inc de
 inc c
 jr .it
.id ld a,c
 ld [wTextLen],a
 ld a,1
 ld [wDirty],a
 ld a,%11100100
 ldh [rBGP],a
 ldh a,[hCGB]
 or a
 jr z,.np
 ld a,$80
 ldh [rBCPS],a
 ld hl,Pal
 ld b,8
.pl ld a,[hl+]
 ldh [rBCPD],a
 dec b
 jr nz,.pl
.np xor a
 ldh [rSCY],a
 ldh [rSCX],a
 call DrawText
 di
 ld a,LA
 ldh [rLCDC],a
 xor a
 ldh [rIF],a
 ld a,1
 ldh [rIE],a
 ei
 call RamSize
 ld de,MsgRam
 jr c,.hang
 ld de,MsgEdit
 call Msg
 call CurPtr
 ld a,TCUR
 call Put
 jr Loop
.hang call Msg
.h2 halt
 nop
 jr .h2
; ---- 入力ループ
Loop:
 halt
 nop
 ldh a,[rLY]
 cp 144
 jr c,Loop
 call Keys
 ld a,[wKeys]
 or a
 jr z,Loop
 ld b,a
 bit 0,b
 jr z,.k1
 ld a,[wTextLen]
 cp MAXT
 jr nc,Loop
 ld l,a
 inc a
 ld [wTextLen],a
 ld a,l
 add LOW(wText)
 ld l,a
 ld h,HIGH(wText)
 push hl
 ld a,[wCurY]
 ld c,a
 add a
 add a
 add c
 add a
 ld c,a
 ld a,[wCurX]
 add c
 call GridCode
 pop hl
 ld [hl],a
.chg ld a,1
 ld [wDirty],a
 call DrawText
 jr Loop
.k1 bit 1,b
 jr z,.k2
 ld a,[wTextLen]
 or a
 jr z,Loop
 dec a
 ld [wTextLen],a
 jr .chg
.k2 bit 2,b
 jr z,.k3
 ld a,[wTextLen]
 or a
 jr z,Loop
 add LOW(wText)-1
 ld l,a
 ld h,HIGH(wText)
 push hl
 ld l,[hl]
 ld h,0
 ld de,ModT
 add hl,de
 ld a,[hl]
 pop hl
 ld [hl],a
 jr .chg
.k3 bit 3,b
 jp nz,Speak
 push bc
 call CurPtr
 xor a
 call Put
 pop bc
 ld hl,wCurX
 bit 4,b
 jr z,.d1
 inc [hl]
 ld a,[hl]
 cp 10
 jr c,.d1
 ld [hl],0
.d1 bit 5,b
 jr z,.d2
 dec [hl]
 bit 7,[hl]
 jr z,.d2
 ld [hl],9
.d2 inc hl
 bit 6,b
 jr z,.d3
 dec [hl]
 bit 7,[hl]
 jr z,.d3
 ld [hl],4
.d3 bit 7,b
 jr z,.d4
 inc [hl]
 ld a,[hl]
 cp 5
 jr c,.d4
 ld [hl],0
.d4 call CurPtr
 ld a,TCUR
 call Put
 jp Loop
; 使えるメモリを調べてブロック表を作り、上限フレーム数を決める。CF=1: 足りない
RamSize: call CartBanks       ; B=8KBバンク数
 ld hl,wMap
 ld a,b
 add a
 ld b,a               ; ブロック数
 ld c,0
.c ld a,c
 cp b
 jr z,.cw
 ld [hl+],a
 inc c
 jr .c
.cw ldh a,[hCGB]
 or a
 jr z,.t
 ld a,b
 cp 16                ; 64KBあれば十分
 jr nc,.t
 ld a,$82             ; 本体WRAM バンク2-7
.w ld [hl+],a
 inc b
 inc a
 cp $88
 jr nz,.w
.t ld a,b
 ld [wNBlk],a
 ld hl,Limits
.l ld a,[hl+]
 or a
 scf
 ret z
 cp b
 jr z,.hit
 jr c,.hit            ; 表の値 <= ブロック数
 inc hl
 inc hl
 inc hl
 inc hl
 jr .l
.hit ld de,wTMax
 ld b,4               ; wTMax, wFO
.m ld a,[hl+]
 ld [de],a
 inc de
 ld a,b
 cp 3
 jr nz,.m1
 ld de,wFO
.m1 dec b
 jr nz,.m
 or a
 ret
; ブロック数, 上限フレームT, 復号フレームの開始位置 (88T <= 4096n, 開始+T <= 64n)
Limits:
IF WAVE               ; 1コマ32バイトなので先に音素84個ぶんを空けるだけでよい
 db 16
 dw 940,84
 db 14
 dw 812,84
 db 8
 dw 428,84
 db 6
 dw 300,84
 db 0
ENDC
 db 16
 dw 736,288
 db 14
 dw 651,245
 db 8
 dw 371,141
 db 6
 dw 279,105
 db 0
; B=実際に使えるカートリッジRAMの8KBバンク数 (16,8,4,1,0)
; 大きい番号から書くので、折り返しがあると大きいバンクは小さい番号で上書きされる
CartBanks: ld hl,$a000
 ld b,15
.w ld a,b
 ld [$4000],a
 xor $5a
 ld [hl],a
 dec b
 bit 7,b
 jr z,.w
 xor a                ; 8KBそろっているか、つながっているか
 ld [$4000],a
 ld a,$c3
 ld [$a800],a
 cpl
 ld [$b000],a
 ld a,[$a800]
 cp $c3
 ld b,0
 ret nz
 ld a,[$b000]
 cp $3c
 ret nz
 ld b,15
 call .all
 ld b,16
 ret z
 ld b,7
 call .all
 ld b,8
 ret z
 ld b,3
 call .all
 ld b,4
 ret z
 ld b,0
 call .all
 ld b,1
 ret z
 dec b
 ret
.all ld a,b           ; バンク0..B が全部別物なら Z
 ld [$4000],a
 xor $5a
 cp [hl]
 ret nz
 dec b
 bit 7,b
 jr z,.all
 xor a
 ret
Speak:
 ld a,[wDirty]
 or a
 jr z,.play
 ld de,MsgSyn
 call Msg
 ld a,1
 ld [wState],a
 call DoSynth
 jr c,.cancel
 ldh a,[hLen]
 or a
 jr z,.err
 xor a
 ld [wDirty],a
.play ld de,MsgPlay
 ld a,[wTrunc]
 or a
 jr z,.pm
 ld de,MsgCut
.pm call Msg
 ld a,2
 ld [wState],a
 call Play
 xor a
 ld [wState],a
.back ld de,MsgEdit
 call Msg
 jp Loop
.err xor a
 ld [wState],a
 ld de,MsgErr
 call Msg
 jp Loop
.cancel xor a
 ld [wState],a
 jr .back
Pal: dw $6fbd,$4e73,$294a,$1042
GridCode: ld e,a
 ld d,0
 ld hl,Grid
 add hl,de
 ld a,[hl]
 ret
TokToTile:           ; A=文字コード -> A=タイル (HL破壊)
 add LOW(TokTile)
 ld l,a
 ld a,0
 adc HIGH(TokTile)
 ld h,a
 ld a,[hl]
 ret
CurPtr: ld a,[wCurY]  ; カーソルのマップ位置
 ld l,a
 ld h,0
REPT 6
 add hl,hl
ENDR
 ld a,[wCurX]
 add a
 ld e,a
 ld d,0
 add hl,de
 ld de,$9800+32*9
 add hl,de
 ret
Put: ld c,a
 call VWait
 ld [hl+],a
 ei
 ret
Msg: ld hl,$9800+32*6  ; 2行
 call .row
 ld hl,$9800+32*7
.row ld b,20
.l ld a,[de]
 inc de
 call Put
 dec b
 jr nz,.l
 ret
DrawText:
 ld b,0
.l ld a,[wTextLen]
 cp b
 ld a,0
 jr z,.sp
 jr c,.sp
 ld a,b
 add LOW(wText)
 ld l,a
 ld h,HIGH(wText)
 ld a,[hl]
 call TokToTile
.sp ld c,a
 ld hl,$9800+32
 ld a,b
 cp 20
 jr c,.r1
 ld hl,$9800+32*3-20
.r1 add l
 ld l,a
 call VWait
 ld [hl],a
 ei
 inc b
 ld a,b
 cp MAXT
 jr nz,.l
 ret
Keys: ld a,$20
 ldh [rP1],a
 ldh a,[rP1]
 ldh a,[rP1]
 cpl
 and $0f
 swap a
 ld b,a
 ld a,$10
 ldh [rP1],a
REPT 6
 ldh a,[rP1]
ENDR
 cpl
 and $0f
 or b
 ld b,a
 ld a,$30
 ldh [rP1],a
 ld a,[wPrev]
 cp b
 ld a,b
 ld [wPrev],a
 jr z,.same
 push af
 ld a,18
 ld [wRep],a
 pop af
 ld [wKeys],a
 ret
.same and $f2          ; 十字とBはリピート
 jr z,.no
 ld a,[wRep]
 dec a
 ld [wRep],a
 jr nz,.no
 ld a,5
 ld [wRep],a
 ld a,b
 and $f2
 ld [wKeys],a
 ret
.no xor a
 ld [wKeys],a
 ret
