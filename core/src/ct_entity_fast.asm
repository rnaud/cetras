; Entity hot paths for CETRAS core, in 65816 assembly (cetras/entity.h).
;
; ct_entity_think runs for every live entity on every update, and spawning
; a stage's entities shares a frame with the stage load, so these skip the
; compiler's per-access index arithmetic: one register holds the slot (Y =
; i * 2) and the other the table row (X = kind or state * 64). Same contract
; as the C declarations; arguments are 16-bit words on the stack, last
; argument nearest the return address:
;   ct_entity_init(entities, shots)      6,s 4,s
;   ct_entity_spawn(kind, x, y)          8,s 6,s 4,s   returns the slot in A
;   ct_entity_enter(i, state)            6,s 4,s
;   ct_entity_think(i)                   4,s           returns 1 if it fired
;   ct_shot_update()
;   ct_entity_at(x, y, hw, hh, flags)    12,s 10,s 8,s 6,s 4,s   returns the slot
;   ct_shot_spawn(kind, x, y, vx, vy)    12,s 10,s 8,s 6,s 4,s   returns the slot
; They clobber A, X, Y and tcc__lf+0..+37, like compiled code.
;
; Table field offsets are CT_K_* and CT_S_* times two; keep them in step
; with entity.h. A signed compare is "sec, sbc, bvc +, eor #$8000, +": the
; N flag is then set when the left operand is the smaller.

.DEFINE ENT_MAX 12		; CT_ENT_MAX
.DEFINE SHOT_MAX 12		; CT_SHOT_MAX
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
.DEFINE K_VY 32
.DEFINE K_CLOCK 34
.DEFINE K_GRAVITY 36
.DEFINE K_LAND 38

.DEFINE S_TIME 0
.DEFINE S_NEXT 2
.DEFINE S_MOVE 4
.DEFINE S_MA 6
.DEFINE S_MB 8
.DEFINE S_MC 10
.DEFINE S_MD 12
.DEFINE S_FIRE_CD 14
.DEFINE S_VOLLEY 16
.DEFINE S_AIM 18
.DEFINE S_AIM_VY 20
.DEFINE S_AIM_LO 22
.DEFINE S_AIM_HI 24
.DEFINE S_WIND 26
.DEFINE S_TRACK_ZONE 32
.DEFINE S_TRACK_LO 34
.DEFINE S_TRACK_HI 36

.DEFINE KF_CLOCK 32
.DEFINE KF_WINDOW 128
.DEFINE KF_ALTERNATE 256
.DEFINE KF_HALF 512
.DEFINE KF_RATE 1024

.DEFINE V_MX $100
.DEFINE V_MVX $200
.DEFINE V_MY $400
.DEFINE V_AIMY $800
.DEFINE V_AXIS $1000

; Scratch in the leaf frame (tcc__lf).
.DEFINE L_X tcc__lf+0		; entity x while it moves
.DEFINE L_Y tcc__lf+2		; hop: y
.DEFINE L_VY tcc__lf+4		; hop: vy
.DEFINE L_ZONE tcc__lf+2	; seek, walk: dead zone and step of ct_entity_toward
.DEFINE L_STEP tcc__lf+4
.DEFINE L_T tcc__lf+6		; hop: |vx|; chase: temp
.DEFINE L_CLOCK tcc__lf+8	; the clock beats and flips follow
.DEFINE L_BEAT tcc__lf+10	; nonzero on a beat
.DEFINE L_SLOT tcc__lf+12	; slot * 2 (fire, chase)
.DEFINE L_AX tcc__lf+14		; fire: aim point
.DEFINE L_AY tcc__lf+16
.DEFINE L_MX tcc__lf+18		; fire: nonzero = mirror x
.DEFINE L_MY tcc__lf+20		; fire: nonzero = aim point above
.DEFINE L_AIMY tcc__lf+22	; fire: aimed vertical speed
.DEFINE L_AXIS tcc__lf+24	; fire: nonzero = aim point farther vertically
.DEFINE L_PTR tcc__lf+26	; fire: byte offset of the next shot in ct_volleys
.DEFINE L_LEFT tcc__lf+28	; fire: shots left in the volley
.DEFINE L_EY tcc__lf+30		; fire: entity y
.DEFINE L_FLAGS tcc__lf+32	; fire: the shot's CT_V_* flags
.DEFINE L_VX tcc__lf+34		; fire: shot vx, vy
.DEFINE L_SVY tcc__lf+36

