INCLUDE "defs.inc"
MACRO BANKSW
 ld a,\1
 ld [$2000],a
ENDM
MACRO FAR
 BANKSW BANK(\1)
 call \1
ENDM
SECTION "home",ROM0[$0200]
; BC = D*E (符号なし)  A,HL破壊
Mul8::
 ld a,d
 add e
 ld l,a
 ld a,0
 adc SQP
 ld h,a
 ld c,[hl]
 inc h
 inc h
 ld b,[hl]
 ld a,d
 sub e
 jr nc,.p
 cpl
 inc a
.p ld l,a
 ld h,SQP
 ld a,c
 sub [hl]
 ld c,a
 inc h
 inc h
 ld a,b
 sbc [hl]
 ld b,a
 ret
; C:H:L = HL(符号なし16) * A
Mul16::
 ld e,a
 ld d,l
 ld a,h
 or a
 jr nz,.full
 call Mul8
 ld h,b
 ld l,c
 ld c,0
 ret
.full
 push hl
 call Mul8
 pop hl
 ld d,h
 push bc
 call Mul8
 pop hl
 ld a,h
 add c
 ld h,a
 ld a,b
 adc 0
 ld c,a
 ret
; HL=積和 A=係数 -> A = sat8(sign*((|HL|*A+rnd)>>k))
MACRO SCALECT ; k
 ld b,a
 ld a,h
 ldh [hSign],a
 bit 7,h
 jr z,.p\@
 xor a
 sub l
 ld l,a
 sbc a
 sub h
 ld h,a
.p\@ ld a,b
 call Mul16
IF \1==10
 inc h
 inc h
 ld a,h
 cp 2
 jr nc,.nc\@
 inc c
.nc\@ srl c
 rr h
 srl c
 rr h
ELSE
 ld a,l
 add 128
 jr nc,.nc\@
 inc h
 jr nz,.nc\@
 inc c
.nc\@
ENDC
 ld a,c
 or a
 jr nz,.sat\@
 ld a,h
 cp 128
 jr c,.ok\@
.sat\@ ld a,127
.ok\@ ld b,a
 ldh a,[hSign]
 add a
 ld a,b
 ret nc
 cpl
 inc a
 ret
ENDM
ScaleCt8:: SCALECT 8
; ---- 作業用メモリ。カートリッジRAMとカラーの本体WRAM(バンク2-7)を4KBブロックの列として扱う
;  音素フレーム: 先頭から / 復号フレーム: wFO番目から / 音声: 先頭から (1フレーム88バイト)
;  フレームt(64バイト)を読んだ後に音声 88(t+1) バイト目までを書く。88T <= 64(wFO+T) なら未読分を壊さない
; A=ブロック -> 切り替えて A=先頭アドレスの上位 (HL破壊)
MapBlk::
 add LOW(wMap)
 ld l,a
 ld h,HIGH(wMap)
 ld a,[hl]
 bit 7,a
 jr nz,.w
 srl a
 ld [$4000],a
 ld a,$a0
 ret nc
 ld a,$b0
 ret
.w and 7
 ldh [rSVBK],a
 ld a,$d0
 ret
; DE=フレーム番号 -> HL=アドレス (ブロック切替) hFPにも保存
FramePtr::
 ld hl,hFO
 ld a,e
 add [hl]
 ld e,a
 inc hl
 ld a,d
 adc [hl]
 ld d,a
 ld a,e
 add a
 rl d
 add a
 rl d                ; D=ブロック
 ld a,d
 call MapBlk
 ld h,a
 ld a,e
 and $3f
 srl a
 srl a
 or h
 ld h,a
 ld a,e
 rrca
 rrca
 and $c0
 ld l,a
 ldh [hFP],a
 ld a,h
 ldh [hFP+1],a
 ret
SetEnc: xor a
 ldh [hFO],a
 ldh [hFO+1],a
 ret
SetDec: ld a,[wFO]
 ldh [hFO],a
 ld a,[wFO+1]
 ldh [hFO+1],a
 ret
; hFP のフレームに hM*32 を書く
StoreRn::
 ldh a,[hFP]
 ld l,a
 ldh a,[hFP+1]
 ld h,a
 ld de,hM
 ld b,ND
.l ld a,[de]
 inc e
 ld c,a
 swap a
 rlca
 and $e0
 ld [hl+],a
 sra c
 sra c
 sra c
 ld a,c
 ld [hl+],a
 dec b
 jr nz,.l
 ret
; hR番目のフレームを正規化してリングへ
NormOne:
 ldh a,[hR]
 ld e,a
 ldh a,[hR+1]
 ld d,a
 ldh a,[hT]
 ld c,a
 ldh a,[hT+1]
 ld b,a
 ld a,e
 sub c
 ld a,d
 sbc b
 jp nc,.zero
 call FramePtr
 FAR NormFrame
 ldh a,[hLay]
 ld hl,hLix
 add [hl]
 ld b,a
IF SMALL
 call .ptr
 ld a,BANK(RtJump)
 ld [$2000],a
 ldh a,[hLay]
 ld e,a
 ldh a,[hLix]
 add e
 add a
 add LOW(RtJump)
 ld e,a
 ld a,0
 adc HIGH(RtJump)
 ld d,a
 push hl
 ld h,d
 ld l,e
 ld a,[hl+]
 ld d,[hl]
 ld e,a
 pop hl
 call .jp
 jr .inc
.jp push de
 ret
ELSE
 srl a
 add B_RT
 ld [$2000],a
 ld d,$40
 bit 0,b
 jr z,.e
 ld d,$40+ND
.e call .ptr
FOR I,ND
 ldh a,[hM+I]
 ld e,a
 ld a,[de]
 ld [hl],a
 inc d
 add hl,bc
ENDR
 jr .inc
ENDC
.zero call .ptr
 ld e,ND
.z ld [hl],0
 add hl,bc
 dec e
 jr nz,.z
