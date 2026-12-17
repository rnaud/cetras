; CETRAS flat triangles, 128 x 48 pixels in a 16-tile-wide OBJ page.
; Input: three packed Y:X words (0..47,0..127), ink 1..15. The compiler
; confines each face to a 64px viewport. No tile or pixel lists in ROM.
; cc65816 direct-page temporaries, only live until the RTL.
.define VA tcc__lf+0
.define VB tcc__lf+2
.define VC tcc__lf+4
.define LONGX tcc__lf+6
.define SHORTX tcc__lf+8
.define LONGD tcc__lf+10
.define SHORTD tcc__lf+12
.define ROW tcc__lf+14
.define STOPROW tcc__lf+16
.define INK01 tcc__lf+18
.define INK23 tcc__lf+20
.define LEFTX tcc__lf+22
.define RIGHTX tcc__lf+24
.define LASTTILE tcc__lf+26
.define MASK tcc__lf+28
.define DX tcc__lf+30
.define DY tcc__lf+32
.define FLEN tcc__lf+34

.section ".text.facet" superfree
.accu 16
.index 16
facet:
    rep #$30
    lda 10,s
    cmp 8,s
    bcc @ab
    sta.b VB
    lda 8,s
    bra @sorted
@ab:
    tax
    lda 8,s
    sta.b VB
    txa
@sorted:
    sta.b VA
    lda 6,s
    cmp.b VB
    bcs @last
    ldx.b VB
    stx.b VC
    cmp.b VA
    bcs @middle
    ldx.b VA
    stx.b VB
    sta.b VA
    bra @start
@middle:
    sta.b VB
    bra @start
@last:
    sta.b VC
@start:
    lda 4,s
    asl a
    asl a
    tax
    lda.l ct_inks,x
    sta.b INK01
    lda.l ct_inks+2,x
    sta.b INK23
    lda.b VA
    xba
    and #$ff00
    sta.b LONGX
    sta.b SHORTX
    lda.b VA
    xba
    and #255
    sta.b ROW
    lda.b VC
    jsr @delta
    sta.b LONGD
    lda.b VB
    jsr @delta
    sta.b SHORTD
    jsr @band
    lda.b VB
    sta.b VA
    xba
    and #$ff00
    sta.b SHORTX
    lda.b VC
    jsr @delta
    sta.b SHORTD
    jsr @band
    rtl
; Slope table indexed by (height, abs(dx)). Zero-height bands stay empty.
@delta:
    sta.b FLEN
    xba
    and #255
    sta.b STOPROW
    sec
    sbc.b ROW
    xba
    lsr a
    sta.b DY
    lda.b FLEN
    and #255
    sta.b DX
    lda.b VA
    and #255
    sec
    sbc.b DX
    bcc @positive
    asl a
    ora.b DY
    tax
    lda.l ct_slopes,x
    eor #$ffff
    inc a
    rts
@positive:
    eor #$ffff
    inc a
    asl a
    ora.b DY
    tax
    lda.l ct_slopes,x
    rts
@band:
    lda.b ROW
    cmp.b STOPROW
    bcc @line
    rts
@line:
    lda.b LONGX
    cmp.b SHORTX
    bcc @left
    sta.b RIGHTX
    lda.b SHORTX
    bra @begin
@left:
    ldx.b SHORTX
    stx.b RIGHTX
@begin:
    ; Inclusive endpoints keep shared edges watertight.
    sta.b LEFTX
    xba
    and #7
    asl a
    tax
    lda.l ct_masks,x
    sta.b MASK
    lda.b RIGHTX
    xba
    and #$f8
    asl a
    asl a
    sta.b LASTTILE
    lda.b ROW
    asl a
    tax
    lda.l ct_rows,x
    clc
    adc.b LASTTILE
    sta.b LASTTILE
    lda.b LEFTX
    xba
    and #$f8
    asl a
    asl a
    clc
    adc.l ct_rows,x
    tax
