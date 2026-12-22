/* title_boot(): set the title menu up from project.h (TITLE_*, written by
 * tools/ui_art.py). Include it after project.h; call it once at boot, before
 * the first ct_title_open(). It does nothing without scene.menu.title.items. */
#ifndef CETRAS_TITLE_BOOT_H
#define CETRAS_TITLE_BOOT_H

#ifdef TITLE_SPRITE_FRAMES
static const u16 title_sprite[TITLE_SPRITE_FRAMES] = {TITLE_SPRITE_TILES};
#endif

static void title_boot(void) {
#ifdef TITLE_ITEMS
    ct_title_setup(ct_titlerows, TITLE_ROW_BYTES, INTRO_ADDR + TITLE_OFFSET, TITLE_ACTIONS, TITLE_ITEMS);
#endif
#ifdef TITLE_LETTERS /* the clear screen's map is not needed on the title */
    ct_title_letters(ct_titleletters, CLEARMAP_SIZE, CLEARMAP_ADDR, ct_clearmap);
#endif
#ifdef TITLE_GLOW
    ct_title_glow(ct_titleglow);
#endif
#ifdef TITLE_SPRITE_FRAMES
    ct_title_sprite(title_sprite, TITLE_SPRITE_FRAMES, TITLE_SPRITE_ATTR, TITLE_SPRITE_LARGE,
                    TITLE_SPRITE_X, TITLE_SPRITE_Y);
#endif
}

#endif