.inc ldh a,[hR]
 inc a
 ldh [hR],a
 ret nz
 ldh a,[hR+1]
 inc a
 ldh [hR+1],a
 ret
.ptr ldh a,[hR]
 and 31
 ld l,a
 ld h,HIGH(wRing)
 ld bc,32
 ret
; ConvNeXt を hNL 層, 全フレームに
RunStack::
 ldh a,[hEnc]
 or a
 jr z,.nf
 ld de,EncF2
 ld hl,wF2
 ld b,ND
.f ld a,[de]
 inc de
 ld [hl+],a
 inc l
 dec b
 jr nz,.f
.nf
 xor a
 ldh [hLix],a
.layer
 ldh a,[hLix]
.m3 cp 3
 jr c,.m
 sub 3
 jr .m3
.m ld b,1
 or a
 jr z,.dd
.dl sla b
 dec a
 jr nz,.dl
.dd ld a,b
 ldh [hDil],a
 add a
 ld c,a
IF EK==5
 ldh a,[hEnc]
 or a
 ld a,c
 jr nz,.lk
ELSE
 ld a,c
ENDC
 add b
.lk ldh [hLook],a
 ld hl,wRing
 ld bc,768
 call Clear
 xor a
 ldh [hR],a
 ldh [hR+1],a
 ldh [hTt],a
 ldh [hTt+1],a
.frame
.nl ldh a,[hTt]      ; hR <= hTt+hLook の間 正規化
 ld hl,hLook
 add [hl]
 ld c,a
 ldh a,[hTt+1]
 adc 0
 ld b,a
 ld hl,hR
 ld a,c
 sub [hl]
 inc hl
 ld a,b
 sbc [hl]
 jr c,.nd
 call NormOne
 jr .nl
.nd
 ldh a,[hDil]
 ld c,a
 ldh a,[hLook]
 ld b,a
 ldh a,[hTt]
 sub b
 ld hl,hTap
 ld b,7
.tp ld d,a
 and 31
 ld [hl+],a
 ld a,d
 add c
 dec b
 jr nz,.tp
 ldh a,[hEnc]
 or a
 jp nz,.enc
 FAR DecConv
 ld hl,wAcc
 xor a
REPT 48
 ld [hl+],a
ENDR
 ld hl,wAcc2
REPT ND
 ld [hl+],a
ENDR
 FAR DecW1
 call DecW2
 ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 call FramePtr
 ld d,h
 ld e,l
 FAR DecRes0
IF !SMALL
 FAR DecRes1
 FAR DecRes2
ENDC
 call Progress
 jr .res2
.enc
 FAR EncConv
 call InitAcc
 call EncW1
 call Relu
 call EncW2
.res
 call Residual
.res2 ld hl,hTt
 inc [hl]
 jr nz,.ni
 inc hl
 inc [hl]
.ni ldh a,[hTt]
 ld hl,hT
 cp [hl]
 jp nz,.frame
 ldh a,[hTt+1]
 inc hl
 cp [hl]
 jp nz,.frame
 ld hl,hLix
 inc [hl]
 ld a,[hl]
 ld hl,hNL
 cp [hl]
 jp nz,.layer
 ret
Clear::             ; HL, BC
 xor a
 inc b
 inc c
 jr .s
.l ld [hl+],a
.s dec c
 jr nz,.l
 dec b
 jr nz,.l
 ret
InitAcc:
 ld hl,wAcc
 ld c,4
 xor a
REPT 48
 ld [hl],c
 inc l
 ld [hl+],a
ENDR
 ld hl,wAcc2
REPT 2*ND
 ld [hl+],a
ENDR
 ret
; wAcc[48] -> wA = clamp(x>>3,0,254)
Relu:
 ld hl,wAcc
 ld de,wA
 ld b,48
.l ld a,[hl+]
 ld c,a
 ld a,[hl+]
 bit 7,a
 jr nz,.neg
 cp 8
 jr nc,.sat
 srl a
 rr c
 srl a
 rr c
 srl a
 rr c
 ld a,c
 cp 255
 jr nz,.st
.sat ld a,254
.st ld [de],a
 inc e
 dec b
 jr nz,.l
 ret
.neg xor a
 jr .st
; h[t][d] += sign*((|acc2|*f2+16)>>5)
Residual:
 ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 call FramePtr
 xor a
 ldh [hI],a
.l ldh a,[hI]
 ld c,a
 add LOW(wAcc2)
 ld l,a
 ld h,HIGH(wAcc2)
 ld a,[hl+]
 ld h,[hl]
 ld l,a
 or h
 jr z,.next
 ld a,h
 ldh [hSign],a
 bit 7,a
 jr z,.p
 xor a
 sub l
 ld l,a
 sbc a
 sub h
 ld h,a
.p ld a,c
 add LOW(wF2)
 ld c,a
 ld b,HIGH(wF2)
 ld a,[bc]
 call Mul16
 ld de,16
 add hl,de
 jr nc,.nc
 inc c
.nc add hl,hl
 rl c
 add hl,hl
 rl c
 add hl,hl
 rl c
 ld e,h
 ld d,c        ; DE=量
 ldh a,[hI]
 ld hl,hFP
 add [hl]
 inc hl
 ld h,[hl]
 ld l,a
 ldh a,[hSign]
 bit 7,a
 jr nz,.sub
 ld a,[hl]
 add e
 ld [hl+],a
 ld a,[hl]
 adc d
 ld [hl],a
 jr .next
.sub ld a,[hl]
 sub e
 ld [hl+],a
 ld a,[hl]
 sbc d
 ld [hl],a
.next ldh a,[hI]
 add 2
 ldh [hI],a
 cp 2*ND
 jr nz,.l
 ret
; A=段番号 : hM[i] = RN[段][m]
RnLookup:: ld b,B_RN
IF RNN>63
 cp 63
 jr c,.b
 sub 63
 inc b
ENDC
.b add $40
 ld h,a
 ld a,b
 ld [$2000],a
