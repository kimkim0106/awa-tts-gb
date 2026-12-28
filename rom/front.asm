INCLUDE "defs.inc"
DEF F_VL EQU 0
DEF F_FR EQU 1
DEF F_ASP EQU 2
DEF F_BR EQU 3
DEF F_MAJ EQU 4
DEF F_ME EQU 5
DEF F_VOW EQU 6
DEF F_VLV EQU 7
; hTmp 割当
DEF nm EQUS "hTmp"
DEF ps EQUS "hTmp+1"
DEF nuc EQUS "hTmp+2"
DEF lac EQUS "hTmp+3"
DEF ti EQUS "hTmp+4"
DEF x0 EQUS "hTmp+5"
DEF x1 EQUS "hTmp+6"
DEF x2 EQUS "hTmp+7"
SECTION "frontend",ROMX,BANK[B_FRONT]
; A=音素 -> A=PhF[A]  (HL破壊)
Flag: add LOW(PhF)
 ld l,a
 ld a,0
 adc HIGH(PhF)
 ld h,a
 ld a,[hl]
 ret
; D=p0 E=p1
PushMora:
 ldh a,[nm]
 ld l,a
 ld h,HIGH(wMp0)
 ld [hl],d
 inc h
 ld [hl],e
 xor a
 inc h
 ld [hl],a
 inc h
 ld [hl],a
 inc h
 ld [hl],a
 ld hl,nm
 inc [hl]
 ret
; A=区切り(0,1,2)
EndPhrase:
 ld c,a
 ldh a,[ps]
 ld b,a
 ldh a,[nm]
 sub b
 jr nz,.some
 ld a,c
 cp 2
 jr nz,.rst
 ldh a,[nm]
 or a
 jr z,.rst
 dec a
 ld l,a
 ld h,HIGH(wBrk)
 ld [hl],2
 jr .rst
.some ld e,a         ; n
 ldh a,[nuc]
 cp e
 jr c,.nk
 xor a
.nk ld d,a           ; 核 (0=平板)
 ld l,b
 ld h,HIGH(wHigh)
 ld b,0              ; j
.j ld a,d
 cp 1
 jr nz,.n1
 ld a,b
 or a
 ld a,1
 jr z,.st
 xor a
 jr .st
.n1 ld a,b
 or a
 jr z,.st
 ld a,d
 or a
 ld a,1
 jr z,.st
 ld a,b
 cp d
 ld a,0
 jr nc,.st
 inc a
.st ld [hl+],a
 inc b
 ld a,b
 cp e
 jr nz,.j
 dec l
 inc h
 ld [hl],c
 ldh a,[lac]
 or a
 jr z,.rst
 inc h
 ld [hl],1
.rst ldh a,[nm]
 ldh [ps],a
 ld a,$ff
 ldh [nuc],a
 xor a
 ldh [lac],a
 ret
Frontend::
 ld a,1
 ldh [rSVBK],a
 xor a
 ldh [hLen],a
 ldh [nm],a
 ldh [ps],a
 ldh [lac],a
 ldh [ti],a
 dec a
 ldh [nuc],a
.t ldh a,[ti]
 ld hl,wTextLen
 cp [hl]
 jp nc,.end
 ld l,a
 ld h,HIGH(wText)
 inc a
 ldh [ti],a
 ld a,l
 add LOW(wText)
 ld l,a
 ld a,[hl+]
 ld c,a
 ld b,[hl]           ; 次の文字
 cp 91
 jr nz,.na
 ld a,1
 ldh [lac],a
 ldh a,[nuc]
 inc a
 jr nz,.t
 ldh a,[ps]
 ld b,a
 ldh a,[nm]
 sub b
 ldh [nuc],a
 jr .t
.na jr c,.kana
 cp 92
 ld a,1
 jr z,.sep
 inc a
.sep call EndPhrase
 jr .t
