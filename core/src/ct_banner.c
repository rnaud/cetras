#include "cetras/core.h"

u16 ct_banner_phase;
static const u8 *banner_tiles, *banner_map, *banner_palette;
static u16 banner_size, banner_tile_vram, banner_map_vram;
static const u8 *game_tiles, *game_map;
static u16 game_size, game_map_size, game_step;

void ct_banner_setup(const u8 *tiles, u16 tiles_size, const u8 *map, const u8 *palette,
                     u16 tile_vram, u16 map_vram) {
    banner_tiles = tiles;
    banner_size = tiles_size;
    banner_map = map;
    banner_palette = palette;
    banner_tile_vram = tile_vram;
    banner_map_vram = map_vram;
    ct_banner_phase = 0;
    game_step = 0;
}

void ct_banner_game(const u8 *tiles, u16 tiles_size, const u8 *map, u16 map_size) {
    game_tiles = tiles;
    game_size = tiles_size;
    game_map = map;
    game_map_size = map_size;
}

void ct_banner_commit(void) {
    game_step = 0;
    if (!banner_size)
        return; /* no banner: the title is drawn by the game's own layers */
    if (!ct_banner_phase) {
        setScreenOff();
        REG_TM = 0x15; /* BG1, BG3 and sprites (a menu's cursor) */
        dmaCopyVram(banner_tiles, banner_tile_vram, banner_size / 2);
        ct_banner_phase = 1;
    } else if (ct_banner_phase == 1) {
        dmaCopyVram(banner_tiles + banner_size / 2, banner_tile_vram + banner_size / 4, banner_size / 2);
        dmaCopyVram(banner_map, banner_map_vram, 2048);
        dmaCopyCGram(banner_palette, 0, 256);
        ct_banner_phase = 2;
    } else if (ct_banner_phase == 2) {
        setScreenOn();
        ct_banner_phase = 3;
    }
}

u16 ct_banner_leave(const u8 *game_palette, u8 main_screen) {
    if (!ct_banner_phase) {
        ct_title_leave(); /* one call after the banner's own reload, to share out the work */
        return 0;
    }
    setScreenOff();
    REG_TM = main_screen;
    dmaCopyCGram(game_palette, 0, 256);
    ct_banner_phase = 0;
    return 1;
}

u16 ct_banner_return(const u8 *game_palette, u8 main_screen) {
    u16 reload = 0;
    if (ct_banner_phase) {
        ct_banner_leave(game_palette, main_screen);
        reload = 1;
    } else {
        ct_title_leave();
    }
    if (game_step == 1) {
        dmaCopyVram(game_tiles + game_size / 2, banner_tile_vram + game_size / 4, game_size / 2);
        dmaCopyVram(game_map, banner_map_vram, game_map_size);
        game_step = 2;
    } else if (game_step == 2) {
        setScreenOn();
        game_step = 0;
    }
    if (reload) {
        setScreenOff();
        dmaCopyVram(game_tiles, banner_tile_vram, game_size / 2);
        game_step = 1;
    }
    return game_step;
}