FOR I,ND
 ldh a,[hM+I]
 ld l,a
 ld a,[hl]
 ldh [hM+I],a
ENDR
 ret
; HL = HL/DE, BC=余り
Div16::
 ld bc,0
 ld a,16
.l ldh [hDi],a
 add hl,hl
 rl c
 rl b
 ld a,c
 sub e
 ld a,b
 sbc d
 jr c,.n
 ld b,a
 ld a,c
 sub e
 ld c,a
 inc l
.n ldh a,[hDi]
 dec a
 jr nz,.l
 ret
CopyFv::             ; hI番の韻律特徴 -> hX+ND
 ld a,1
 ldh [rSVBK],a
 ldh a,[hI]
 swap a
 ld l,a
 and $0f
 add HIGH(wFv)
 ld h,a
 ld a,l
 and $f0
 ld l,a
 ASSERT LOW(wFv)==0
 ld de,hX+ND
 ld b,16
.l ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.l
 ret
IFrame: ldh a,[hI]
 ld e,a
 ld d,0
 jp FramePtr
; ===== 全体 =====
Synth::
 FAR Frontend
 ldh a,[hLen]
 or a
 ret z
 ; エンコーダ入力
 call SetEnc
 xor a
 ldh [hI],a
 ld [wTrunc],a
.ei call CopyFv
 FAR EncIn
 call IFrame
 ld de,wAcc2
 ld b,2*ND
.c ld a,[de]
 inc e
 ld [hl+],a
 dec b
 jr nz,.c
 call NormCur
 call StoreRn
 ld hl,hI
 inc [hl]
 ld a,[hl]
 ld hl,hLen
 cp [hl]
 jr nz,.ei
 ldh a,[hLen]
 ldh [hT],a
 xor a
 ldh [hT+1],a
 ldh [hLay],a
 inc a
 ldh [hEnc],a
 ld a,4
 ldh [hNL],a
 call RunStack
 ; 継続長と展開
 ld hl,wMac
 ld bc,1024
 call Clear
 xor a
 ldh [hNT],a
 ldh [hNT+1],a
 ldh [hI],a
.ex call SetEnc
 call IFrame
 call NormCur
 ld hl,hM
 ld de,hX
 ld b,ND
.cx ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.cx
 call CopyFv
 FAR PhDur
 ldh a,[hDi]
 or a
 call nz,Expand
 ld hl,hI
 inc [hl]
 ld a,[hl]
 ld hl,hLen
 cp [hl]
 jr nz,.ex
 ; デコーダ
 ldh a,[hNT]
 ldh [hT],a
 ldh a,[hNT+1]
 ldh [hT+1],a
 call ProgInit
 call SetDec
 xor a
 ldh [hEnc],a
 ld a,4
 ldh [hLay],a
 ld a,8
 ldh [hNL],a
 call RunStack
 call SmoothF0
 ; ボコーダ
 FAR VocInit
 xor a
 ldh [hTt],a
 ldh [hTt+1],a
.vo
IF COART
 call IdWin
ENDC
 ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 call FramePtr
IF PRIOR
 ld a,l
 or 62
 ld l,a
 ld a,[hl]
 ldh [hId],a
ENDC
 call NormCur
 call HoldChk
 jr c,.reuse
 ld hl,hM
 ld de,hX
 ld b,ND
.cy ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.cy
IF PRIOR && !COART     ; 音素ごとの下地
 BANKSW BANK(OutBP)
 ldh a,[hId]
 add a
 ld l,a
 ld h,HIGH(OutBP)
 ld a,[hl+]
 ld h,[hl]
 ld l,a
ELSE
 BANKSW BANK(OutM1)
 ld hl,OutB
ENDC
 ld de,wAcc
 ld b,154
.cb ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.cb
IF COART
 FAR Blend
ENDC
 FAR OutM1
 FAR OutM2
 BANKSW BANK(VocF0)
 call VocF0
 call VocSpec
 jr .ola
.reuse FAR VocF0
IF WAVE
.ola call VocWave
 FAR WavOut
ELSE
.ola call VocHarm
 FAR VocMix
ENDC
 call Progress
 call Progress
 ld hl,hTt
 inc [hl]
 jr nz,.n2
 inc hl
 inc [hl]
.n2 ldh a,[hTt]
 ld hl,hT
 cp [hl]
 jp nz,.vo
 ldh a,[hTt+1]
 inc hl
 cp [hl]
 jp nz,.vo
 ldh a,[hT]
 ld [wPcmT],a
 ldh a,[hT+1]
 ld [wPcmT+1],a
 ret
IF COART
; 前後2コマの音素番号 wIdw を1コマ進める。端は端の音素で埋める
IdWin: ldh a,[hTt]
 ld hl,hTt+1
 or [hl]
 jr nz,.next
 ld de,0
 call .get
 ld hl,wIdw+1
 ld [hl+],a
 ld [hl+],a
 ld [hl+],a           ; 先頭のコマでは、このあと1つ詰めると [0,0,0,1,2] になる
 ld de,1
 call .clip
 ld [wIdw+4],a
.next ld hl,wIdw+1
 ld de,wIdw
 ld b,4
.s ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.s
 ldh a,[hTt]
 add 2
 ld e,a
 ldh a,[hTt+1]
 adc 0
 ld d,a
 call .clip
 ld [wIdw+4],a
 ret
.clip ld hl,hT         ; DE を最後のコマまでに抑えて読む
 ld a,e
 sub [hl]
 inc hl
 ld a,d
 sbc [hl]
 jr c,.get
 ldh a,[hT]
 ld e,a
 ldh a,[hT+1]
 ld d,a
 dec de
.get call FramePtr
 ld a,l
 or 62
 ld l,a
 ld a,[hl]
 ret
ENDC
; 前に計算したコマからの変化が小さければ CF=1 (使い回す)。計算するときは wLast を更新
HoldChk: ldh a,[hHold]
 or a
 jr z,.new