.SECTION ".text.ct_entity_fast" SUPERFREE
.ACCU 16
.INDEX 16

; 1 << n for the beat test.
ct_beat_bit:
	.dw $0001, $0002, $0004, $0008, $0010, $0020, $0040, $0080
	.dw $0100, $0200, $0400, $0800, $1000, $2000, $4000, $8000

; Enter state A in slot Y (= i * 2). Clobbers A, X.
ct_entity_enter_y:
	sta.w ct_ent_state,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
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
	lda.w ct_ent_flags,y	; CT_KF_RATE: the rate set at spawn stays
	and.w #KF_RATE
	bne +
	lda.l ct_states+S_FIRE_CD,x
	sta.w ct_ent_fire,y
+	rts

ct_entity_init:
	rep #$20
	lda 6,s
	cmp.w #ENT_MAX
	bcc +
	lda.w #ENT_MAX
+	sta.w ct_ent_n
	lda 4,s
	cmp.w #SHOT_MAX
	bcc +
	lda.w #SHOT_MAX
+	sta.w ct_shot_n
	stz.w ct_shot_targets
	ldx.w #(ENT_MAX - 1) * 2
-	stz.w ct_ent_live,x
	dex
	dex
	bpl -
	ldx.w #(SHOT_MAX - 1) * 2
-	stz.w ct_shot_live,x
	dex
	dex
	bpl -
	rtl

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
	sta.w ct_ent_arg,y
	sta.w ct_ent_wind,y
	lda 8,s
	sta.w ct_ent_kind,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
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
	lda.l ct_kinds+K_FLAGS,x	; odd slots of alternating kinds start reversed
	and.w #KF_ALTERNATE
	beq +
	lda.b tcc__lf+0
	lsr a
	bcc +
	lda.w #0
	sec
	sbc.l ct_kinds+K_VX,x
	bra ++
+	lda.l ct_kinds+K_VX,x
++	sta.w ct_ent_vx,y
	lda.l ct_kinds+K_VY,x
	sta.w ct_ent_vy,y
	lda.l ct_kinds+K_CLOCK,x	; clock = i * K_CLOCK, by adding
	beq @clock
	lda.b tcc__lf+0
	sta.b tcc__lf+2
	lda.w #0
	dec.b tcc__lf+2
	bmi @clock
@clock_step:
	clc
	adc.l ct_kinds+K_CLOCK,x
	dec.b tcc__lf+2
	bpl @clock_step
@clock:
	sta.w ct_ent_clock,y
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
	jsr ct_entity_enter_y	; leaves X on the state's row
	lda.l ct_states+S_FIRE_CD,x
	sta.w ct_ent_fire,y
	lda.b tcc__lf+0
	rtl

ct_entity_think:
	rep #$20
	lda 4,s
	asl a
	tay
	lda.w ct_ent_clock,y
	inc a
	sta.w ct_ent_clock,y
	lda.w ct_ent_flash,y
	beq @timer
	dec a
	sta.w ct_ent_flash,y
@timer:
	lda.w ct_ent_timer,y
	beq @clock
	dec a
	sta.w ct_ent_timer,y
	bne @clock
	lda.w ct_ent_state,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
	tax
	lda.l ct_states+S_NEXT,x
	jsr ct_entity_enter_y
@clock:
	lda.w ct_ent_wind,y	; winding up: no movement, then the volley
	beq +
	jmp ct_entity_wind
+	lda.w ct_ent_flags,y
	and.w #KF_CLOCK
	beq +
	lda.w ct_ent_clock,y
	bra ++
+	lda.w ct_ent_ticks
++	sta.b L_CLOCK
	and.w #15
	asl a
	tax
	lda.l ct_beat_bit,x
	and.w ct_ent_ma,y
	sta.b L_BEAT
	lda.w ct_ent_x,y
	sta.b L_X
	lda.w ct_ent_move,y
	asl a
	tax
	jmp (ct_entity_modes,x)

