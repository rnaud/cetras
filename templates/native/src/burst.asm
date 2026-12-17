; Project-owned 65816 code. Read the 16-bit dash counter and set a
; two-pixel background mosaic during flight. The PPU mosaic affects only BG1, keeping the sky and HUD sharp.
.include "project.inc"
; OpenSNES DMA helpers use $4300. Reject a plan that moves their reservation.
.if CT_HW_OPENSNES_CHANNEL != 0
    .fail
.endif
.section ".text.burst" superfree
.accu 16
.index 16
burst:
    rep #$30
    lda 4,s
    beq @off
    lda #$0011
    bra @commit
@off:
    lda #$0000
@commit:
    sep #$20
    sta.l $002106
    rep #$20
    rtl
.ends