.kana xor a
 ldh [lac],a
 ldh a,[ti]
 ld hl,wTextLen
 cp [hl]
 jr nc,.single
 ld hl,Combo
.cb ld a,[hl+]
 cp $ff
 jr z,.single
 cp c
 jr nz,.c3
 ld a,[hl+]
 cp b
 jr nz,.c2
 ld d,[hl]
 inc hl
 ld e,[hl]
 call PushMora
 ld hl,ti
 inc [hl]
 jr .t
.c3 inc hl
.c2 inc hl
 inc hl
 jr .cb
.single ld a,c
 cp 90
 jr z,.long
 ld b,0
 ld hl,KanaA
 add hl,bc
 ld d,[hl]
 ld hl,KanaB
 add hl,bc
 ld e,[hl]
 call PushMora
 jp .t
.long ldh a,[ps]
 ld b,a
 ldh a,[nm]
 cp b
 jp z,.t
 dec a
 ld l,a
 ld h,HIGH(wMp0)
 ld a,[hl]
 ld de,$23ff         ; N
 cp 35
 jr z,.pl
.bk ld h,HIGH(wMp1)
 ld a,[hl]
 call .vow
 jr c,.fv
 dec h
 ld a,[hl]
 call .vow
 jr c,.fv
 ld a,l
 cp b
 jp z,.t
 dec l
 jr .bk
.fv ld d,a
 ld e,$ff
.pl call PushMora
 jp .t
.vow cp 8
 jr c,.no
 cp 13
 ret
.no or a
 ret
.end xor a
 call EndPhrase
 ldh a,[nm]
 or a
 ret z
 dec a
 ld l,a
 ld h,HIGH(wBrk)
 ld [hl],0
 ; --- 音素列
 xor a
 ldh [x0],a          ; k
 ld de,$0100         ; BOS pit0
 call PushId
 xor a
.m ldh [ti],a
 ld l,a
 ld h,HIGH(wHigh)
 ld a,[hl]
 ld e,1
 or a
 jr z,.pv
 ld e,2
 ld h,HIGH(wBrk)
 ld a,[hl]
 or a
 jr nz,.pv
 ld a,l
 inc a
 ld hl,nm
 cp [hl]
 jr z,.pv
 ld l,a
 ld h,HIGH(wHigh)
 ld a,[hl]
 or a
 jr nz,.pv
 inc e
.pv ldh a,[ti]
 ld l,a
 ld h,HIGH(wFalls)
 ld a,[hl]
 or a
 jr z,.pw
 ld e,3
.pw ld h,HIGH(wMp0)
 ld d,[hl]
 push hl
 call PushId
 pop hl
 inc h
 ld d,[hl]
 push hl
 inc d
 jr z,.o1
 dec d
 call PushId
.o1 pop hl
 ld h,HIGH(wBrk)
 ld a,[hl]
 or a
 jr z,.nb
 ld de,$0300
 dec a
 jr z,.pb
 ld d,5
.pb call PushId
.nb ldh a,[ti]
 inc a
 ld hl,nm
 cp [hl]
 jr nz,.m
 ; 文末記号
 ld a,[wTextLen]
 add LOW(wText)-1
 ld l,a
 ld h,HIGH(wText)
 ld a,[hl]
 ld d,5
 cp 94
 jr z,.fin
 ld d,6
 cp 95
 jr z,.fin
 inc d
 cp 96
 jr nz,.nf
.fin ld e,0
 call PushId
.nf ld de,$0200
 call PushId
 ldh a,[x0]
 ldh [hLen],a
 call Devoice
 jp Prosody
PushId: ldh a,[x0]
 ld l,a
 ld h,HIGH(wIds)
 ld [hl],d
 inc h
 ld [hl],e
 ld hl,x0
 inc [hl]
 ret
; 無声化。モーラ表 D2:onset0 D3:onset末 D4:位置 D5:p D6:after, done=wAcc
Devoice:
 xor a
 ldh [nm],a
 ldh [ti],a
 ld de,$ffff         ; D=o0 E=ol