ct_entity_modes:
	.dw ct_entity_moved, ct_entity_patrol, ct_entity_bounce, ct_entity_hop
	.dw ct_entity_chase, ct_entity_advance, ct_entity_seek, ct_entity_walk
	.dw ct_entity_sine, ct_entity_glide, ct_entity_steer

; The CT_MOVE_SINE wave: 16 steps of a sine of height 16.
ct_sine16:
	.dw 0, 6, 11, 14, 16, 14, 11, 6, 0, -6, -11, -14, -16, -14, -11, -6

; x step codes for CT_MOVE_SINE, from vx in A (Y = slot): 0 vx, 1 vx one
; slower (toward 0) when |vx| > 1, 2 one pixel in the direction of vx, 3 none.
ct_entity_step:
	.dw @vx, @ease, @one, @none
@ease:
	lda.w ct_ent_vx,y
	bmi +
	cmp.w #2
	bcc @got
	dec a
	rts
+	cmp.w #$FFFF
	beq @got
	inc a
	rts
@one:
	lda.w ct_ent_vx,y
	bmi +
	lda.w #1
	rts
+	lda.w #$FFFF
	rts
@none:
	lda.w #0
	rts
@vx:
	lda.w ct_ent_vx,y
@got:
	rts

ct_entity_sine:			; MA beat, MB rate, MC height shift, MD step codes
	lda.w ct_ent_md,y	; on a beat the low byte's code, else the high byte's
	ldx.b L_BEAT
	bne +
	xba
+	and.w #3
	asl a
	tax
	jsr (ct_entity_step,x)
	clc
	adc.b L_X
	sta.b L_X
	lda.b L_CLOCK		; y = home + sine[(clock >> MB) & 15] >> MC
	ldx.w ct_ent_mb,y
	beq +
-	lsr a
	dex
	bne -
+	and.w #15
	asl a
	tax
	lda.l ct_sine16,x
	ldx.w ct_ent_mc,y
	beq +
-	cmp.w #$8000
	ror a
	dex
	bne -
+	clc
	adc.w ct_ent_home_y,y
	sta.w ct_ent_y,y
	jmp ct_entity_moved

ct_entity_glide:		; MA beat: x += vx, y += vy
	lda.b L_BEAT
	bne +
	jmp ct_entity_moved
+	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X
	lda.w ct_ent_y,y
	clc
	adc.w ct_ent_vy,y
	sta.w ct_ent_y,y
	jmp ct_entity_moved

ct_entity_steer:		; MA beat: x += vx; MB lead, MC dead zone
	lda.b L_BEAT
	bne +
	jmp ct_entity_moved
+	jsr ct_entity_aim	; the nearer aim point, before moving
	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X
	sec			; steer only while more than MB ahead of it in x
	sbc.b L_AX
	sec
	sbc.w ct_ent_mb,y
	bvc +
	eor.w #$8000
+	bmi @done
	beq @done
	lda.w ct_ent_mc,y
	sta.b L_ZONE
	lda.w #1
	sta.b L_STEP
	lda.b L_AY
	sec
	sbc.w ct_ent_y,y
	jsr ct_entity_toward
	clc
	adc.w ct_ent_y,y
	sta.w ct_ent_y,y
@done:
	jmp ct_entity_moved

ct_entity_wind:
	dec a
	sta.w ct_ent_wind,y
	beq +
	lda.w #0
	rtl
+	lda.w ct_ent_x,y
	sta.b L_X
	lda.w ct_ent_fire,y
	sta.w ct_ent_cd,y
	jsr ct_entity_fire_y
	lda.w #1
	rtl

; A = distance to the target on one axis: A = L_STEP when it is above
; L_ZONE, -L_STEP when below -L_ZONE, else 0. Clobbers L_T.
ct_entity_toward:
	sta.b L_T
	sec
	sbc.b L_ZONE
	bvc +
	eor.w #$8000
+	bmi +
	beq +
	lda.b L_STEP
	rts
+	lda.b L_ZONE
	clc
	adc.b L_T
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.b L_STEP
	rts
+	lda.w #0
	rts

ct_entity_seek:			; MA beat, MC dead zone, MD speed: x, then y
	lda.b L_BEAT
	bne +
	jmp ct_entity_moved