IF PRIOR
 ldh a,[hId]
 ld hl,wLastId
 cp [hl]
 jr nz,.new
ENDC
 ld hl,wLast
 ld de,hM
 ld bc,ND             ; B=差の合計
.l ld a,[hl+]
 push bc
 xor $80
 ld b,a
 ld a,[de]
 inc e
 xor $80
 sub b
 pop bc
 jr nc,.p
 cpl
 inc a
.p add b
 jr c,.new
 cp HOLDD+1
 jr nc,.new
 ld b,a
 dec c
 jr nz,.l
 ld hl,hHold
 dec [hl]
 scf
 ret
.new ld a,HOLDN
 ldh [hHold],a
IF PRIOR
 ldh a,[hId]
 ld [wLastId],a
ENDC
 ld hl,hM
 ld de,wLast
 ld b,ND
.c ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.c
 or a
 ret
NormCur: ldh a,[hFP]
 ld l,a
 ldh a,[hFP+1]
 ld h,a
 FAR NormFrame
 ret
; HL += A*2*ND (表の1行)
AddRow::
IF ND==16
 push hl
 ld l,a
 ld h,0
REPT 5
 add hl,hl
ENDR
 pop de
 add hl,de
 ret
ELIF ND==12
 push hl
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl     ; 8
 ld d,h
 ld e,l
 add hl,hl     ; 16
 add hl,de     ; 24
 pop de
 add hl,de
 ret
ELSE
 ASSERT ND==22
 ld c,a
 ld b,0
 push hl
 ld h,b
 ld l,c
 add hl,hl
 add hl,hl     ; 4
 push hl
 ld d,h
 ld e,l
 add hl,hl     ; 8
 push hl
 add hl,hl
 add hl,hl     ; 32
 add hl,de     ; 36
 pop de
 add hl,de     ; 44
 pop de
 pop de
 add hl,de
 ret
ENDC
Expand:
 call SetDec
 ; st = hM*64 + St0T[di]
 BANKSW BANK(St0T)
 ld hl,St0T
 ldh a,[hDi]
 call AddRow
 ld c,LOW(hM)
 ld de,wSt
.s ldh a,[c]
 ld b,a        ; b*64: lo=(a<<6), hi=a>>2
 rrca
 rrca
 and $c0
 add [hl]
 inc hl
 ld [de],a
 inc e
 push af
 ld a,b
 sra a
 sra a
 ld b,a
 pop af
 ld a,b
 adc [hl]
 inc hl
 ld [de],a
 inc e
 inc c
 ld a,c
 cp LOW(hM)+ND
 jr nz,.s
 BANKSW BANK(DlT)
 ld hl,DlT
 ldh a,[hDi]
 call AddRow
 ld de,wDl
 ld b,2*ND
.d ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.d
 ldh a,[hDi]
 ld l,a
 ld h,0
 add hl,hl
 ld de,StepT
 add hl,de
 ld a,[hl+]
 ldh [hStep],a
 ld c,a
 ld a,[hl]
 ldh [hStep+1],a
 srl a
 rr c
 ldh [hR16+1],a
 ld a,c
 ldh [hR16],a
 xor a
 ldh [hOff],a
.f ld hl,wTMax
 ldh a,[hNT]
 cp [hl]
 jr nz,.go
 inc hl
 ldh a,[hNT+1]
 cp [hl]
 jr nz,.go
 ld a,1
 ld [wTrunc],a
 ret
.go ldh a,[hNT]
 ld e,a
 ldh a,[hNT+1]
 ld d,a
 call FramePtr
IF PRIOR
 ld a,l
 or 62
 ld l,a
 ldh a,[hId]
 ld [hl],a            ; フレームの空きに音素番号を残す
ENDC
 ; e=min(off,di-1-off,8)
 ldh a,[hOff]
 ld b,a
 ldh a,[hDi]
 dec a
 sub b
 cp b
 jr c,.e1
 ld a,b
.e1 cp 8
 jr c,.e2
 ld a,8
.e2 ld hl,PosE
 call AddRow
 ; frame = st + PosE
 ldh a,[hFP]
 ld c,a
 ldh a,[hFP+1]
 ld b,a
 ld de,wSt
REPT ND
 ld a,[de]
 add [hl]
 ld [bc],a
 inc hl
 inc e
 inc c
 ld a,[de]
 adc [hl]
 ld [bc],a
 inc hl
 inc e
 inc c
ENDR
 ld hl,wDl
 ld de,wSt
REPT ND
 ld a,[de]
 add [hl]
 ld [de],a
 inc hl
 inc e
 ld a,[de]
 adc [hl]
 ld [de],a
 inc hl
 inc e
ENDR
 call NormCur
 call StoreRn
 BANKSW BANK(BzMac)
 call BzMac
 BANKSW BANK(DlT)
 ldh a,[hStep]
 ld c,a
 ldh a,[hR16]
 add c
 ldh [hR16],a
 ldh a,[hStep+1]
 ld c,a
 ldh a,[hR16+1]
 adc c
 ldh [hR16+1],a
 ld hl,hNT
 inc [hl]
 jr nz,.n
 inc hl
 inc [hl]
.n ld hl,hOff
 inc [hl]
 ld a,[hl]
 ld hl,hDi
 cp [hl]
 jp nz,.f
 ret
; wMac[t] = ((Σ SM*mac[t..t+10])>>2)*15>>8
SmoothF0:
 ld hl,wMac
.t push hl
 ld de,0
 ld bc,SmQ
.k push bc
 ld a,[bc]
 dec a
 add a
 add MULP
 ld b,a
 ld a,[hl+]
 ld c,a
 ld a,[bc]
 add e
 ld e,a
 inc b
 ld a,[bc]
 adc d
 ld d,a
 pop bc
 inc bc
 ld a,c
 cp LOW(SmQ+11)
 jr nz,.k
 sra d
 rr e
 sra d
 rr e
 ld h,d
 ld l,e
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,l
 sub e
 ld a,h
 sbc d
 pop hl
 ld [hl+],a
 ld a,l
 ld e,a
 ld a,h
 sub HIGH(wMac)
 ld d,a
 ldh a,[hT]
 cp e
 jr nz,.t
 ldh a,[hT+1]
 cp d
 jr nz,.t
 ret

