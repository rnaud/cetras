#include "cetras/core.h"

u16 ct_rng_state = 0x2c4f;

/* x * 5 + 0x3619, written as a shift and two adds (no multiply). */
u16 ct_rng(void) {
    ct_rng_state = (u16)((ct_rng_state << 2) + ct_rng_state + 0x3619);
    return ct_rng_state;
}