.i ldh a,[ti]
 ld l,a
 ld h,HIGH(wIds)
 ld a,[hl]
 ld c,a
 push hl
 call Flag
 pop hl
 ld b,a
 bit F_ME,b
 jr nz,.me
 ld a,c
 cp 1
 jr z,.nx            ; BOS は無視
 bit F_BR,b
 jr nz,.br
 ld a,d
 inc a
 jr nz,.k
 ld d,c
.k ld e,c
 jr .nx
.br ldh a,[nm]
 or a
 jr z,.nx
 dec a
 ld l,a
 ld h,HIGH(wFalls)
 ld a,[hl]
 or a
 jr z,.sa
 cp 3
 jr nz,.nx
.sa ld [hl],c
 jr .nx
.me inc h
 ld b,[hl]           ; pit
 ld c,l
 ldh a,[nm]
 ld l,a
 inc h
 ld [hl],d
 inc h
 ld [hl],e
 inc h
 ld [hl],c
 inc h
 ld [hl],b
 inc h
 ld [hl],0
 ld h,HIGH(wAcc)
 ld [hl],0
 inc a
 ldh [nm],a
 ld de,$ffff
.nx ldh a,[ti]
 inc a
 ldh [ti],a
 ld hl,hLen
 cp [hl]
 jr nz,.i
 xor a
.k0 ldh [ti],a
 ld hl,nm
 cp [hl]
 jr nc,.apply
 ld l,a
 call Cand
 jr nc,.k1
 ldh a,[ti]
 or a
 jr z,.kk
 dec a
 ld l,a
 ld h,HIGH(wAcc)
 ld a,[hl]
 or a
 jr nz,.k1
.kk ldh a,[ti]
 ld l,a
 call CanDv
 jr nc,.k1
 ; 次も候補で次の子音が摩擦音なら次へ譲る
 ldh a,[ti]
 ld l,a
 inc a
 ld hl,nm
 cp [hl]
 jr nc,.mark
 dec a
 ld l,a
 ld h,HIGH(wFalls)
 ld a,[hl]
 call IsLast
 jr c,.mark
 inc l
 ld h,HIGH(wMp0)
 ld a,[hl]
 cp $ff
 jr z,.mark
 push hl
 call Flag
 pop hl
 bit F_FR,a
 jr z,.mark
 push hl
 call Cand
 pop hl
 jr nc,.mark
 push hl
 call CanDv
 pop hl
 jr nc,.mark
 ld h,HIGH(wAcc)
 ld [hl],1
 ldh a,[ti]
 add 2
 jr .k0
.mark ldh a,[ti]
 ld l,a
 ld h,HIGH(wAcc)
 ld [hl],1
.k1 ldh a,[ti]
 inc a
 jr .k0
.apply ldh a,[nm]
 ld b,a
 ld l,0
.a ld h,HIGH(wAcc)
 ld a,[hl]
 or a
 jr z,.an
 ld h,HIGH(wHigh)
 ld e,[hl]
 ld d,HIGH(wIds)
 ld a,[de]
 cp 9
 jr c,.an
 cp 11
 jr nc,.an
 add 5
 ld [de],a
.an inc l
 dec b
 jr nz,.a
 ret
; L=モーラ: 母音 i/u で直前が無声子音か -> CF
Cand: ld h,HIGH(wHigh)
 ld e,[hl]
 ld d,HIGH(wIds)
 ld a,[de]
 cp 9
 jr c,.n
 cp 11
 jr nc,.n
 ld h,HIGH(wMp1)
 ld a,[hl]
 cp $ff
 jr z,.n
 push hl
 call Flag
 pop hl
 rra                 ; bit0 = 無声子音
 ret
.n or a
 ret