+	lda.w ct_ent_mc,y
	sta.b L_ZONE
	lda.w ct_ent_md,y
	sta.b L_STEP
	lda.w ct_ent_aim_x
	sec
	sbc.b L_X
	jsr ct_entity_toward
	clc
	adc.b L_X
	sta.b L_X
	lda.w ct_ent_aim_y
	sec
	sbc.w ct_ent_y,y
	jsr ct_entity_toward
	clc
	adc.w ct_ent_y,y
	sta.w ct_ent_y,y
	jmp ct_entity_moved

ct_entity_walk:			; MA beat, MB min x, MC max x, MD speed; CT_S_TRACK_*
	lda.b L_BEAT
	bne +
	jmp ct_entity_moved
+	lda.w ct_ent_vx,y	; nx = x + speed in the direction of vx
	bmi +
	lda.w ct_ent_md,y
	bra ++
+	lda.w #0
	sec
	sbc.w ct_ent_md,y
++	clc
	adc.b L_X
	sta.b L_T
	sec			; nx < min or max < nx: turn, else move
	sbc.w ct_ent_mb,y
	bvc +
	eor.w #$8000
+	bmi @turn
	lda.w ct_ent_mc,y
	sec
	sbc.b L_T
	bvc +
	eor.w #$8000
+	bmi @turn
	lda.b L_T
	sta.b L_X
	bra @track
@turn:
	lda.w #0
	sec
	sbc.w ct_ent_vx,y
	sta.w ct_ent_vx,y
@track:
	lda.w ct_ent_state,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
	tax
	lda.l ct_states+S_TRACK_HI,x
	beq @done
	lda.l ct_states+S_TRACK_ZONE,x
	sta.b L_ZONE
	lda.w #1
	sta.b L_STEP
	lda.w ct_ent_aim_y
	sec
	sbc.w ct_ent_y,y
	jsr ct_entity_toward
	clc
	adc.w ct_ent_y,y
	sta.b L_T
	sec			; keep within [lo, hi]
	sbc.l ct_states+S_TRACK_LO,x
	bvc +
	eor.w #$8000
+	bmi @done
	lda.l ct_states+S_TRACK_HI,x
	sec
	sbc.b L_T
	bvc +
	eor.w #$8000
+	bmi @done
	lda.b L_T
	sta.w ct_ent_y,y
@done:
	jmp ct_entity_moved

ct_entity_patrol:		; MA beat, MB flip mask
	lda.b L_BEAT
	beq +
	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X
+	lda.b L_CLOCK
	and.w ct_ent_mb,y
	bne +
	lda.w #0
	sec
	sbc.w ct_ent_vx,y
	sta.w ct_ent_vx,y
+	jmp ct_entity_moved

ct_entity_bounce:		; MA beat, MB min x, MC max x, MD speed
	lda.b L_BEAT
	beq +
	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X
+	lda.b L_X		; x < min: vx = speed
	sec
	sbc.w ct_ent_mb,y
	bvc +
	eor.w #$8000
+	bpl +
	lda.w ct_ent_md,y
	sta.w ct_ent_vx,y
+	lda.w ct_ent_mc,y	; max < x: vx = -speed
	sec
	sbc.b L_X
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.w ct_ent_md,y
	sta.w ct_ent_vx,y
+	jmp ct_entity_moved

ct_entity_hop:			; MA beat, MB jump, MC period, MD gravity
	lda.b L_BEAT
	beq +
	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X
+	lda.w ct_ent_y,y
	sta.b L_Y
	lda.w ct_ent_vy,y
	sta.b L_VY
	lda.w ct_ent_aux,y
	beq @ready
	dec a
	sta.w ct_ent_aux,y
	bra @air
@ready:
	lda.b L_Y		; jump only from the ground: y >= home
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bmi @air
	lda.w ct_ent_vx,y	; face the aim point
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b L_T
	lda.w ct_ent_aim_x
	sec
	sbc.b L_X
	bvc +
	eor.w #$8000
+	bpl +
	lda.w #0
	sec
	sbc.b L_T
	sta.b L_T
+	lda.b L_T
	sta.w ct_ent_vx,y
	lda.w #0
	sec
	sbc.w ct_ent_mb,y
	sta.b L_VY
	lda.w ct_ent_mc,y
	sta.w ct_ent_aux,y
