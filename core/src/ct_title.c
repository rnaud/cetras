#include "cetras/core.h"

u16 ct_title_items, ct_title_at;
static const u8 *title_rows;
static u16 title_row_bytes, title_vram, title_actions;
static u16 title_saved, title_dirty, title_coop;
static const u8 *letters, *letters_lent;
static u16 letters_size, letters_vram, letters_up;
static const u8 *glow;
static const u16 *sprite_tiles;
static u16 sprite_frames, sprite_attr, sprite_large, title_clock;
static s16 sprite_x, sprite_y;
static const u8 sprite_bob[8] = {0, 0, 1, 2, 2, 2, 1, 0};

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

void ct_title_letters(const u8 *tiles, u16 size, u16 vram, const u8 *lent) {
    letters = tiles;
    letters_size = size;
    letters_vram = vram;
    letters_lent = lent;
}

void ct_title_glow(const u8 *ramps) {
    glow = ramps;
}

void ct_title_sprite(const u16 *tiles, u16 frames, u16 attr, u16 large, s16 x, s16 y) {
    sprite_tiles = tiles;
    sprite_frames = frames;
    sprite_attr = attr;
    sprite_large = large;
    sprite_x = x;
    sprite_y = y;
}

void ct_title_draw(void) {
    title_clock++;
    if (!sprite_frames)
        return;
    ct_oam(0, sprite_x, sprite_y + (s16)(ct_title_at << 4) + sprite_bob[(title_clock >> 2) & 7],
           sprite_tiles[(title_clock >> 3) % sprite_frames], sprite_attr, sprite_large);
    oam_update_flag = 1; /* the kits' drawing, which sets it in play, is idle here */
}

void ct_title_commit(void) {
    u16 i, vram = title_vram, bytes = title_row_bytes;
    const u8 *row;
    if (glow && !(title_clock & 7))
        dmaCopyCGram(glow + ((title_clock >> 3) & 3) * 6, 5, 6);
    if (!title_dirty)
        return;
    title_dirty = 0;
    if (letters_size) {
        bytes += bytes;
        if (!letters_up) {
            dmaCopyVram(letters, letters_vram, letters_size);
            letters_up = 1;
        }
    }
    row = title_rows + bytes;
    for (i = 0; i < ct_title_items; i++) {
        const u8 *from = !open_item(i) ? title_rows : (i == ct_title_at ? row + bytes : row);
        dmaCopyVram(from, vram, title_row_bytes);
        if (letters_size)
            dmaCopyVram(from + title_row_bytes, vram + 32, title_row_bytes);
        row += bytes + bytes;
        vram += 64;
    }
}

void ct_title_leave(void) {
    if (!letters_up)
        return;
    letters_up = 0;
    title_dirty = 1;
    dmaCopyVram(letters_lent, letters_vram, letters_size);
}

u16 ct_title_join(void) {
    if (title_coop) {
        title_coop = 0;
        return 1;
    }
    return (pad_keys[1] & KEY_START) ? 1 : 0;
}
