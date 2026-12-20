; Entity hot paths for CETRAS core, in 65816 assembly (cetras/entity.h).
;
; ct_entity_think runs for every live entity on every update, and spawning
; a stage's entities shares a frame with the stage load, so these skip the
; compiler's per-access index arithmetic: one register holds the slot (Y =
; i * 2) and the other the table row (X = kind or state * 32). Same contract
; as the C declarations; arguments are 16-bit words on the stack, last
; argument nearest the return address:
;   ct_entity_spawn(kind, x, y)   8,s 6,s 4,s   returns the slot in A
;   ct_entity_enter(i, state)     6,s 4,s
;   ct_entity_think(i)            4,s
;   ct_shot_update()
; They clobber A, X, Y and tcc__lf+0..+9, like compiled code.
;
; Table field offsets are CT_K_* and CT_S_* times two; keep them in step
; with entity.h. A signed compare is "sec, sbc, bvc +, eor #$8000, +": the
; N flag is then set when the left operand is the smaller.

.DEFINE K_FLAGS 0
.DEFINE K_HP 2
.DEFINE K_HALF_W 4
.DEFINE K_HALF_H 6
.DEFINE K_BOX_DY 8
.DEFINE K_SPRITE 10
.DEFINE K_FIRE_DELAY 14
.DEFINE K_FIRE_STAGGER 16
.DEFINE K_STATE 22
.DEFINE K_VX 30

.DEFINE S_TIME 0
.DEFINE S_NEXT 2
.DEFINE S_MOVE 4
.DEFINE S_MA 6
.DEFINE S_MB 8
.DEFINE S_MC 10
.DEFINE S_MD 12
.DEFINE S_FIRE_CD 14

.SECTION ".text.ct_entity_fast" SUPERFREE
.ACCU 16
.INDEX 16

; Enter state A in slot Y (= i * 2). Clobbers A, X.
ct_entity_enter_y:
	sta.w ct_ent_state,y
	asl a
	asl a
	asl a
	asl a
	asl a
	tax
	lda.l ct_states+S_TIME,x
	sta.w ct_ent_timer,y
	lda.l ct_states+S_MOVE,x
	sta.w ct_ent_move,y
	lda.l ct_states+S_MA,x
	sta.w ct_ent_ma,y
	lda.l ct_states+S_MB,x
	sta.w ct_ent_mb,y
	lda.l ct_states+S_MC,x
	sta.w ct_ent_mc,y
	sta.w ct_ent_aux,y
	lda.l ct_states+S_MD,x
	sta.w ct_ent_md,y
	lda.l ct_states+S_FIRE_CD,x
	sta.w ct_ent_fire,y
	rts

ct_entity_enter:
	rep #$20
	lda 6,s
	asl a
	tay
	lda 4,s
	jsr ct_entity_enter_y
	rtl

ct_entity_spawn:
	rep #$20
	ldx.w #0
	ldy.w #0
@find:
	cpx.w ct_ent_n
	bcs @full
	lda.w ct_ent_live,y
	beq @found
	iny
	iny
	inx
	bra @find
@full:
	txa
	rtl
@found:
	stx.b tcc__lf+0
	lda.w #1
	sta.w ct_ent_live,y
	lda 6,s
	sta.w ct_ent_x,y
	lda 4,s
	sta.w ct_ent_y,y
	sta.w ct_ent_home_y,y
	lda.w #0
	sta.w ct_ent_flash,y
	sta.w ct_ent_vy,y
	lda 8,s
	sta.w ct_ent_kind,y
	asl a
	asl a
	asl a
	asl a
	asl a
	tax
	lda.l ct_kinds+K_HP,x
	sta.w ct_ent_hp,y
	lda.l ct_kinds+K_FLAGS,x
	sta.w ct_ent_flags,y
	lda.l ct_kinds+K_SPRITE,x
	sta.w ct_ent_sprite,y
	lda.l ct_kinds+K_HALF_W,x
	sta.w ct_ent_hw,y
	lda.l ct_kinds+K_HALF_H,x
	sta.w ct_ent_hh,y
	lda.l ct_kinds+K_BOX_DY,x
	sta.w ct_ent_dy,y
	lda.l ct_kinds+K_VX,x
	sta.w ct_ent_vx,y
	lda.b tcc__lf+0		; cd = delay + i * stagger, by adding
	sta.b tcc__lf+2
	lda.l ct_kinds+K_FIRE_DELAY,x
	dec.b tcc__lf+2
	bmi @cd
