/* Direct OAM writes. One entry per call; no allocation, no sorting.
 *
 * Coordinates are screen pixels. An entry is hidden (parked at y=224) when it
 * cannot reach the screen: x < -31, x > 255, y < -31 or y >= 224. A negative
 * x sets the entry's high X bit, so sprites slide off the left edge.
 *
 * The attribute byte is built with CT_OBJ_ATTR; bit 0 (tile bit 8) is taken
 * from the tile number. */
#ifndef CETRAS_SPRITE_H
#define CETRAS_SPRITE_H

#define CT_OBJ_HFLIP 0x40
#define CT_OBJ_VFLIP 0x80
#define CT_OBJ_ATTR(pal, prio, flips) ((u16)((((prio) & 3) << 4) | (((pal) & 7) << 1) | (flips)))

/* 32x32 sprite sheets in CETRAS are laid out as a grid of 4x4-tile slots:
 * slot n starts at tile ((n & 28) << 4) + ((n & 3) << 2). */
#define CT_SLOT_TILE(slot) ((u16)((((slot) & 28) << 4) + (((slot) & 3) << 2)))

#define CT_OAM_ENTRIES 128

void ct_oam(u16 id, s16 x, s16 y, u16 tile, u16 attr, u16 large);
/* Small-size entry with a raw attribute byte (tile bit 8 already in attr);
 * keeps the entry's size bit. Hidden off [0, 248] x [0, 224). */
void ct_oam8(u16 id, s16 x, s16 y, u8 tile, u8 attr);
void ct_oam_hide(u16 id);
/* Hide entries [first, end); nothing when first >= end. Assembly: cheaper
 * than a C loop from two entries up. */
void ct_oam_hide_range(u16 first, u16 end);
/* Park every entry below the screen and set entries [0, large) large. */
void ct_oam_park(u16 count, u16 large);

#endif