@air:
	lda.b L_VY		; airborne when vy != 0 or y < home
	bne @fly
	lda.b L_Y
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bpl @store
@fly:
	lda.b L_Y
	clc
	adc.b L_VY
	sta.b L_Y
	lda.b L_VY
	clc
	adc.w ct_ent_md,y
	sta.b L_VY
	lda.b L_Y		; landed: y >= home
	sec
	sbc.w ct_ent_home_y,y
	bvc +
	eor.w #$8000
+	bmi @store
	lda.w ct_ent_home_y,y
	sta.b L_Y
	stz.b L_VY
@store:
	lda.b L_Y
	sta.w ct_ent_y,y
	lda.b L_VY
	sta.w ct_ent_vy,y
	jmp ct_entity_moved

ct_entity_chase:		; MA beat, MB apart, MC dead zone, MD speed
	lda.b L_BEAT
	beq @apart
	lda.w ct_ent_aim_x	; d = aim - x
	sec
	sbc.b L_X
	sta.b L_T
	sec			; d > zone: right
	sbc.w ct_ent_mc,y
	bvc +
	eor.w #$8000
+	bmi +
	beq +
	lda.w ct_ent_md,y
	bra @step
+	lda.w ct_ent_mc,y	; d < -zone: left
	clc
	adc.b L_T
	bvc +
	eor.w #$8000
+	bpl @apart
	lda.w #0
	sec
	sbc.w ct_ent_md,y
@step:
	sta.w ct_ent_vx,y
	clc
	adc.b L_X
	sta.b L_X
@apart:
	lda.w ct_ent_mb,y
	bne +
	jmp ct_entity_moved
+	sty.b L_SLOT
	tyx
	bra @next
@pair:				; X = j * 2
	lda.w ct_ent_live,x
	and.w #5
	cmp.w #1
	bne @next
	lda.w ct_ent_kind,x
	cmp.w ct_ent_kind,y
	bne @next
	lda.b L_X		; sd = x(i) - x(j)
	sec
	sbc.w ct_ent_x,x
	bpl @right
	clc			; -apart <= sd < 0: i left, j right
	adc.w ct_ent_mb,y
	bmi @next
	dec.b L_X
	inc.w ct_ent_x,x
	bra @next
@right:
	cmp.w ct_ent_mb,y	; 0 <= sd <= apart: i right, j left
	beq +
	bcs @next
+	inc.b L_X
	dec.w ct_ent_x,x
@next:
	inx
	inx
	txa
	lsr a
	cmp.w ct_ent_n
	bcc @pair
	ldy.b L_SLOT
	jmp ct_entity_moved

ct_entity_advance:		; MA beat, MB range
	lda.b L_BEAT
	beq ct_entity_moved
	lda.w ct_ent_vx,y
	bmi @left
	lda.w ct_ent_aim_x	; vx > 0: aim - x > range
	sec
	sbc.b L_X
	bra @check
@left:
	lda.b L_X		; vx < 0: x - aim > range
	sec
	sbc.w ct_ent_aim_x
@check:
	sec
	sbc.w ct_ent_mb,y
	bvc +
	eor.w #$8000
+	bmi ct_entity_moved
	beq ct_entity_moved
	lda.b L_X
	clc
	adc.w ct_ent_vx,y
	sta.b L_X

ct_entity_moved:
	lda.b L_X
	sta.w ct_ent_x,y
	lda.w ct_ent_fire,y
	beq @idle
	lda.w ct_ent_flags,y
	and.w #KF_WINDOW
	bne @window
	lda.w ct_ent_cd,y	; the cooldown runs, then waits for the window
	beq @ready
	dec a
	sta.w ct_ent_cd,y
@idle:
	lda.w #0
	rtl
@ready:
	jsr ct_entity_in_view
	bcc @idle
	bra @shoot
@window:			; the cooldown runs only inside the window
	jsr ct_entity_in_view
	bcc @idle
	lda.w ct_ent_cd,y
	dec a
	sta.w ct_ent_cd,y
	bne @idle
@shoot:
	lda.w ct_ent_state,y	; a wind-up first?
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
	tax
	lda.l ct_states+S_WIND,x
	beq +
	sta.w ct_ent_wind,y
	lda.w #0
	rtl