@stagger:
	clc
	adc.l ct_kinds+K_FIRE_STAGGER,x
	dec.b tcc__lf+2
	bpl @stagger
@cd:
	sta.w ct_ent_cd,y
	lda.l ct_kinds+K_STATE,x
	jsr ct_entity_enter_y
	lda.b tcc__lf+0
	rtl

; tcc__lf+0 holds x while the entity moves.
ct_entity_think:
	rep #$20
	lda 4,s
	asl a
	tay
	lda.w ct_ent_flash,y
	beq @timer
	dec a
	sta.w ct_ent_flash,y
@timer:
	lda.w ct_ent_timer,y
	beq @move
	dec a
	sta.w ct_ent_timer,y
	bne @move
	lda.w ct_ent_state,y
	asl a
	asl a
	asl a
	asl a
	asl a
	tax
	lda.l ct_states+S_NEXT,x
	jsr ct_entity_enter_y
@move:
	lda.w ct_ent_x,y
	sta.b tcc__lf+0
	lda.w ct_ent_move,y
	cmp.w #1
	beq @patrol
	cmp.w #2
	beq @bounce
	cmp.w #3
	bne +
	jmp @hop
+	cmp.w #4
	bne +
	jmp @chase
+	jmp @moved

@patrol:			; MA step mask, MB flip mask
	lda.w ct_ent_ticks
	and.w ct_ent_ma,y
	bne +
	lda.b tcc__lf+0
	clc
	adc.w ct_ent_vx,y
	sta.b tcc__lf+0
+	lda.w ct_ent_ticks
	and.w ct_ent_mb,y
	bne +
	lda.w #0
	sec
	sbc.w ct_ent_vx,y
	sta.w ct_ent_vx,y
+	jmp @moved

@bounce:			; MA step mask, MB min x, MC max x, MD speed
	lda.w ct_ent_ticks
	and.w ct_ent_ma,y
	bne +
	lda.b tcc__lf+0
	clc
	adc.w ct_ent_vx,y
	sta.b tcc__lf+0
+	lda.b tcc__lf+0		; x < min: vx = speed
	sec
	sbc.w ct_ent_mb,y
	bvc +
	eor.w #$8000
+	bpl +
	lda.w ct_ent_md,y
	sta.w ct_ent_vx,y
+	lda.w ct_ent_mc,y	; max < x: vx = -speed
	sec
	sbc.b tcc__lf+0
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.w ct_ent_md,y
	sta.w ct_ent_vx,y
+	jmp @moved

@hop:				; MA step mask, MB jump, MC period, MD gravity
	lda.w ct_ent_ticks	; tcc__lf+2 y, +4 vy, +6 |vx|
	and.w ct_ent_ma,y
	bne +
	lda.b tcc__lf+0
	clc
	adc.w ct_ent_vx,y
	sta.b tcc__lf+0
+	lda.w ct_ent_y,y
	sta.b tcc__lf+2
	lda.w ct_ent_vy,y
	sta.b tcc__lf+4
	lda.w ct_ent_aux,y
	beq @hop_ready
	dec a
	sta.w ct_ent_aux,y
	bra @hop_air
@hop_ready:
	lda.b tcc__lf+2		; jump only from the ground: y >= home
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bmi @hop_air
	lda.w ct_ent_vx,y	; face the aim point
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b tcc__lf+6
	lda.w ct_ent_aim_x
	sec
	sbc.b tcc__lf+0
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.b tcc__lf+6
	sta.b tcc__lf+6
