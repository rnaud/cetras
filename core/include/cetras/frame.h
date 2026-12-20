/* The once-per-update wait for VBlank.
 *
 * Call ct_game_wait() exactly once per game update, after the update's work
 * and before its VBlank writes. The test harness breaks on this function to
 * read game state, so library calls that wait internally (setScreenOn, for
 * example) do not count as updates. */
#ifndef CETRAS_FRAME_H
#define CETRAS_FRAME_H

void ct_game_wait(void);

/* Spin until VBlank ends, so the next update starts on a visible scanline.
 * Use it at the top of a loop whose update is short enough to finish inside
 * VBlank, to keep exactly one update per frame. It costs a heavy update the
 * VBlank time it could otherwise have used. */
void ct_frame_begin(void);

#endif