+	lda.w ct_ent_fire,y
	sta.w ct_ent_cd,y
	jsr ct_entity_fire_y
	lda.w #1
	rtl

; Carry set when view_lo < L_X < view_hi.
ct_entity_in_view:
	lda.w ct_ent_view_lo
	sec
	sbc.b L_X
	bvc +
	eor.w #$8000
+	bpl @out
	lda.b L_X
	sec
	sbc.w ct_ent_view_hi
	bvc +
	eor.w #$8000
+	bpl @out
	sec
	rts
@out:
	clc
	rts

; Fire the volley of slot Y's state from (L_X, ct_ent_y). Clobbers A, X, Y.
; L_AX, L_AY = the aim point nearer to L_X in x (the first on a tie; the
; first alone unless ct_ent_aims >= 2). Clobbers A, L_T.
ct_entity_aim:
	lda.w ct_ent_aim_x
	sta.b L_AX
	lda.w ct_ent_aim_y
	sta.b L_AY
	lda.w ct_ent_aims
	cmp.w #2
	bcc @done
	lda.w ct_ent_aim_x
	sec
	sbc.b L_X
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b L_T
	lda.w ct_ent_aim2_x
	sec
	sbc.b L_X
	bpl +
	eor.w #$FFFF
	inc a
+	cmp.b L_T
	bcs @done
	lda.w ct_ent_aim2_x
	sta.b L_AX
	lda.w ct_ent_aim2_y
	sta.b L_AY
@done:
	rts

ct_entity_fire_y:
	sty.b L_SLOT
	lda.w ct_ent_y,y
	sta.b L_EY
	jsr ct_entity_aim
	lda.w ct_ent_state,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
	tax
	stz.b L_MX		; mirror x by CT_S_AIM
	lda.l ct_states+S_AIM,x
	beq @target
	cmp.w #1
	beq @left
	cmp.w #3
	bne @my
	lda.w ct_ent_vx,y	; facing: vx < 0
	bpl @my
	bra @left
@target:
	lda.b L_AX		; target: aim x < x
	sec
	sbc.b L_X
	bvc +
	eor.w #$8000
+	bpl @my
@left:
	inc.b L_MX
@my:
	stz.b L_MY		; aim point above: aim y < y
	lda.b L_AY
	sec
	sbc.b L_EY
	sta.b L_T
	bvc +
	eor.w #$8000
+	bpl +
	inc.b L_MY
+	stz.b L_AIMY		; aimed vy: aim y > y + HI down, aim y < y + LO up
	lda.b L_T
	sec
	sbc.l ct_states+S_AIM_HI,x
	bvc +
	eor.w #$8000
+	bmi +
	beq +
	lda.l ct_states+S_AIM_VY,x
	sta.b L_AIMY
	bra @axis
+	lda.b L_T
	sec
	sbc.l ct_states+S_AIM_LO,x
	bvc +
	eor.w #$8000
+	bpl @axis
	lda.w #0
	sec
	sbc.l ct_states+S_AIM_VY,x
	sta.b L_AIMY
@axis:
	lda.b L_T		; |aim dy| > |aim dx|: vertical axis
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b L_AXIS
	lda.b L_AX
	sec
	sbc.b L_X
	bpl +
	eor.w #$FFFF
	inc a
+	sec
	sbc.b L_AXIS
	bvc +
	eor.w #$8000
+	stz.b L_AXIS
	bpl +
	inc.b L_AXIS
+	lda.l ct_states+S_VOLLEY,x
	asl a
	tax
	lda.l ct_volleys,x
	bne +
	jmp @done
+	sta.b L_LEFT
	inx
	inx
	stx.b L_PTR
	ldy.w #0
@shot:
	tya			; next free projectile slot
	lsr a
	cmp.w ct_shot_n
	bcc +
	ldy.b L_SLOT
	rts
+
	lda.w ct_shot_live,y
	beq @free
	iny
	iny
	bra @shot
@free:
	ldx.b L_PTR
	lda.l ct_volleys+6,x	; vx
	sta.b L_VX
	lda.l ct_volleys+8,x	; vy
	sta.b L_SVY
	lda.l ct_volleys,x
	sta.b L_FLAGS
	and.w #V_AXIS
	beq @plain
	lda.b L_AXIS
	beq @plain
	lda.b L_VX		; vertical axis: vy = vx toward the aim point
	ldx.b L_MY
	beq +
	eor.w #$FFFF
	inc a