+	lda.b tcc__lf+6
	sta.w ct_ent_vx,y
	lda.w #0
	sec
	sbc.w ct_ent_mb,y
	sta.b tcc__lf+4
	lda.w ct_ent_mc,y
	sta.w ct_ent_aux,y
@hop_air:
	lda.b tcc__lf+4		; airborne when vy != 0 or y < home
	bne @hop_fly
	lda.b tcc__lf+2
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bpl @hop_store
@hop_fly:
	lda.b tcc__lf+2
	clc
	adc.b tcc__lf+4
	sta.b tcc__lf+2
	lda.b tcc__lf+4
	clc
	adc.w ct_ent_md,y
	sta.b tcc__lf+4
	lda.b tcc__lf+2		; landed: y >= home
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bmi @hop_store
	lda.w ct_ent_home_y,y
	sta.b tcc__lf+2
	stz.b tcc__lf+4
@hop_store:
	lda.b tcc__lf+2
	sta.w ct_ent_y,y
	lda.b tcc__lf+4
	sta.w ct_ent_vy,y
	bra @moved

@chase:				; MA step mask, MD speed
	lda.w ct_ent_ticks
	and.w ct_ent_ma,y
	bne @moved
	lda.w ct_ent_aim_x
	cmp.b tcc__lf+0
	beq @moved
	sec
	sbc.b tcc__lf+0
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.w ct_ent_md,y
	bra ++
+	lda.w ct_ent_md,y
++	sta.w ct_ent_vx,y
	clc
	adc.b tcc__lf+0
	sta.b tcc__lf+0

@moved:
	lda.b tcc__lf+0
	sta.w ct_ent_x,y
	lda.w ct_ent_fire,y
	beq @done
	lda.w ct_ent_cd,y
	beq @ready
	dec a
	sta.w ct_ent_cd,y
@done:
	rtl
@ready:
	lda.w ct_ent_view_lo	; fire only when view_lo < x < view_hi
	sec
	sbc.b tcc__lf+0
	bvc +
	eor.w #$8000
+	bpl @done
	lda.b tcc__lf+0
	sec
	sbc.w ct_ent_view_hi
	bvc +
	eor.w #$8000
+	bpl @done
	lda.w ct_ent_fire,y
	sta.w ct_ent_cd,y
	lda 4,s			; ct_entity_fire(i, state * 16)
	pha
	lda.w ct_ent_state,y
	asl a
	asl a
	asl a
	asl a
	pha
	jsl ct_entity_fire
	pla
	pla
	rtl

ct_shot_update:
	rep #$20
	lda.w ct_shot_n
	beq @end
	sta.b tcc__lf+0
	ldx.w #0
@shot:
	lda.w ct_shot_live,x
	beq @next
	lda.w ct_shot_x,x
	clc
	adc.w ct_shot_vx,x
	sta.w ct_shot_x,x
	lda.w ct_shot_y,x
	clc
	adc.w ct_shot_vy,x
	sta.w ct_shot_y,x
	lda.w ct_shot_x,x	; x < lo
	sec
	sbc.w ct_shot_lo
	bvc +
	eor.w #$8000
+	bmi @kill
	lda.w ct_shot_hi	; hi < x
	sec
	sbc.w ct_shot_x,x
	bvc +
	eor.w #$8000
+	bmi @kill
	lda.w ct_shot_y,x	; y < top
	sec
	sbc.w ct_shot_top
	bvc +
	eor.w #$8000
+	bmi @kill
	lda.w ct_shot_bottom	; bottom < y
	sec
	sbc.w ct_shot_y,x
	bvc +
	eor.w #$8000
+	bpl @next
@kill:
	stz.w ct_shot_live,x
@next:
	inx
	inx
	dec.b tcc__lf+0
	bne @shot
@end:
	rtl
.ENDS
