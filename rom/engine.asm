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
; A = sat8(HL>>7)
Sat7:: ld a,h
 add $40
 bit 7,a
 jr nz,.s
 add hl,hl
 ld a,h
 cp $80
 ret nz
 inc a
 ret
.s bit 7,h
 ld a,127
 ret z
 ld a,-127
 ret
; HL=積和の上位 -> A=clamp(x>>3,0,254), 0ならZ
ReluJ:: ld a,[hl-]
 ld c,[hl]
 cp 8
 jr nc,.s
 srl a
 rr c
 srl a
 rr c
 srl a
 rr c
 ld a,c
 cp 255
 jr z,.s
 or a
 ret
.s ld a,254
 or a
 ret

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
 ld b,22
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
 srl a
 add 2
 ld [$2000],a
 ld d,$40
 bit 0,b
 jr z,.e
 ld d,$40+22
.e call .ptr
FOR I,22
 ldh a,[hM+I]
 ld e,a
 ld a,[de]
 ld [hl],a
 inc d
 add hl,bc
ENDR
 jr .inc
.zero call .ptr
 ld e,22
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
 ld de,DecF2
 ldh a,[hEnc]
 or a
 jr z,.d
 ld de,EncF2
.d ld hl,wF2
 ld b,22
.f ld a,[de]
 inc de
 ld [hl+],a
 inc l
 dec b
 jr nz,.f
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
 ldh a,[hEnc]
 or a
 ld a,c
 jr nz,.lk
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
 jr nz,.enc
 FAR DecConv
 call InitAcc
 FAR DecW1
 call DecW2
 ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 call FramePtr
 ld d,h
 ld e,l
 FAR Res0
 FAR Res1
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
REPT 44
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
 cp 44
 jr nz,.l
 ret
; A=段番号 : hM[i] = RN[段][m]
RnLookup:: ld b,19
 cp 63
 jr c,.b
 sub 63
 inc b
.b add $40
 ld h,a
 ld a,b
 ld [$2000],a
FOR I,22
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
CopyFv::             ; hI番の韻律特徴 -> hX+22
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
 ld de,hX+22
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
 ld b,44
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
 ld bc,768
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
 ld b,22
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
.vo ldh a,[hTt]
 ld e,a
 ldh a,[hTt+1]
 ld d,a
 call FramePtr
 call NormCur
 ld hl,hM
 ld de,hX
 ld b,22
.cy ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.cy
 BANKSW BANK(OutB)
 ld hl,OutB
 ld de,wAcc
 ld b,168
.cb ld a,[hl+]
 ld [de],a
 inc e
 dec b
 jr nz,.cb
 call OutM1
 FAR OutM2
 FAR VocSpec
 FAR Fft64
 FAR VocOla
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
 jr nz,.vo
 ldh a,[hTt+1]
 inc hl
 cp [hl]
 jr nz,.vo
 ldh a,[hT]
 ld [wPcmT],a
 ldh a,[hT+1]
 ld [wPcmT+1],a
 ret
NormCur: ldh a,[hFP]
 ld l,a
 ldh a,[hFP+1]
 ld h,a
 FAR NormFrame
 ret
; HL += A*44
Add44:: ld c,a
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
Expand:
 call SetDec
 ; st = hM*64 + St0T[di]
 BANKSW BANK(St0T)
 ld hl,St0T
 ldh a,[hDi]
 call Add44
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
 cp LOW(hM)+22
 jr nz,.s
 BANKSW BANK(DlT)
 ld hl,DlT
 ldh a,[hDi]
 call Add44
 ld de,wDl
 ld b,44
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
 call Add44
 ; frame = st + PosE
 ldh a,[hFP]
 ld c,a
 ldh a,[hFP+1]
 ld b,a
 ld de,wSt
REPT 22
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
REPT 22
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

SECTION "normcode",ROMX,BANK[1]
; HL=フレーム(16bit x22) -> hM = 正規化 int8 (1.0=27)
NormFrame::
 push hl
 ld bc,0
 ld d,22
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
 ld b,22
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
FOR I,22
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

SECTION "phcode",ROMX,BANK[12]
EncIn::
 ld a,1
 ldh [rSVBK],a
 ld h,HIGH(wIds)
 ldh a,[hI]
 ld l,a
 ld a,[hl]
 ld hl,Emb
 call Add44
 ld de,wAcc2
 ld b,44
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

