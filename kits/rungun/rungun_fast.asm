; Hot sprite loops of the run-and-gun kit, in 65816 assembly.
;
; rg_draw() spent about a third of every update writing the player and
; enemy shot sprites: the compiler spills each slot's offsets to the stack
; and calls ct_oam8() once per 8x8 sprite. These loops write the same OAM
; bytes, with ct_oam8's culling, without the per-sprite calls.
;
; Arguments arrive on the stack as 16-bit words, last argument nearest the
; return address (see core/src/ct_sprite_fast.asm):
;   rg_draw_pshots(hide, camera, sprd8, twin_l, shot_l, count)
;                  14,s  12,s    10,s   8,s     6,s     4,s
;   rg_draw_eshots(hide, camera, count)
;                  8,s   6,s     4,s
;   rg_draw_enemies(hide, camera, ticks, p1x, count)
;                   12,s  10,s    8,s    6,s  4,s
; All clobber A, X, Y and tcc__lf+0..+21, like compiled code.

.DEFINE RG_PSHOT_OAM 28		; OAM slots 28..51: two per player shot
.DEFINE RG_ESHOT_OAM 52		; OAM slots 52..99: four per enemy shot
.DEFINE RG_ENEMY_OAM 7		; OAM slots 7..16: one 32x32 sprite per enemy

.SECTION ".text.rg_draw_shots" SUPERFREE
.ACCU 16
.INDEX 16

; One 8x8 sprite at OAM byte offset Y, as ct_oam8 writes it.
; In: tcc__lf+0 x, +2 y, +4 tile (low byte), +6 attr (low byte).
; Hidden (y = 224) when x is outside 0..248 or y is in 224..32767.
rg_put8:
	lda.b tcc__lf+0
	cmp.w #249
	bcs @cull
	lda.b tcc__lf+2
	bmi @show
	cmp.w #224
	bcs @cull
@show:
	sep #$20
	lda.b tcc__lf+0
	sta.w oamMemory,y
	lda.b tcc__lf+2
	sta.w oamMemory+1,y
	lda.b tcc__lf+4
	sta.w oamMemory+2,y
	lda.b tcc__lf+6
	sta.w oamMemory+3,y
	rep #$20
	rts
@cull:
	sep #$20
	lda.b #224
	sta.w oamMemory+1,y
	rep #$20
	rts

; Player shots: a bullet is two sprites (tile, tile + 1) side by side; a
; grenade (kind 2) or flame (kind 3) is one sprite and hides the second.
rg_draw_pshots:
	rep #$30
	lda 4,s
	asl a
	sta.b tcc__lf+8			; end of the slot loop, in bytes
	ldx.w #0
	ldy.w #RG_PSHOT_OAM*4
@slot:
	lda 14,s
	bne @hide
	lda.w rg_ps_live,x
	beq @hide
	lda.w rg_ps_x,x
	sec
	sbc 12,s
	sta.b tcc__lf+12		; sx
	lda.w rg_ps_y,x
	sec
	sbc.w #4
	sta.b tcc__lf+2			; sy - 4
	lda.w rg_ps_kind,x
	cmp.w #2
	bcc @bullet
	cmp.w #3
	bne @plain
	lda.w #$3F
	bra @attr
@plain:
	lda.w #$35
@attr:
	sta.b tcc__lf+6
	lda 10,s
	sta.b tcc__lf+4
	lda.b tcc__lf+12
	sec
	sbc.w #4
	sta.b tcc__lf+0
	jsr rg_put8
	sep #$20
	lda.b #224
	sta.w oamMemory+5,y
	rep #$20
	bra @next
@bullet:
	cmp.w #1
	bne @single
	lda 8,s
	bra @tile
@single:
	lda 6,s
@tile:
	sta.b tcc__lf+4
	lda.w #$35
	sta.b tcc__lf+6
	lda.b tcc__lf+12
	sec
	sbc.w #8
	sta.b tcc__lf+0
	jsr rg_put8
	iny
	iny
	iny
	iny
	lda.b tcc__lf+12
	sta.b tcc__lf+0
	inc.b tcc__lf+4
	jsr rg_put8
	dey
	dey
	dey
	dey
	bra @next
@hide:
	sep #$20
	lda.b #224
	sta.w oamMemory+1,y
	sta.w oamMemory+5,y
	rep #$20
@next:
	tya
	clc
	adc.w #8
	tay
	inx
	inx
	cpx.b tcc__lf+8
	bcs @done
	jmp @slot
@done:
	rtl

; Enemy shots (core entity projectiles): a large sprite is four 8x8 tiles
; (tile, tile + 1, tile + 16, tile + 17); a small one is one sprite and
; hides the other three. attr = priority 3, the sprite's palette and tile
; bit 8: 0x30 | (sprite >> 8 & 0x0F).
rg_draw_eshots:
	rep #$30
	lda 4,s
	asl a
	sta.b tcc__lf+8
	ldx.w #0
	ldy.w #RG_ESHOT_OAM*4
@slot:
	lda 8,s
	beq +
	jmp @hide
+	lda.w ct_shot_live,x
	bne +
	jmp @hide