+	sta.b L_SVY
	stz.b L_VX
	ldx.b L_PTR
	lda.l ct_volleys+2,x
	bra @dx
@plain:
	lda.b L_MX
	beq @nomx
	lda.b L_FLAGS
	and.w #V_MX|V_MVX|V_AXIS
	beq @nomx
	lda.w #0
	sec
	sbc.b L_VX
	sta.b L_VX
	lda.b L_FLAGS
	and.w #V_MX
	beq @nomx
	lda.w #0
	sec
	sbc.l ct_volleys+2,x
	bra @dx
@nomx:
	lda.l ct_volleys+2,x
@dx:
	clc
	adc.b L_X
	sta.w ct_shot_x,y
	lda.l ct_volleys+4,x	; dy, mirrored with vy when the aim point is above
	sta.b L_T
	lda.b L_MY
	beq @y
	lda.b L_FLAGS
	and.w #V_MY
	beq @y
	lda.w #0
	sec
	sbc.b L_T
	sta.b L_T
	lda.w #0
	sec
	sbc.b L_SVY
	sta.b L_SVY
@y:
	lda.b L_T
	clc
	adc.b L_EY
	sta.w ct_shot_y,y
	lda.b L_FLAGS
	and.w #V_AIMY
	beq +
	lda.b L_SVY
	clc
	adc.b L_AIMY
	sta.b L_SVY
+	lda.b L_VX
	sta.w ct_shot_vx,y
	lda.b L_SVY
	sta.w ct_shot_vy,y
	txa
	clc
	adc.w #10
	sta.b L_PTR
	lda.b L_FLAGS
	and.w #$FF
	jsr ct_shot_take_y
	dec.b L_LEFT
	beq @done
	jmp @shot
@done:
	ldy.b L_SLOT
	rts

; Fill projectile slot Y with kind A (position and velocity already set).
; Clobbers A, X.
ct_shot_take_y:
	sta.w ct_shot_kind,y
	xba			; * 64 (rows are below 256)
	lsr a
	lsr a
	tax
	lda.w #1
	sta.w ct_shot_live,y
	lda.l ct_kinds+K_HALF_W,x
	sta.w ct_shot_hw,y
	lda.l ct_kinds+K_HALF_H,x
	sta.w ct_shot_hh,y
	lda.l ct_kinds+K_BOX_DY,x
	sta.w ct_shot_dy,y
	lda.l ct_kinds+K_SPRITE,x
	sta.w ct_shot_sprite,y
	lda.l ct_kinds+K_GRAVITY,x
	sta.w ct_shot_gravity,y
	lda.l ct_kinds+K_LAND,x
	sta.w ct_shot_land,y
	lda.l ct_kinds+K_FLAGS,x
	and.w #KF_HALF
	sta.w ct_shot_half,y
	lda.w #0
	sta.w ct_shot_fx,y
	sta.w ct_shot_fy,y
	rts

ct_shot_spawn:
	rep #$20
	ldy.w #0
	ldx.w #0
@find:
	cpx.w ct_shot_n
	bcs @full
	lda.w ct_shot_live,y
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
	lda 10,s
	sta.w ct_shot_x,y
	lda 8,s
	sta.w ct_shot_y,y
	lda 6,s
	sta.w ct_shot_vx,y
	lda 4,s
	sta.w ct_shot_vy,y
	lda 12,s
	jsr ct_shot_take_y
	lda.b tcc__lf+0
	rtl

; First slot, in slot order, that is live (not held), has any of `flags`
; and whose hitbox touches the box at (x, y) with half-size (hw, hh), as
; CT_ENT_TOUCH tests it; ct_ent_n if none.
ct_entity_at:
	rep #$20
	lda.w ct_ent_n
	asl a
	sta.b tcc__lf+2
	ldx.w #0