SECTION "normcode",ROMX,BANK[B_TAB]
; HL=フレーム(16bit x22) -> hM = 正規化 int8 (1.0=27)
NormFrame::
 push hl
 ld bc,0
 ld d,ND
.o ld a,[hl+]
 ld e,a
 ld a,[hl+]
 bit 7,a
 jr z,.op
 cpl
 or c
 ld c,a
 ld a,e
 cpl
 or b
 ld b,a
 jr .on
.op or c
 ld c,a
 ld a,e
 or b
 ld b,a
.on dec d
 jr nz,.o
 ld d,0
.sh bit 6,c
 jr nz,.sd
 sla b
 rl c
 inc d
 ld a,d
 cp 14
 jr nz,.sh
.sd ld a,d
 add a
 ld l,a
 ld h,0
 ld de,.jt
 add hl,de
 ld a,[hl+]
 ld d,[hl]
 ld e,a
 pop hl
 push de
 ld c,LOW(hM)
 ld b,ND
 ret
.jt
FOR S,15
 dw .s{d:S}
ENDR
FOR S,15
.s{d:S} ld a,[hl+]
IF S>0
 ld e,a
ENDC
 ld a,[hl+]
REPT S
 sla e
 rla
ENDR
 ldh [c],a
 inc c
 dec b
 jr nz,.s{d:S}
 jp .sum
ENDR
.sum
 ld de,0
 ld b,e
FOR I,ND
 ldh a,[hM+I]
 ld l,a
 ld h,HIGH(SqM)
 ld a,[hl]
 add e
 ld e,a
 inc h
 ld a,[hl]
 adc d
 ld d,a
 jr nc,.c{d:I}
 inc b
.c{d:I}
ENDR
 ld l,d
 ld h,b
 ld de,RnI
 add hl,de
 ld a,[hl]
 jp RnLookup
; 抑揚の2次ベジェ -> wMac[hNT+5]
BzMac::
 ld bc,0
 push bc
 xor a
.l ldh [hTmp],a
 add LOW(hQ)
 ld c,a
 ldh a,[c]
 ldh [hSign],a
 bit 7,a
 jr z,.p
 cpl
 inc a
.p ld d,a
 ldh a,[hTmp]
 add HIGH(BZ)
 ld h,a
 ldh a,[hR16+1]
 ld l,a
 ld e,[hl]
 call Mul8
 pop hl
 ldh a,[hSign]
 bit 7,a
 jr nz,.n
 add hl,bc
 jr .c
.n ld a,l
 sub c
 ld l,a
 ld a,h
 sbc b
 ld h,a
.c push hl
 ldh a,[hTmp]
 inc a
 cp 3
 jr nz,.l
 pop hl
 ld de,128
 add hl,de
 ld c,h
 ldh a,[hNT]
 add 5
 ld l,a
 ldh a,[hNT+1]
 adc HIGH(wMac)
 ld h,a
 ld [hl],c
 ret

SECTION "phcode",ROMX,BANK[B_PH]
EncIn::
 ld a,1
 ldh [rSVBK],a
 ld h,HIGH(wIds)
 ldh a,[hI]
 ld l,a
 ld a,[hl]
 ld hl,Emb
 call AddRow
 ld de,wAcc2
 ld b,2*ND
.c ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.c
 jp PrM
PhDur::
 ld a,1
 ldh [rSVBK],a
 ld hl,wAcc
 xor a
 ld [hl+],a
 ld [hl+],a
 ld [hl+],a
 ld [hl+],a
REPT 3
 ld [hl],16
 inc l
 ld [hl+],a
ENDR
 call PhM
 ld h,HIGH(wIds)
 ldh a,[hI]
 ld l,a
 ld b,[hl]       ; 音素
IF PRIOR
 ld a,b
 ldh [hId],a
ENDC
 ; on?
 ld a,b
 cp 3
 jr z,.chk
 cp 5
 jr c,.on
 cp 8
 jr nc,.on
.chk ld a,[wAcc+2]
 add LOW(PHDB1)
 ld c,a
 ld a,[wAcc+3]
 adc HIGH(PHDB1)
 bit 7,a
 jr nz,.off
 or c
 jr nz,.on
.off xor a
 ldh [hDi],a
 ret
.on ld l,b
 ld h,0
 add hl,hl
 ld de,PhDB
 add hl,de
 ld a,[wAcc]
 add [hl]
 ld c,a
 inc hl
 ld a,[wAcc+1]
 adc [hl]
 bit 7,a
 jr z,.pz
 xor a
 jr .dx
.pz cp $20
 jr c,.pk
 ld a,255
 jr .dx
.pk ld b,a
 ld a,c
REPT 3
 add a
 rl b
ENDR
 ld a,b
.dx ld l,a
 ld h,0
 ld de,DurT
 add hl,de
 ld a,[hl]
 ldh [hDi],a
 ld hl,wAcc+4
 ld de,hQ
 ld b,3
.q ld a,[hl+]
 ld c,a
 ld a,[hl+]
 push hl
 ld h,a
 ld l,c
 add $10
 and $e0
 jr nz,.qs
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 cp $80
 jr nz,.qo
 inc a
 jr .qo
.qs bit 7,h
 ld a,127
 jr z,.qo
 ld a,-127
.qo pop hl
 ld [de],a
 inc e
 dec b
 jr nz,.q
 ret

IF COART
SECTION "blend",ROMX,BANK[B_OBP]
; 前後2コマの音素の下地を、割合ごとの表で混ぜて wAcc に足す。位相は中央の音素のものを使う
Blend::
 ldh a,[hId]
 call .row
 ld de,wAcc+66
 ld b,33
