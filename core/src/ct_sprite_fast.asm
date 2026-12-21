; Hot sprite writers for CETRAS core, in 65816 assembly.
;
; These are the most-called core functions (a shmup draws 30-45 sprites per
; update), so they skip the compiler's generic prologue. Same contract as
; the C declarations in cetras/sprite.h; arguments arrive on the stack as
; 16-bit words, last argument nearest the return address:
;   ct_oam(id, x, y, tile, attr, large)   14,s 12,s 10,s 8,s 6,s 4,s
;   ct_oam8(id, x, y, tile, attr)         12,s 10,s 8,s 6,s 4,s
;   ct_oam_hide_range(first, end)         6,s 4,s
; All are leaves: they clobber A, X, Y and tcc__lf+0, like compiled code.

.SECTION ".text.ct_oam" SUPERFREE
.ACCU 16
.INDEX 16
ct_oam:
	rep #$20
	lda 12,s		; cull x < -31 || x > 255
	clc
	adc.w #31
	cmp.w #287
	bcs @hide
	lda 10,s		; cull y < -31 || y >= 224
	clc
	adc.w #31
	cmp.w #255
	bcs @hide
	lda 14,s
	asl a
	asl a
	tax
	sep #$20
	lda 12,s
	sta.w oamMemory,x
	lda 10,s
	sta.w oamMemory+1,x
	lda 8,s
	sta.w oamMemory+2,x
	lda 9,s			; tile bit 8 -> name table select
	and.b #1
	ora 6,s
	sta.w oamMemory+3,x
	rep #$20
	lda 4,s			; v = (large ? 2 : 0) | (x < 0)
	beq @small
	lda.w #2
@small:
	sta.b tcc__lf+0
	lda 12,s
	bpl @right
	inc.b tcc__lf+0
@right:
	lda 14,s		; X = (id & 3) * 4 + v, Y = id >> 2
	and.w #3
	asl a
	asl a
	ora.b tcc__lf+0
	tax
	lda 14,s
	lsr a
	lsr a
	tay
	sep #$20
	lda.w oamMemory+512,y
	and.l ct_oam_keep,x
	ora.l ct_oam_set,x
	sta.w oamMemory+512,y
	rep #$20
	rtl
@hide:
	lda 14,s
	asl a
	asl a
	tax
	sep #$20
	lda.b #224
	sta.w oamMemory+1,x
	rep #$20
	rtl
.ENDS

.SECTION ".text.ct_oam8" SUPERFREE
.ACCU 16
.INDEX 16
ct_oam8:
	rep #$20
	lda 10,s		; cull x < 0 || x > 248 (unsigned)
	cmp.w #249
	bcs @hide
	lda 8,s			; cull y >= 224 (signed: negative y still wraps)
	bmi @show
	cmp.w #224
	bcs @hide
@show:
	lda 12,s
	asl a
	asl a
	tax
	sep #$20
	lda 10,s
	sta.w oamMemory,x
	lda 8,s
	sta.w oamMemory+1,x
	lda 6,s
	sta.w oamMemory+2,x
	lda 4,s
	sta.w oamMemory+3,x
	rep #$20
	rtl
@hide:
	lda 12,s
	asl a
	asl a
	tax
	sep #$20
	lda.b #224
	sta.w oamMemory+1,x
	rep #$20
	rtl
.ENDS

.SECTION ".text.ct_oam_hide_range" SUPERFREE
.ACCU 16
.INDEX 16
ct_oam_hide_range:
	rep #$20
	lda 4,s			; Y = end - first; nothing when first >= end
	sec
	sbc 6,s
	beq @done
	bcc @done
	tay
	lda 6,s			; X = first * 4
	asl a
	asl a
	tax
	sep #$20
	lda.b #224
@hide:
	sta.w oamMemory+1,x
	inx
	inx
	inx
	inx
	dey
	bne @hide
	rep #$20
@done:
	rtl
.ENDS

; High-table masks by (id & 3) * 4 + v: keep the other three sprites' bits,
; set this sprite's X-high and size bits.
.SECTION ".rodata.ct_oam_tables" SUPERFREE
ct_oam_keep:
	.db $fc, $fc, $fc, $fc, $f3, $f3, $f3, $f3, $cf, $cf, $cf, $cf, $3f, $3f, $3f, $3f
ct_oam_set:
	.db $00, $01, $02, $03, $00, $04, $08, $0c, $00, $10, $20, $30, $00, $40, $80, $c0
.ENDS
