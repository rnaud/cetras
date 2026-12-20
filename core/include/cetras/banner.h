/* Illustrated title screen streamed into BG1 over three VBlanks.
 *
 * The banner borrows BG1's tile and map VRAM while the title shows. Call
 * ct_banner_commit() from VBlank on every title update; it uploads the first
 * half of the tiles (screen off, BG1+BG3 only), then the rest with the map and
 * palette, then turns the screen back on. When the title ends, call
 * ct_banner_leave(): it restores the main-screen layers and palette and
 * returns 1 if BG1 must be reloaded from the game's own tiles. */
#ifndef CETRAS_BANNER_H
#define CETRAS_BANNER_H

extern u16 ct_banner_phase; /* 0 not shown, 1-2 uploading, 3 shown */

void ct_banner_setup(const u8 *tiles, u16 tiles_size, const u8 *map, const u8 *palette,
                     u16 tile_vram, u16 map_vram);
void ct_banner_commit(void);
u16 ct_banner_leave(const u8 *game_palette, u8 main_screen);

#endif