IsLast: cp 5
 jr z,.y
 cp 6
 jr z,.y
 cp 7
 jr z,.y
 cp 2
 jr z,.y
 or a
 ret
.y scf
 ret
CanDv: ld a,l
 inc a
 ld b,a
 ldh a,[nm]
 cp b
 jr z,.end
 ld h,HIGH(wFalls)
 ld a,[hl]
 call IsLast
 jr c,.end
 dec h
 ld a,[hl]           ; p
 cp 3
 jr z,.n
 inc l
 ld h,HIGH(wHigh)
 ld e,[hl]
 ld d,HIGH(wIds)
 ld a,[de]
 cp 36
 jr z,.n
 ld h,HIGH(wMp0)
 ld a,[hl]
 cp $ff
 jr z,.n
 call Flag
 rra
 ret
.end ld h,HIGH(wMp1)
 ld a,[hl]
 cp 20
 jr nz,.n
 ld h,HIGH(wHigh)
 ld e,[hl]
 ld d,HIGH(wIds)
 ld a,[de]
 cp 10
 jr nz,.n
 scf
 ret
.n or a
 ret
; HL=分子*128 / DE=分母 の四捨五入: A = round(64*C/E)
Frac: ld h,c
 ld l,0
 srl h
 rr l                ; c*128
 ld d,0
 call Div16
 inc l
 srl l
 ld a,l
 ret
; k=L番の特徴ポインタ HL、C=特徴番号
FvPtr: ld a,l
 swap a
 ld l,a
 and $0f
 add HIGH(wFv)
 ld h,a
 ld a,l
 and $f0
 or c
 ld l,a
 ret
MACRO TAB ; 表, A=index -> A
 ld hl,\1
 add l
 ld l,a
 jr nc,.t\@
 inc h
.t\@ ld a,[hl]
ENDM
Prosody:
 ld hl,wFv
 ld bc,2048
 call Clear
 ; 疑問文か
 ldh a,[hLen]
 ld b,a
 ld hl,wIds
 ld c,0
.q ld a,[hl+]
 cp 6
 jr nz,.q1
 inc c
.q1 dec b
 jr nz,.q
 ld a,c
 ldh [lac],a
 ; 句ごと
 xor a
 ldh [nuc],a         ; cum_falls
 ldh [ti],a
.p ldh a,[ti]
 ld hl,hLen
 cp [hl]
 jp nc,.each
 ld l,a
 call IsBr
 jr z,.ph
 ld hl,ti
 inc [hl]
 jr .p
.ph ldh a,[ti]
 ldh [ps],a
.pe ld l,a
 call IsBr
 jr nz,.pf
 ldh a,[ti]
 inc a
 ldh [ti],a
 ld hl,hLen
 cp [hl]
 jr nz,.pe
.pf ; ps..ti
 xor a
 ldh [x0],a          ; idx
 ldh [x1],a          ; seen_fall
.el ldh a,[ps]
 ld b,a
 ldh a,[ti]
 sub b
 dec a
 jr z,.f6z
 ld e,a
 ldh a,[x0]
 ld c,a
 call Frac
.f6z ld b,a
 ldh a,[ps]
 ld l,a
 ldh a,[x0]
 add l
 ldh [x2],a          ; k
 ld l,a
 ld c,6
 call FvPtr
 ld [hl],b
 push hl
 ldh a,[x2]
 ld b,a
 ldh a,[ti]
 dec a
 sub b
 TAB ExpD2
 pop hl
 inc l
 ld [hl+],a          ; 7
 ldh a,[nuc]
 cp 4
 jr c,.f8
 ld a,4
.f8 swap a
 ld [hl+],a          ; 8 (16/回)
 ld b,h
 ld c,l
 ldh a,[x2]
 ld l,a
 ld h,HIGH(wPit)
 ld e,[hl]
 ldh a,[x1]
 or a
 jr z,.nf
 ld a,e
 cp 1
 jr nz,.nf
 ld a,64
 ld [bc],a           ; 9
