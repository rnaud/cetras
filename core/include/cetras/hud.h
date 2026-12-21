/* The HUD layer (BG3, 32x32 map): which map page shows, and the status label.
 *
 * Labels are runs of 12 BG3 map entries (CT_HUD_LABEL_BYTES), stored one
 * after another in ROM: one per page (0 .. pages - 1), then "goal reached"
 * (pages), "game over" (pages + 1), "paused" (pages + 2), then any prompts.
 * The fixed size keeps the label address a shift-and-add in VBlank.
 * ct_hud_setup() records them and forgets what is shown. Call the other two
 * from VBlank; each writes only when its value changed. */
#ifndef CETRAS_HUD_H
#define CETRAS_HUD_H

#define CT_HUD_LABEL_BYTES 24

extern u16 ct_hud_label; /* label on screen; 0xffff after setup */
extern u16 ct_hud_shown; /* BG3 map base on screen; 0xffff after setup */

void ct_hud_setup(const u8 *labels, u16 label_vram, u16 pages);

/* Point BG3 at the map at `vram` (the title page or the play HUD). */
void ct_hud_map(u16 vram);

/* Show the label for the session's state: game over if `lost`, else paused,
 * else "goal reached" if `done`, else `page` (an area page, or a prompt). */
void ct_hud_status(u16 lost, u16 paused, u16 done, u16 page);

#endif