SECTION "voccode",ROMX,BANK[15]
VocInit::
 ld hl,wOlaL
 ld bc,512
 call Clear
 xor a
 ldh [hPos],a
 ldh [hPos+1],a
 ldh [hOB],a
 ldh [hSeed+1],a
 ldh [hOut],a
 inc a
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
VocSpec::
 ; F0 = clamp(mac + z83>>5)
 ld a,[wAcc+166]
 ld l,a
 ld a,[wAcc+167]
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
 sra a
 sra a
 sra a
 sra a
 ldh [hTmp],a
 ld hl,wAcc
 ld de,wLm
 ld c,33
 call LmConv
 xor a
 ldh [hTmp],a
 ld hl,wAcc+132
 ld de,wLn
 ld c,17
 call LmConv
 ; 最大値
 ld hl,wLm+1
 ld b,32
 xor a
.m1 cp [hl]
 jr nc,.m2
 ld a,[hl]
.m2 inc hl
 dec b
 jr nz,.m1
 ld hl,wLn
 ld b,17
.m3 cp [hl]
 jr nc,.m4
 ld a,[hl]
.m4 inc hl
 dec b
 jr nz,.m3
 ld b,a          ; mx
 ld l,a
 ld h,HIGH(CompT)
 ld c,[hl]       ; cm
 ld hl,wLm
 ld d,33
 call .rel
 ld hl,wLn
 ld d,17
 call .rel
 xor a
 ld [wLm],a
 ; X を作る
 ldh [hI],a
.k ldh a,[hI]
 ld c,a
 ; 位相 = (z>>5)&255
 add a
 add LOW(wAcc)+66
 ld l,a
 ld h,HIGH(wAcc)
 ld a,[hl+]
 ld h,[hl]
 ld l,a
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 ldh [hTmp+1],a  ; pp
 ld l,a
 ld a,LOW(wLm)
 add c
 ld e,a
 ld d,HIGH(wLm)
 ld a,[de]
 ldh [hTmp+2],a  ; iv
 ld h,HIGH(LcT)
 sub [hl]
 jr nc,.c1
 xor a
.c1 ld l,a
 ld h,HIGH(ExpT)
 ld e,[hl]
 inc h
 ld d,[hl]
 ldh a,[hTmp+1]
 add 64
 bit 7,a
 jr z,.c2
 xor a
 sub e
 ld e,a
 sbc a
 sub d
 ld d,a
.c2 ld h,HIGH(wReL)
 ld l,c
 ld [hl],e
 inc h
 ld [hl],d
 xor a
 sub c
 and 63
 ld l,a
 ld [hl],d
 dec h
 ld [hl],e
 ldh [hTmp+3],a  ; 鏡像 index
 ; sin
 ld de,0
 bit 5,c
 jr nz,.s2
 ldh a,[hTmp+1]
 sub 64
 ld l,a
 ldh a,[hTmp+2]
 ld h,HIGH(LcT)
 sub [hl]
 jr nc,.s1
 xor a
.s1 ld l,a
 ld h,HIGH(ExpT)
 ld e,[hl]
 inc h
 ld d,[hl]
 ldh a,[hTmp+1]
 bit 7,a
 jr z,.s2
 xor a
 sub e
 ld e,a
 sbc a
 sub d
 ld d,a
.s2 ; 雑音 (17点を33点に補間)
 ld a,c
 srl a
 push af
 add LOW(wLn)
 ld l,a
 ld h,HIGH(wLn)
 pop af
 ld a,[hl+]
 jr nc,.n1
 add [hl]
 rra
.n1 ld l,a
 ld h,HIGH(ExpT)
 ld a,[hl]
 inc h
 ld h,[hl]
 ld l,a          ; HL=n
 push hl
 add hl,de       ; n+s
 ld a,l
 ld b,h
 ld h,HIGH(wImL)
 ld l,c
 ld [hl],a
 inc h
 ld [hl],b
 pop hl
 ld a,l
 sub e
 ld e,a
 ld a,h
 sbc d
 ld d,a
 ldh a,[hTmp+3]
 ld l,a
 ld h,HIGH(wImL)
 ld [hl],e
 inc h
 ld [hl],d
 ld hl,hI
 inc [hl]
 ld a,[hl]
 cp 33
 jp nz,.k
 ret
.rel ld a,[hl]   ; cm-(mx-a), 0で止める
 sub b
 add c
 jr c,.r1
 ld a,[hl]
 cp b
 ld a,c
 jr z,.r1
 xor a
.r1 ld [hl+],a
 dec d
 jr nz,.rel
 ret
; ビット反転順のFFT結果から波形を取り出して重ねる
VocOla::
 ld de,BrH
 ld bc,wHv
