#include "cetras/core.h"

u16 ct_pad_now[CT_PADS];
u16 ct_pad_down[CT_PADS];

void ct_input_frame(void) {
    u16 keys;
    keys = pad_keys[0];
    ct_pad_down[0] = keys & ~ct_pad_now[0];
    ct_pad_now[0] = keys;
    keys = pad_keys[1];
    ct_pad_down[1] = keys & ~ct_pad_now[1];
    ct_pad_now[1] = keys;
}