.nf ld a,e
 cp 3
 jr nz,.n3
 ld a,1
 ldh [x1],a
.n3 ldh a,[x0]
 inc a
 ldh [x0],a
 ldh a,[x2]
 inc a
 ld hl,ti
 cp [hl]
 jr nz,.el
 ldh a,[x1]
 ld hl,nuc
 add [hl]
 ld [hl],a
 ldh a,[ti]
 ld l,a
 ld a,[hLen]
 cp l
 jr z,.p2
 ld h,HIGH(wIds)
 ld a,[hl]
 cp 5
 jr nz,.p2
 ldh a,[nuc]
 sub 2
 jr nc,.p1
 xor a
.p1 ldh [nuc],a
.p2 jp .p
 ; 各音素
.each xor a
.k ldh [ti],a
 ld l,a
 ld h,HIGH(wPit)
 ld c,[hl]
 call FvPtr
 ld [hl],64
 ldh a,[ti]
 ld c,a
 ldh a,[hLen]
 dec a
 ld e,a
 call Frac
 ld b,a
 ldh a,[ti]
 ld l,a
 ld c,4
 call FvPtr
 ld [hl],b
 inc l
 push hl
 ldh a,[ti]
 ld b,a
 ldh a,[hLen]
 dec a
 sub b
 ldh [x0],a          ; L-1-k
 TAB ExpD4
 pop hl
 ld [hl],a           ; 5
 ld a,l
 add 5
 ld l,a              ; 10
 ldh a,[lac]
 or a
 jr z,.n10
 push hl
 ldh a,[x0]
 TAB ExpQ
 pop hl
 ld [hl],a
.n10 inc l
 ld b,h
 ld c,l              ; BC -> 11
 ldh a,[ti]
 ld l,a
 ld h,HIGH(wIds)
 ld a,[hl+]
 ldh [x1],a          ; tok
 ld e,2
 ld a,[hLen]
 cp l
 jr z,.nx
 ld e,[hl]
.nx ld a,e
 call Flag
 ld d,a              ; 次のflag
 ldh a,[x1]
 call Flag
 ld e,a
 ; 11
 bit F_VOW,e
 ld a,64
 jr nz,.s11
 ldh a,[x1]
 cp 35
 ld a,32
 jr z,.s11
 bit F_VLV,e
 ld a,-32
 jr nz,.s11
 ldh a,[x1]
 cp 36
 ld a,-32
 jr z,.s11
 bit F_BR,e
 ld a,-64
 jr nz,.s11
 xor a
.s11 ld [bc],a
 inc c
 ; 12
 bit F_VOW,e
 jr nz,.v12
 ldh a,[x1]
 cp 35
 jr nz,.n12
.v12 bit F_MAJ,d
 jr z,.n12
 ld a,64
 ld [bc],a
.n12 inc c
 ; 13: k>=L-3
 ldh a,[x0]
 cp 3
 jr nc,.n13
 bit F_MAJ,e
 jr nz,.n13
 ldh a,[x1]
 cp 1
 jr z,.n13
 ld a,64
 ld [bc],a
.n13 inc c
 bit F_MAJ,e
 jr nz,.y14
 ldh a,[x1]
 cp 1
 jr nz,.n14
.y14 ld a,64
 ld [bc],a
.n14 inc c
 bit F_ASP,e
 ld a,64
 jr nz,.s15
 ldh a,[x1]
 cp 21               ; z
 jr z,.h15
 cp 33               ; j
 jr z,.h15
 cp 34               ; v
 jr nz,.n15
.h15 ld a,32
.s15 ld [bc],a
.n15 ldh a,[ti]
 inc a
 ld hl,hLen
 cp [hl]
 jp nz,.k
 ret
IsBr: ld h,HIGH(wIds)
 ld a,[hl]
 call Flag
 bit F_BR,a
 ret