+
	lda.w ct_shot_sprite,x
	sta.b tcc__lf+10
	and.w #$00FF
	sta.b tcc__lf+4			; tile
	lda.b tcc__lf+10
	xba
	and.w #$000F
	ora.w #$0030
	sta.b tcc__lf+6			; attr
	lda.w ct_shot_x,x
	sec
	sbc 6,s
	sta.b tcc__lf+12		; sx
	lda.w ct_shot_y,x
	sta.b tcc__lf+14		; sy
	lda.b tcc__lf+10
	and.w #$1000			; CT_SPRITE_LARGE
	bne @large
	lda.b tcc__lf+12
	sec
	sbc.w #4
	sta.b tcc__lf+0
	lda.b tcc__lf+14
	sec
	sbc.w #4
	sta.b tcc__lf+2
	jsr rg_put8
	sep #$20
	lda.b #224
	sta.w oamMemory+5,y
	sta.w oamMemory+9,y
	sta.w oamMemory+13,y
	rep #$20
	bra @next
@large:
	lda.b tcc__lf+12		; (sx - 8, sy - 8) tile
	sec
	sbc.w #8
	sta.b tcc__lf+0
	lda.b tcc__lf+14
	sec
	sbc.w #8
	sta.b tcc__lf+2
	jsr rg_put8
	iny				; (sx, sy - 8) tile + 1
	iny
	iny
	iny
	lda.b tcc__lf+12
	sta.b tcc__lf+0
	inc.b tcc__lf+4
	jsr rg_put8
	iny				; (sx - 8, sy) tile + 16
	iny
	iny
	iny
	lda.b tcc__lf+12
	sec
	sbc.w #8
	sta.b tcc__lf+0
	lda.b tcc__lf+14
	sta.b tcc__lf+2
	lda.b tcc__lf+4
	clc
	adc.w #15
	sta.b tcc__lf+4
	jsr rg_put8
	iny				; (sx, sy) tile + 17
	iny
	iny
	iny
	lda.b tcc__lf+12
	sta.b tcc__lf+0
	inc.b tcc__lf+4
	jsr rg_put8
	tya
	sec
	sbc.w #12
	tay
	bra @next
@hide:
	sep #$20
	lda.b #224
	sta.w oamMemory+1,y
	sta.w oamMemory+5,y
	sta.w oamMemory+9,y
	sta.w oamMemory+13,y
	rep #$20
@next:
	tya
	clc
	adc.w #16
	tay
	inx
	inx
	cpx.b tcc__lf+8
	bcs @done
	jmp @slot
@done:
	rtl

; Enemies (core entities) as 32x32 sprites through ct_oam, which also sets
; their size and x bit 8. Palette: 2 while flashing; 7 on the telegraph
; blink (a live firing enemy whose cooldown is 12 or less, ticks bit 1);
; pickups blink 7 and 2 (ticks bit 2); otherwise the sprite's own.
; Flip: both axes while held for a death animation; horizontal when the
; kind faces the aim point and player 1 is to its right.
rg_draw_enemies:
	rep #$30
	lda 4,s
	asl a
	sta.b tcc__lf+8
	ldx.w #0
@slot:
	lda 12,s
	beq +
	jmp @hide
+	lda.w ct_ent_live,x
	bne +
	jmp @hide
+	sta.b tcc__lf+12		; live
	lda.w ct_ent_flash,x
	beq @noflash
	lda.w #2
	bra @pal
@noflash:
	lda.b tcc__lf+12
	cmp.w #1
	bne @notele
	lda.w ct_ent_fire,x
	beq @notele
	lda.w ct_ent_cd,x
	cmp.w #13
	bcs @notele
	lda 8,s
	and.w #2
	beq @notele
	lda.w #7
	bra @pal
@notele:
	lda.w ct_ent_flags,x
	and.w #16			; CT_KF_PICKUP
	beq @own
	lda 8,s
	and.w #4
	beq +
	lda.w #7
	bra @pal
+	lda.w #2
	bra @pal
@own:
	lda.w ct_ent_sprite,x		; CT_SPRITE_PAL: bits 9..11
	xba
	lsr a
	and.w #7
@pal:
	asl a
	ora.w #$0030			; priority 3
	sta.b tcc__lf+14
	lda.b tcc__lf+12
	cmp.w #4			; CT_ENT_HELD
	bne @face
	lda.w #$00C0
	bra @flip
@face:
	lda 6,s				; player 1 x > entity x (signed)
	sec
	sbc.w ct_ent_x,x
	bvc +
	eor.w #$8000
+	bmi @noflip
	beq @noflip
	lda.w ct_ent_flags,x
	and.w #64			; CT_KF_FACE
	beq @noflip
	lda.w #$0040
	bra @flip
@noflip:
	lda.w #0
@flip:
	ora.b tcc__lf+14
	sta.b tcc__lf+14		; attr
	lda.w ct_ent_x,x
	sec
	sbc 10,s
	sec
	sbc.w #16
	sta.b tcc__lf+16		; x
	lda.w ct_ent_y,x
	sec
	sbc.w #31
	sta.b tcc__lf+18		; y
	lda.w ct_ent_sprite,x
	and.w #$01FF
	sta.b tcc__lf+20		; tile
	stx.b tcc__lf+10
	txa
	lsr a
	clc
	adc.w #RG_ENEMY_OAM
	pha				; ct_oam(id, x, y, tile, attr, 1)
	lda.b tcc__lf+16
	pha
	lda.b tcc__lf+18
	pha
	lda.b tcc__lf+20
	pha
	lda.b tcc__lf+14
	pha
	pea.w 1
	jsl ct_oam
	tsa
	clc
	adc.w #12
	tas
	ldx.b tcc__lf+10
	bra @next
@hide:
	txa				; y byte of OAM slot 7 + i
	asl a
	clc
	adc.w #RG_ENEMY_OAM*4+1
	tay
	sep #$20
	lda.b #224
	sta.w oamMemory,y
	rep #$20
@next:
	inx
	inx
	cpx.b tcc__lf+8
	bcs @done
	jmp @slot
@done:
	rtl
.ENDS