.p ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.p
 ldh a,[hId]
 ld e,a
 ld d,0
 ld hl,MixC
 add hl,de
 ld e,[hl]
 ld hl,MixK
 add hl,de
 ld b,h
 ld c,l               ; BC=割合
 ld de,wIdw
 ld l,0               ; L=割合の合計
.r ld a,[bc]
 inc bc
 add l
 ld l,a
 ld a,[de]
 ld h,a               ; H=音素
 inc e
 ld a,e
 cp LOW(wIdw+5)
 jr z,.do
 ld a,[de]
 cp h
 jr z,.r              ; 同じ音素が続く分はまとめる
.do ld a,l
 or a
 jr z,.no
 push bc
 push de
 call .add
 pop de
 pop bc
.no ld l,0
 ld a,e
 cp LOW(wIdw+5)
 jr nz,.r
 ret
.add ld a,l
 dec a
 add a
 add HIGH(MxT)
 push af
 ld a,h
 call .row
 ld de,33
 add hl,de
 ld d,h
 ld e,l
 pop af
 ld b,a
 ld hl,wAcc
 ld a,33
 call .sum
 ld hl,wAcc+132
 ld a,10
.sum ldh [hTmp],a
.l ld a,[de]
 inc de
 ld c,a
 ld a,[bc]
 add [hl]
 ld [hl+],a
 inc b
 ld a,[bc]
 adc [hl]
 ld [hl+],a
 dec b
 ldh a,[hTmp]
 dec a
 ldh [hTmp],a
 jr nz,.l
 ret
.row add a             ; A=音素 -> HL=その行
 ld e,a
 ld d,0
 ld hl,PrPtr
 add hl,de
 ld a,[hl+]
 ld h,[hl]
 ld l,a
 ret
ENDC

SECTION "voccode",ROMX,BANK[B_VOC]
VocInit::
 xor a
 ldh [hHold],a
 ldh [hTh],a
 ldh [hTh+1],a
 ldh [hSeed+1],a
 ldh [hOut],a
 inc a
 ld [wFirst],a
 ldh [hSeed],a
 xor a
 ldh [hOut+2],a
 call MapBlk
 ldh [hOut+1],a
 ret
; HL=積和の位置 C=個数 DE=出力 : clamp(x>>5,±112)-F0/16+128
LmConv:
.l ld a,[hl+]
 ld b,a
 ld a,[hl+]
 push hl
 ld h,a
 ld l,b
 add $10
 and $e0
 jr nz,.s
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add 128
 cp 128-112
 jr c,.lo
 cp 128+113
 jr c,.o
.hi ld a,128+112
 jr .o
.s bit 7,h
 jr z,.hi
.lo ld a,128-112
.o ld hl,hTmp
 sub [hl]
 pop hl
 ld [de],a
 inc de
 dec c
 jr nz,.l
 ret
VocF0::
 ; F0 = clamp(mac + z83>>5)
 ld a,[wAcc+152]
 ld l,a
 ld a,[wAcc+153]
 ld h,a
 add hl,hl
 add hl,hl
 add hl,hl
 ld b,h
 ldh a,[hTt]
 ld l,a
 ldh a,[hTt+1]
 add HIGH(wMac)
 ld h,a
 ld a,[hl]
 ; 符号付き飽和加算
 ld c,a
 add b
 ld d,a
 ld a,c
 xor b
 bit 7,a
 jr nz,.nof
 ld a,c
 xor d
 bit 7,a
 jr z,.nof
 bit 7,c
 ld d,127
 jr z,.nof
 ld d,-127
.nof ld a,d
 cp $80
 jr nz,.f0
 inc a
.f0 ldh [hF0],a
 ld l,a
 ld h,HIGH(IncT)
 ld a,[hl]
 ldh [hInc],a
 inc h
 ld a,[hl]
 ldh [hInc+1],a
 inc h
 ld a,[hl]
 ldh [hKof],a
 ret
; 新しく計算したコマ: 各ビンの減衰 wJv と、雑音の形・段を決める
VocSpec::
 ldh a,[hF0]
 sra a
 sra a
 sra a
 sra a
 ldh [hTmp],a
 ld hl,wAcc
 ld de,wJv
 ld c,33
 call LmConv
 ld hl,wJv+1
 ld b,32
 xor a
.m1 cp [hl]
 jr nc,.m2
 ld a,[hl]
.m2 inc l
 dec b
 jr nz,.m1
 ldh [hMv],a
 xor a
 ldh [hTmp],a
 ld hl,wAcc+148       ; 帯域内と高域の雑音の平均
 ld de,hTmp+1
 ld c,2
 call LmConv
 ; 形: 得点(符号付き16bit)が最大のもの。同点は先のもの
 ld hl,wAcc+132
 ld a,[hl+]
 ld e,a
 ld a,[hl+]
 xor $80
 ld d,a               ; DE=最大
 ld bc,1              ; B=番号 C=次
.s1 ld a,[hl+]
 ldh [hTmp+3],a
 ld a,[hl+]
 xor $80
 ldh [hTmp+4],a
 push hl
 ld h,a
 ldh a,[hTmp+3]
 ld l,a
 ld a,e
 sub l
 ld a,d
 sbc h
 jr nc,.s2
 ld d,h
 ld e,l
 ld b,c
.s2 pop hl
 inc c
 ld a,c
 cp NK
 jr nz,.s1
 ld a,b
 ldh [hNs],a
 add LOW(NOfs)
 ld l,a
 ld a,0
 adc HIGH(NOfs)
 ld h,a
 ldh a,[hTmp+1]
 add [hl]
 ld b,a               ; B=nl
 ldh a,[hTmp+2]
 ld c,a               ; C=高域
 cp b
 jr c,.nh
 jr z,.nh
 ldh a,[hMv]
 sub HFV
 jr nc,.v
 xor a
.v cp c
 jr nc,.nh
 ld a,c
 sub b
 ld b,c
 cp HFD
 jr c,.nh
 ld a,NK
 ldh [hNs],a
