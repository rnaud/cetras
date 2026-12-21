#include "cetras/core.h"

#ifdef CT_DEBUG
/* OpenSNES keeps these shadows of INIDISP, which is write-only. */
extern u8 console_brightness;
extern u8 console_force_blanked;
#endif

void ct_game_wait(void) {
#ifdef CT_DEBUG
    /* CPU meter: halve the brightness where the update's work ended, so every
     * scanline below that point is dimmed until VBlank. A darker band that
     * starts higher on screen means a heavier update. INIDISP is safe to
     * write mid-frame and no kit uses it for colour math, unlike COLDATA. */
    if (!console_force_blanked)
        REG_INIDISP = (console_brightness & 15) >> 1;
#endif
    WaitForVBlank();
#ifdef CT_DEBUG
    if (!console_force_blanked)
        REG_INIDISP = console_brightness & 15;
#endif
}

void ct_frame_begin(void) {
    while (REG_HVBJOY & 0x80) {
    }
}

void ct_frame_align(void) {
    while (!(REG_HVBJOY & 0x80)) {
    }
    while (REG_HVBJOY & 0x80) {
    }
}
