#include "cetras/core.h"

u16 ct_title_items, ct_title_at;
static const u8 *title_rows;
static u16 title_row_bytes, title_vram, title_actions;
static u16 title_saved, title_dirty, title_coop;

static u16 action(u16 i) {
    u16 a = title_actions;
    while (i--)
        a >>= 4;
    return a & 15;
}

/* The cursor can stop here: CONTINUE needs a save. */
static u16 open_item(u16 i) {
    return title_saved || action(i) != CT_TITLE_CONTINUE;
}

void ct_title_setup(const u8 *rows, u16 row_bytes, u16 vram, u16 actions, u16 items) {
    title_rows = rows;
    title_row_bytes = row_bytes;
    title_vram = vram;
    title_actions = actions;
    ct_title_items = items;
    title_coop = 0;
}

void ct_title_open(u16 saved) {
    u16 i;
    title_saved = saved;
    title_coop = 0;
    title_dirty = 1;
    ct_title_at = 0;
    if (saved)
        for (i = 0; i < ct_title_items; i++)
            if (action(i) == CT_TITLE_CONTINUE)
                ct_title_at = i;
}

u16 ct_title_step(void) {
    u16 down = ct_pad_down[0];
    u16 at = ct_title_at;
    if (down & (KEY_START | KEY_A | KEY_B)) {
        at = action(at);
        title_coop = at == CT_TITLE_COOP;
        return at;
    }
    if (down & (KEY_DOWN | KEY_SELECT)) {
        do {
            if (++at == ct_title_items)
                at = 0;
        } while (!open_item(at));
    } else if (down & KEY_UP) {
        do {
            if (!at)
                at = ct_title_items;
            at--;
        } while (!open_item(at));
    }
    if (at != ct_title_at) {
        ct_title_at = at;
        title_dirty = 1;
        ct_sfx_now(4, 0, 0x1000, 56, 128);
    }
    return 0;
}

void ct_title_commit(void) {
    u16 i, vram = title_vram;
    const u8 *row;
    if (!title_dirty)
        return;
    title_dirty = 0;
    row = title_rows + title_row_bytes;
    for (i = 0; i < ct_title_items; i++) {
        dmaCopyVram(!open_item(i) ? title_rows : (i == ct_title_at ? row + title_row_bytes : row),
                    vram, title_row_bytes);
        row += title_row_bytes + title_row_bytes;
        vram += 64;
    }
}

u16 ct_title_join(void) {
    if (title_coop) {
        title_coop = 0;
        return 1;
    }
    return (pad_keys[1] & KEY_START) ? 1 : 0;
}
