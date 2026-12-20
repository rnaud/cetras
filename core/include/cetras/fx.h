/* Screen shake and hitstop.
 *
 * ct_shake() and ct_hitstop() keep the larger of the current and requested
 * values. Gameplay code decides what hitstop freezes: test ct_hitstop_ticks
 * at the top of the update and decrement it there.
 *
 * ct_scroll_commit() is called once in VBlank. It writes BG1/BG2 scroll,
 * jittering both while a shake runs (BG2 by half, for depth). */
#ifndef CETRAS_FX_H
#define CETRAS_FX_H

extern u16 ct_shake_ticks, ct_shake_mag, ct_hitstop_ticks;

void ct_shake(u16 ticks, u16 magnitude);
void ct_hitstop(u16 ticks);
void ct_scroll_commit(s16 bg1_x, u16 bg2_x, u16 allow_shake);

#endif
