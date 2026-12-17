; Packed sprite writer for the linked OpenSNES street.
; cc65816 pushes six 16-bit words. At entry the return address occupies
; 1..3,S. Flip is at 4,S, palette or attributes at 6,S, tile or slot at
; 8,S, Y at 10,S, X at 12,S and sprite index at 14,S. No stack adjustment.
; Only the ordinary NMI uploads OAM. Keep its dirty flag and extent intact.

.section ".text.street_sprites" superfree
.accu 16
.index 16
big:
    rep #$30
    lda 8,s
    and #$001f
    asl a
    tax
    lda.l street_tiles,x
    bra street_put
sprite:
    rep #$30
    lda 8,s
    and #$01ff
street_put:
    sta.b tcc__r9
    lda 14,s
    cmp #128
    bcs @done
    asl a
    asl a
    tax
    ; A single unsigned range test for -31 <= X <= 255.
    lda 12,s
    clc
    adc #31
    cmp #287
    bcs @hide
    lda 10,s
    cmp #224
    beq @hide
    ; Pack tile, priority 3, palette, horizontal flip.
    lda 6,s
    and #7
    xba
    asl a
    ora.b tcc__r9
    ora #$3000
    sta.w oamMemory+2,x
    lda 4,s
    beq +
    lda.w oamMemory+2,x
    ora #$4000
    sta.w oamMemory+2,x
+   lda 14,s
    lsr a
    lsr a
    tay
    sep #$20
    .accu 8
    lda 10,s
    sta.w oamMemory+1,x
    lda 12,s
    sta.w oamMemory,x
    lda 14,s
    cmp.w oam_max_id
    bcc +
    sta.w oam_max_id
+   and #3
    tax
    lda 13,s
    beq @positive
    lda.l street_bit,x
    ora.w oamMemory+512,y
    bra @flags
@positive:
    lda.l street_clear,x
    and.w oamMemory+512,y
@flags:
    sta.w oamMemory+512,y
    lda #1
    sta.w oam_update_flag
    rep #$20
    .accu 16
@done:
    rtl
@hide:
    ; Park only Y. The other bytes must match the last visible object.
    sep #$20
    .accu 8
    lda #224
    sta.w oamMemory+1,x
    rep #$20
    .accu 16
    rtl

cap_row:
    rep #$30
    lda 12,s
    cmp #232
    bcc +
    jml clipped_row
+   lda 14,s
    lsr a
    lsr a
    tay
    ; Each strip spans four objects and can straddle two high bytes.
    ; The last strip starts at 101, so both bytes are in the table.
    lda 14,s
    and #3
    asl a
    tax
    lda.l street_strip_clear,x
    and.w oamMemory+512,y
    sta.w oamMemory+512,y
    lda 14,s
    asl a
    asl a
    tax
    lda 10,s
    xba
    and #$ff00
    ora 12,s
    sta.w oamMemory,x
    clc
    adc #8
    sta.w oamMemory+4,x
    adc #8
    sta.w oamMemory+8,x
    adc #8
    sta.w oamMemory+12,x
    lda 4,s
    bne @flipped
    lda 8,s
    ora 6,s
    sta.w oamMemory+2,x
    inc a
    sta.w oamMemory+6,x
    inc a
    sta.w oamMemory+10,x
    inc a
    sta.w oamMemory+14,x
    rtl
@flipped:
    lda 8,s
    ora 6,s
    ora #$4000
    sta.w oamMemory+14,x
    inc a
    sta.w oamMemory+10,x
    inc a
    sta.w oamMemory+6,x
    inc a
    sta.w oamMemory+2,x
    rtl

street_bit:
    .db $01,$04,$10,$40
street_clear:
    .db $fe,$fb,$ef,$bf
street_strip_clear:
    .dw $ffaa,$feab,$faaf,$eabf
street_tiles:
    .dw 0,4,8,12,64,68,72,76,128,132,136,140,192,196,200,204
    .dw 256,260,264,268,320,324,328,332,384,388,392,396,448,452,456,460
.ends