.nh ldh a,[hNs]
 add LOW(NMax)
 ld l,a
 ld a,0
 adc HIGH(NMax)
 ld h,a
 ld a,b
 add [hl]
 jr nc,.x
 ld a,255
.x ld hl,hMv
 cp [hl]
 jr nc,.mx
 ld a,[hl]
.mx ld d,a            ; D=mx
 ld l,a
 ld h,HIGH(CompT)
 ld e,[hl]            ; E=255-cm
 sub b
 add e
 jr nc,.n1
 ld a,255
.n1 sub 16
 jr nc,.n2
 xor a
.n2 srl a
 ldh [hNk],a
 ld hl,wJv
 ld b,33
.j ld a,d
 sub [hl]
 jr nc,.j1
 xor a
.j1 add e
 jr nc,.j2
 ld a,255
.j2 ld [hl+],a
 dec b
 jr nz,.j
 ret
IF WAVE
; 声の1周期を32サンプルで作る
VocWave::
 ld hl,wV
 ld a,128
REPT 32
 ld [hl+],a
ENDR
 xor a
 ldh [hSt],a
 ldh [hSt+1],a
 ldh [hMth],a         ; m*8 = 1サンプルの進み
 ldh [hMth+1],a       ; 開始位置ぶんの位相
 ldh [hCorr],a
 ldh [hCorr+1],a
 ld a,15
 ldh [hCnt],a
.m ldh a,[hMth]
 add 8
 ldh [hMth],a
 ldh a,[hMth+1]
 add LOW(ROT*8)
 ldh [hMth+1],a
 ldh a,[hInc]
 ld b,a
 ldh a,[hSt]
 add b
 ldh [hSt],a
 ldh a,[hInc+1]
 ld b,a
 ldh a,[hSt+1]
 adc b
 ldh [hSt+1],a
 cp 125
 jr nc,.done
 ld d,a
 inc a
 ld b,a
 srl a
 srl a
 add LOW(wJv)
 ld l,a
 ld h,HIGH(wJv)
 ld a,[hl+]
 bit 1,b
 jr z,.e
 add [hl]
 rra
.e ld c,a
 ldh a,[hKof]
 add c
 rra
IF CSH==2
 srl a
ENDC
 cp KN
 jr nc,.next
 add $40
 ld b,a
 ld a,d
 add 2
 srl a
 srl a
 add LOW(wAcc)+66
 ld l,a
 ld h,HIGH(wAcc)
 ldh a,[hMth+1]
 add [hl]
 ld c,a
 ldh a,[hMth]
 ld d,a
 ld e,0
 ld hl,wV
 call AddCall32
.next ld hl,hCnt
 dec [hl]
 jr nz,.m
.done ldh a,[hF0]
 ld l,a
 ld h,HIGH(WpT)
 ld a,[hl]
 ldh [hCorr],a
 inc h
 ld a,[hl]
 ldh [hCorr+1],a      ; 周期 WP
 ret
ENDC
IF !WAVE
; 1コマ分の声: 倍音を足していく
VocHarm::
 ld hl,wV
 ld a,128
REPT 88
 ld [hl+],a
ENDR
 xor a
 ldh [hSt],a
 ldh [hSt+1],a
 ldh [hMth],a
 ldh [hMth+1],a
 ld a,16
 ldh [hCnt],a
.m ldh a,[hTh]        ; mth += th
 ld b,a
 ldh a,[hMth]
 add b
 ldh [hMth],a
 ldh a,[hTh+1]
 ld b,a
 ldh a,[hMth+1]
 adc b
 ldh [hMth+1],a
 ldh a,[hInc]         ; st += inc
 ld b,a
 ldh a,[hSt]
 add b
 ldh [hSt],a
 ld e,a
 ldh a,[hInc+1]
 ld b,a
 ldh a,[hSt+1]
 adc b
 ldh [hSt+1],a
 cp 125
 jr nc,.done
 ld d,a               ; DE=st
 inc a
 ld b,a
 srl a
 srl a
 add LOW(wJv)
 ld l,a
 ld h,HIGH(wJv)
 ld a,[hl+]
 bit 1,b
 jr z,.e
 add [hl]
 rra
.e ld c,a
 ldh a,[hKof]
 add c
 rra
IF CSH==2
 srl a
ENDC
 cp KN
 jr nc,.next
 add $40
 ld b,a               ; B=段の表
 ld a,d
 add 2
 srl a
 srl a
 add LOW(wAcc)+66
 ld l,a
 ld h,HIGH(wAcc)
 ldh a,[hMth+1]
 add [hl]
 ld c,a               ; C=位相
 ld a,e               ; 補正 = 8*(下位を符号付きで)
 ld l,a
 add a
 sbc a
 ld h,a
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,l
 ldh [hCorr],a
 ld a,h
 ldh [hCorr+1],a
 ld a,e
 add a
 ld a,d
 adc 0
 ld d,a               ; D=st を丸めた上位
 ldh a,[hMth]
 ld e,a
 call AddCall
.next ld hl,hCnt
 dec [hl]
 jr nz,.m
.done ldh a,[hInc]     ; th += 88*inc
 ld l,a
 ldh a,[hInc+1]
 ld h,a
 add hl,hl
 add hl,hl
 add hl,hl
 ld d,h
 ld e,l               ; 8
 add hl,hl            ; 16
 ld b,h
 ld c,l
 add hl,hl
 add hl,hl            ; 64
 add hl,bc
 add hl,de
 ldh a,[hTh]
 add l
 ldh [hTh],a
 ldh a,[hTh+1]
 adc h
 ldh [hTh+1],a
 ret

ENDC

SECTION "addcall",ROM0
IF !WAVE
AddCall: ld a,BANK(AddHarm)
 ld [$2000],a
 call AddHarm
 ld a,BANK(VocHarm)
 ld [$2000],a
 ret
ELSE

