#include "cetras/core.h"

void ct_game_wait(void) {
    WaitForVBlank();
}

void ct_frame_begin(void) {
    while (REG_HVBJOY & 0x80) {
    }
}