@chunk:
    cpx.b LASTTILE
    bne @paint
    lda.b RIGHTX
    xba
    and #7
    asl a
    tay
    phx
    tyx
    lda.l ct_masks+16,x
    plx
    and.b MASK
    sta.b MASK
@paint:
    lda.l $7f2000,x
    eor.b INK01
    and.b MASK
    eor.l $7f2000,x
    sta.l $7f2000,x
    lda.l $7f2010,x
    eor.b INK23
    and.b MASK
    eor.l $7f2010,x
    sta.l $7f2010,x
    cpx.b LASTTILE
    beq @advance
    txa
    clc
    adc #32
    tax
    lda #$ffff
    sta.b MASK
    bra @chunk
@advance:
    lda.b LONGX
    clc
    adc.b LONGD
    sta.b LONGX
    lda.b SHORTX
    clc
    adc.b SHORTD
    sta.b SHORTX
    inc.b ROW
    jmp @band
.ends

; Rotate in YZ and then XY. Use the Mode 7 signed multiplier while
; Mode 1 owns the display. A coefficient is Q8, each input a signed byte.
; We never issue scroll writes or HDMA to the matrix registers here.
.define FSIN tcc__lf+0
.define FCOS tcc__lf+2
.define RSIN tcc__lf+4
.define RCOS tcc__lf+6
.define PITCH_Y tcc__lf+8
.define ROLL_X tcc__lf+10
.define ROLL_Y tcc__lf+12
.define TEMP tcc__lf+14
.define ZOOM tcc__lf+16
.macro COEFF
    sep #$20
    lda.b \1
    sta.w $211b
    lda.b \1+1
    sta.w $211b
.endm

.section ".text.project_hull" superfree
.accu 16
.index 16
project_hull:
    rep #$30
    lda 6,s
    asl a
    tax
    lda.l ct_angles,x
    sta.b FSIN
    lda.l ct_angles+64,x
    sta.b FCOS
    lda 4,s
    asl a
    tax
    lda.l ct_angles,x
    sta.b RSIN
    lda.l ct_angles+64,x
    sta.b RCOS
    ldx #0
    ldy #0
@vertex:
    COEFF FCOS
    lda.l ct_ship+1,x
    sta.w $211c
    rep #$20
    lda.w $2134
    sta.b TEMP
    sep #$20
    lda.l ct_ship+2,x
    sta.w $211c
    rep #$20
    lda.w $2134
    sta.b ZOOM
    COEFF FSIN
    lda.l ct_ship+2,x
    sta.w $211c
    rep #$20
    lda.b TEMP
    sec
    sbc.w $2134
    sta.b PITCH_Y
    sep #$20
    lda.l ct_ship+1,x
    sta.w $211c
    rep #$20
    lda.b ZOOM
    clc
    adc.w $2134
    clc
    adc #$5700
    xba
    and #255
    asl a
    phx
    tax
    lda.l ct_zoom,x
    plx
    sta.b ZOOM
    COEFF RCOS
    lda.l ct_ship,x
    sta.w $211c
    rep #$20
    lda.w $2134
    sta.b ROLL_X
    sep #$20
    lda.b PITCH_Y+1
    sta.w $211c
    rep #$20
    lda.w $2134
    sta.b ROLL_Y
    COEFF RSIN
    lda.b PITCH_Y+1
    sta.w $211c
    rep #$20
    lda.b ROLL_X
    sec
    sbc.w $2134
    sta.b ROLL_X
    sep #$20
    lda.l ct_ship,x
    sta.w $211c
    rep #$20
    lda.b ROLL_Y
    clc
    adc.w $2134
    sta.b ROLL_Y
    COEFF ZOOM
    lda.b ROLL_X+1
    sta.w $211c
    lda.w $2135
    clc
    adc #32
    sta.w projected,y
    lda.b ROLL_Y+1
    sta.w $211c
    lda.w $2135
    clc
    adc #24
    sta.w projected+1,y
    rep #$20
    iny
    iny
    inx
    inx
    inx
    cpx #93
    beq @done
    jmp @vertex
@done:
    rtl
.ends
