/* The title menu: a cursor over a few choices (scene.menu.title.items).
 *
 * The art tool draws each choice twice, idle and under the cursor, as rows of
 * BG3 map entries: `rows` holds CONTINUE's row for when there is no save
 * (blank, or greyed), then the two rows of each item. A row is `row_bytes` long; items sit two map rows apart from `vram`.
 * `actions` holds one CT_TITLE_* nibble per item, the first in the low bits.
 *
 * ct_title_setup() records them once at boot, before the first
 * ct_title_open(). ct_title_open(saved) starts the menu each time the title
 * shows: without a save the cursor skips CONTINUE, with one it starts there.
 * Call ct_title_commit() in VBlank while the title shows; it writes only when
 * something moved. ct_session_step() runs the menu. A game that never calls
 * ct_title_setup() keeps the plain title that START leaves. */
#ifndef CETRAS_TITLE_H
#define CETRAS_TITLE_H

#define CT_TITLE_START 1
#define CT_TITLE_COOP 2     /* start with player 2 in (or as the rival) */
#define CT_TITLE_CONTINUE 3 /* load the save; skipped without one */

extern u16 ct_title_items; /* choices; 0 without a menu */
extern u16 ct_title_at;    /* the one under the cursor */

void ct_title_setup(const u8 *rows, u16 row_bytes, u16 vram, u16 actions, u16 items);
void ct_title_open(u16 saved);

/* One update of the menu on pad 1: up, down and SELECT move, START, A or B
 * choose. Returns the CT_TITLE_* chosen, else 0. */
u16 ct_title_step(void);
void ct_title_commit(void);

/* 1 when player 2 joins this update: START on pad 2, or once after
 * CT_TITLE_COOP was chosen. */
u16 ct_title_join(void);

#endif