.h ld a,[de]
 inc de
 ld l,a
 ld h,HIGH(wReL)
 ld a,[hl]
 ld [bc],a
 inc c
 inc h
 ld a,[hl]
 ld [bc],a
 inc c
 ld a,c
 cp 128
 jr nz,.h
 ld de,BrN
.n ld a,[de]
 inc de
 ld l,a
 ld h,HIGH(wImL)
 ld a,[hl]
 ld [bc],a
 inc h
 push de
 ld e,a
 ld d,[hl]
 inc c
 ld a,d
 ld [bc],a
 ld a,c
 add 63
 ld c,a
 xor a
 sub e
 ld [bc],a
 inc c
 ld a,0
 sbc d
 ld [bc],a
 ld a,c
 sub 64
 ld c,a
 inc c
 pop de
 ld a,c
 cp 192
 jr nz,.n
 xor a
 ldh [hTmp],a    ; 半サンプル版 未作成
.v ldh a,[hPos+1]
 cp 176
 jr nc,.vd
 srl a
 ld e,a
 ldh a,[hOB]
 ld b,a
 ld a,e
 jr c,.half
 add b
 ld e,a
 ld hl,wHv
 ld b,64
 call OlaAdd
 jr .adv
.half add b
 ld e,a
 push de
 ldh a,[hTmp]
 or a
 call z,MkHalf
 pop de
 ld hl,wHv2
 ld b,65
 call OlaAdd
.adv ldh a,[hF0]
 ld l,a
 ld h,HIGH(PerT)
 ldh a,[hPos]
 add [hl]
 ldh [hPos],a
 inc h
 ldh a,[hPos+1]
 adc [hl]
 ldh [hPos+1],a
 jr nc,.v
.vd ldh a,[hPos+1]
 sub 176
 ldh [hPos+1],a
 ; 雑音パルス 22個
 xor a
.p ldh [hI],a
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
 and 3
 ld e,a
 ldh a,[hI]
 add e
 ld e,a
 ldh a,[hOB]
 add e
 ld e,a
 bit 2,h
 ld hl,wHn
 jr nz,.pp
 ld hl,wHnN
.pp ld b,32
 call OlaAdd
 ldh a,[hI]
 add 4
 cp 88
 jr nz,.p
 ; 88サンプル出力
 ldh a,[hOut+2]
 call MapBlk
 ldh a,[hOut]
 ld c,a
 ldh a,[hOut+1]
 ld b,a
 ldh a,[hOB]
 ld e,a
 ld a,88
.o ldh [hI],a
 ld d,HIGH(wOlaL)
 ld a,[de]
 ld l,a
 xor a
 ld [de],a
 inc d
 ld a,[de]
 ld h,a
 xor a
 ld [de],a
 inc e
 ld a,h
 add $40
 bit 7,a
 jr nz,.cl
 add hl,hl
 ld l,h
 jr .q
.cl bit 7,h
 ld l,127
 jr z,.q
 ld l,128
.q ld h,HIGH(TqT)
 ld a,[hl]
 ld [bc],a
 inc c
 jr nz,.nb
 inc b
 ld a,b
 and $0f
 jr nz,.nb
 ldh a,[hOut+2]
 inc a
 ldh [hOut+2],a
 call MapBlk
 ld b,a
.nb ldh a,[hI]
 dec a
 jr nz,.o
 ld a,e
 ldh [hOB],a
 ld a,c
 ldh [hOut],a
 ld a,b
 ldh [hOut+1],a
 ret
MkHalf: ld a,1
 ldh [hTmp],a
 ld de,0         ; 前の値
 ld hl,wHv
 ld bc,wHv2
.l ld a,l
 cp 128
 jr z,.last
 push bc
 ld a,[hl+]
 ld c,a
 ld a,[hl+]
 ld b,a          ; BC=今
 push bc
 ld a,c
 add e
 ld c,a
 ld a,b
 adc d
 ld b,a          ; |h|<=16383なので溢れない
 sra b
 rr c
 pop de          ; 前=今
 ld a,c
 ldh [hTmp+1],a
 ld a,b
 pop bc
 push af
 ldh a,[hTmp+1]
 ld [bc],a
 inc c
 pop af
 ld [bc],a
 inc c
 jr .l
.last sra d
 rr e
 ld a,e
 ld [bc],a
 inc c
 ld a,d
 ld [bc],a
 ret
; HL=波形(lo,hi) E=書込位置 B=長さ
OlaAdd: ld d,HIGH(wOlaL)
MACRO OLA1
 ld a,[de]
 add [hl]
 ld [de],a
 inc l
 inc d
 ld a,[de]
 adc [hl]
 ld [de],a
 inc l
 dec d
 inc e
ENDM
 bit 0,b
 jr z,.e
 OLA1
