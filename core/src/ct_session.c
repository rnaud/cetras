#include "cetras/core.h"

u16 ct_session_step(u16 *title, u16 *paused, u16 clear, u16 hearts) {
    ct_input_frame();
    if (*title) {
        if (ct_title_items && !(pad_keys[1] & KEY_START) && !(pad_keys[0] & KEY_X)) {
            u16 chosen = ct_title_step();
            if (!chosen)
                return CT_SESSION_HOLD;
            *title = 0;
            return chosen == CT_TITLE_CONTINUE ? CT_SESSION_CONTINUE : CT_SESSION_BEGIN;
        }
        if (!(ct_pad_down[0] & KEY_START) && !(pad_keys[1] & KEY_START))
            return CT_SESSION_HOLD;
        *title = 0;
        if ((pad_keys[0] & KEY_X) || (pad_keys[1] & KEY_X))
            return CT_SESSION_CONTINUE;
        return CT_SESSION_BEGIN;
    }
    if (ct_pad_down[0] & KEY_START) {
        if (!hearts || clear)
            return CT_SESSION_RESET;
        *paused = !*paused;
        return CT_SESSION_HOLD;
    }
    if (clear || *paused || !hearts)
        return CT_SESSION_HOLD;
    return CT_SESSION_PLAY;
}