@slot:
	cpx.b tcc__lf+2
	bcs @none
	lda.w ct_ent_live,x	; live, not held (held slots are exactly 4)
	lsr a
	bcc @next
	lda 12,s		; |x - ent x| <= hw + ent hw
	sec
	sbc.w ct_ent_x,x
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b tcc__lf+0
	lda 8,s
	clc
	adc.w ct_ent_hw,x
	cmp.b tcc__lf+0
	bcc @next
	lda.w ct_ent_flags,x
	and 4,s
	beq @next
	lda.w ct_ent_y,x	; |y - (ent y + dy)| <= hh + ent hh
	clc
	adc.w ct_ent_dy,x
	sta.b tcc__lf+0
	lda 10,s
	sec
	sbc.b tcc__lf+0
	bpl +
	eor.w #$FFFF
	inc a
+	sta.b tcc__lf+0
	lda 6,s
	clc
	adc.w ct_ent_hh,x
	cmp.b tcc__lf+0
	bcs @hit
@next:
	inx
	inx
	bra @slot
@hit:
	txa
	lsr a
	rtl
@none:
	lda.w ct_ent_n
	rtl

ct_shot_update:
	rep #$20
	stz.w ct_shot_events
	lda.w ct_shot_n
	bne +
	rtl
+	sta.b tcc__lf+0
	lda.w ct_shot_targets
	asl a
	sta.b tcc__lf+4
	lda.w ct_ent_ticks	; the gravity beat bit
	and.w #15
	asl a
	tax
	lda.l ct_beat_bit,x
	sta.b tcc__lf+2
	ldx.w #0
@shot:
	lda.w ct_shot_live,x
	cmp.w #1
	beq +
	jmp @next
+	lda.w ct_shot_half,x
	bne @half
	lda.w ct_shot_x,x
	clc
	adc.w ct_shot_vx,x
	sta.w ct_shot_x,x
	lda.w ct_shot_y,x
	clc
	adc.w ct_shot_vy,x
	sta.w ct_shot_y,x
	bra @moved
@half:				; half pixels: (2 x + fx + vx) >> 1, fx the bit shifted out
	lda.w ct_shot_x,x
	asl a
	ora.w ct_shot_fx,x
	clc
	adc.w ct_shot_vx,x
	cmp.w #$8000
	ror a
	sta.w ct_shot_x,x
	lda.w #0
	rol a
	sta.w ct_shot_fx,x
	lda.w ct_shot_y,x
	asl a
	ora.w ct_shot_fy,x
	clc
	adc.w ct_shot_vy,x
	cmp.w #$8000
	ror a
	sta.w ct_shot_y,x
	lda.w #0
	rol a
	sta.w ct_shot_fy,x
@moved:
	lda.w ct_shot_gravity,x
	and.b tcc__lf+2
	beq +
	inc.w ct_shot_vy,x
+	lda.w ct_shot_land,x	; landed: y >= land
	beq @bounds
	lda.w ct_shot_y,x
	sec
	sbc.w ct_shot_land,x
	bvc +
	eor.w #$8000
+	bmi @bounds
	lda.w #2
	sta.w ct_shot_live,x
	inc.w ct_shot_events
	jmp @next
@bounds:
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
+	bpl @targets
@kill:
	stz.w ct_shot_live,x
	bra @next
@targets:
	ldy.w #0
@target:
	cpy.b tcc__lf+4
	bcs @next
	lda.w ct_shot_y,x	; tlo <= y
	sec
	sbc.w ct_shot_tlo,y
	bvc +
	eor.w #$8000
+	bmi @miss
	lda.w ct_shot_thi,y	; y <= thi
	sec
	sbc.w ct_shot_y,x
	bvc +
	eor.w #$8000
+	bmi @miss
	lda.w ct_shot_tx,y	; tx - hw <= x
	sec
	sbc.w ct_shot_hw,x
	sta.b tcc__lf+6
	lda.w ct_shot_x,x
	sec
	sbc.b tcc__lf+6
	bvc +
	eor.w #$8000
+	bmi @miss
	lda.w ct_shot_tx,y	; x <= tx + hw
	clc
	adc.w ct_shot_hw,x
	sec
	sbc.w ct_shot_x,x
	bvc +
	eor.w #$8000
+	bmi @miss
	tya
	lsr a
	clc
	adc.w #3
	sta.w ct_shot_live,x
	inc.w ct_shot_events
	bra @next
@miss:
	iny
	iny
	bra @target
@next:
	inx
	inx
	dec.b tcc__lf+0
	beq +
	jmp @shot
+	rtl
.ENDS