AddCall32: ld a,BANK(AddHarm32)
 ld [$2000],a
 call AddHarm32
 ld a,BANK(VocWave)
 ld [$2000],a
 ret
ENDC

SECTION "mixcode",ROMX,BANK[B_MIX]
IF !WAVE
; 雑音を足し、5bitの出力にして書き出す
VocMix::
 ldh a,[hSeed]
 ld l,a
 ld e,a
 ldh a,[hSeed+1]
 ld h,a
 ld d,a
 add hl,hl
 add hl,hl
 add hl,de
 ld de,$3611
 add hl,de
 ld a,l
 ldh [hSeed],a
 ld a,h
 ldh [hSeed+1],a
 ldh a,[hNk]
 cp NLN
 jp nc,.none
 add $40
 ld b,a
 ld e,l               ; (seed>>7)&511
 ld a,h
 rl e
 rla
 ld e,a
 ld a,0
 rla
 ld d,a
 ldh a,[hNs]
 add a
 add LOW(NwPtr)
 ld l,a
 ld a,0
 adc HIGH(NwPtr)
 ld h,a
 ld a,[hl+]
 ld h,[hl]
 ld l,a
 add hl,de
 ld de,wN
REPT 88
 ld a,[hl+]
 ld c,a
 ld a,[bc]
 ld [de],a
 inc e
ENDR
 jr .mix
.none ld hl,wN
 ld a,128
REPT 88
 ld [hl+],a
ENDR
.mix ld hl,wN
 ld de,wV
REPT 88
 ld a,[de]
 add [hl]
 inc l
 ld c,a
 ld a,HIGH(TqT)
 adc 0
 ld b,a
 ld a,[bc]
 ld [de],a
 inc e
ENDR
 ldh a,[hOut+2]
 call MapBlk
 ldh a,[hOut]
 ld l,a
 ldh a,[hOut+1]
 ld h,a
 ld de,wV
 ld b,88
.o ld a,[de]
 inc e
 ld [hl+],a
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
 jr nz,.o
 ld a,l
 ldh [hOut],a
 ld a,h
 ldh [hOut+1],a
 ret

ENDC
IF WAVE
; 1コマ32バイトの設定を書き出す: 波形16, NR33, NR34, 長さ2, NR42, NR43, 更新フラグ
WavOut::
 ld hl,wV
 ld de,wN
 ld b,HIGH(Q4T)
REPT 16
 ld a,[hl+]
 ld c,a
 ld a,[bc]
 swap a
 ld [de],a
 ld a,[hl+]
 ld c,a
 ld a,[bc]
 push hl
 ld h,d
 ld l,e
 or [hl]
 ld [hl],a
 pop hl
 inc e
ENDR
 ; 長さ: 周期の整数倍で、1コマ(FT)に一番近く。余りは次へ
 ldh a,[hCorr]
 ld l,a
 ldh a,[hCorr+1]
 ld h,a
 add hl,hl
 ld b,h
 ld c,l               ; BC=2P
 add hl,hl
 ld d,h
 ld e,l               ; DE=4P
 push de
 ldh a,[hTh]
 add LOW(FT)
 ld l,a
 ldh a,[hTh+1]
 adc HIGH(FT)
 ld h,a               ; HL=余り
 push hl
 ld hl,0
 ld a,l
 ld [wN+18],a
 ld [wN+19],a
 pop hl
.n ld a,l
 sub e
 ld l,a
 ld a,h
 sbc d
 ld h,a
 ld a,[wN+18]
 add e
 ld [wN+18],a
 ld a,[wN+19]
 adc d
 ld [wN+19],a
 bit 7,h
 jr nz,.nd
 ld a,l
 sub c
 ld a,h
 sbc b
 jr nc,.n
.nd ld a,l
 ldh [hTh],a
 ld a,h
 ldh [hTh+1],a
 pop de
 ; 周波数 2048-P
 ldh a,[hCorr]
 cpl
 add 1
 ld [wN+16],a
 ldh a,[hCorr+1]
 cpl
 adc 0
 add 8
 ld [wN+17],a
 ; 雑音
 ldh a,[hNk]
 cp NLN
 jr nc,.q
 add LOW(NvT)
 ld l,a
 ld a,0
 adc HIGH(NvT)
 ld h,a
 ld a,[hl]
 or a
 jr z,.q
 swap a
 ld [wN+20],a
 ldh a,[hNs]
 add LOW(Nr43T)
 ld l,a
 ld a,0
 adc HIGH(Nr43T)
 ld h,a
 ld a,[hl]
 ld [wN+21],a
 jr .f
.q ld a,8
 ld [wN+20],a
 xor a
 ld [wN+21],a
.f ; 変わったものだけ印を付ける
 ld hl,wFirst
 ld a,[hl]
 ld [hl],0
 or a
 ld c,0
 jr z,.cmp
 ld c,3
.cmp ld hl,wLastW
 ld de,wN
 ld b,16
.c1 ld a,[de]
 cp [hl]
 jr z,.c2
 set 0,c
 ld [hl],a
.c2 inc hl
 inc e
 dec b
 jr nz,.c1
 ld de,wN+20
 ld b,2
.c3 ld a,[de]
 cp [hl]
 jr z,.c4
 set 1,c
 ld [hl],a
.c4 inc hl
 inc e
 dec b
 jr nz,.c3
 ld a,c
 ld [wN+22],a
 bit 0,c
 jr z,.nt
 ld hl,wN+17
 set 7,[hl]
.nt ; 書き出し先 = hTt*32
 ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 ld a,e
 add a
 rl d
 ld a,d
 call MapBlk
 ld h,a
 ld a,e
 and $7f
 srl a
 srl a
 srl a
 or h
 ld h,a
 ld a,e
 swap a
 rlca
 and $e0
 ld l,a
 ld de,wN
 ld b,23
.o ld a,[de]
 inc e
 ld [hl+],a
 dec b
 jr nz,.o
 ret
ENDC