.e srl b
 srl b
 srl b
.l
REPT 8
 OLA1
ENDR
 dec b
 jp nz,.l
 ret

SECTION "fftcode",ROMX,BANK[16]
; A成分ページ,差の置き場  B=ib C=ia
MACRO SUMDIF
 ld h,HIGH(\1)
 ld l,b
 ld e,[hl]
 inc h
 ld d,[hl]
 dec h
 ld l,c
 ld a,[hl]
 sub e
 ldh [\2],a
 inc h
 ld a,[hl]
 sbc d
 ldh [\2+1],a
 dec h
 ld a,[hl]
 add e
 ld [hl],a
 inc h
 ld a,[hl]
 adc d
 ld [hl],a
ENDM
MACRO TMUL ; ページ変数, 値 -> DE
 ldh a,[\1]
 ld h,a
 ldh a,[\2]
 ld l,a
 ld e,[hl]
 inc h
 ldh a,[\2+1]
 ld l,a
 ld a,e
 add [hl]
 ld e,a
 inc h
 ld a,[hl]
 adc 0
 ld d,a
ENDM
DEF tR EQUS "hTmp"
DEF tI EQUS "hTmp+2"
DEF pC EQUS "hTmp+4"
DEF pS EQUS "hTmp+5"
Fft64::
 ld a,32
 ldh [hOff],a      ; hf
 ld a,1
 ldh [hDi],a       ; kの刻み
.stage
 xor a
 ldh [hI],a        ; j
 ldh [hJ],a        ; k
.j ldh a,[hJ]
 and 15
 jp z,.triv
 ld b,a
 add a
 add b
 add $40-3
 ldh [pC],a
 ld a,16
 sub b
 ld b,a
 add a
 add b
 add $40-3
 ldh [pS],a
 ldh a,[hI]
.ga ld c,a
 ld hl,hOff
 add [hl]
 ld b,a
 SUMDIF wReL,tR
 SUMDIF wImL,tI
 ldh a,[hJ]
 bit 4,a
 jr z,.nr
 ; (dr,di) -> (-di,dr)
 ldh a,[tR]
 ld e,a
 ldh a,[tR+1]
 ld d,a
 ld hl,tI
 xor a
 sub [hl]
 ldh [tR],a
 inc hl
 ld a,0
 sbc [hl]
 ldh [tR+1],a
 ld a,e
 ldh [tI],a
 ld a,d
 ldh [tI+1],a
.nr push bc
 TMUL pS,tI
 ld b,d
 ld c,e
 TMUL pC,tR
 ld a,e
 sub c
 ld e,a
 ld a,d
 sbc b
 ld d,a
 pop bc
 ld h,HIGH(wReL)
 ld l,b
 ld [hl],e
 inc h
 ld [hl],d
 push bc
 TMUL pS,tR
 ld b,d
 ld c,e
 TMUL pC,tI
 ld a,e
 add c
 ld e,a
 ld a,d
 adc b
 ld d,a
 pop bc
 ld h,HIGH(wImL)
 ld l,b
 ld [hl],e
 inc h
 ld [hl],d
 ldh a,[hOff]
 add b
 cp 64
 jp c,.ga
 jr .nj
.triv
 ldh a,[hI]
.ta ld c,a
 ld hl,hOff
 add [hl]
 ld b,a
 SUMDIF wReL,tR
 SUMDIF wImL,tI
 ld l,b
 ldh a,[hJ]
 bit 4,a
 jr nz,.t16
 ld h,HIGH(wReL)
 ldh a,[tR]
 ld [hl],a
 inc h
 ldh a,[tR+1]
 ld [hl],a
 inc h
 ldh a,[tI]
 ld [hl],a
 inc h
 ldh a,[tI+1]
 ld [hl],a
 jr .tn
.t16 ld h,HIGH(wImL)
 ldh a,[tR]
 ld [hl],a
 inc h
 ldh a,[tR+1]
 ld [hl],a
 ldh a,[tI]
 cpl
 add 1
 ld h,HIGH(wReL)
 ld [hl],a
 inc h
 ldh a,[tI+1]
 cpl
 adc 0
 ld [hl],a
.tn ldh a,[hOff]
 add b
 cp 64
 jp c,.ta
.nj ld hl,hDi
 ldh a,[hJ]
 add [hl]
 ldh [hJ],a
 ld hl,hI
 inc [hl]
 ld a,[hl]
 ld hl,hOff
 cp [hl]
 jp nz,.j
 ld hl,hDi
 sla [hl]
 ld hl,hOff
 srl [hl]
 jp nz,.stage
 ret
