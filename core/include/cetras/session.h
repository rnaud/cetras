/* Session flow: the title, START, pause, and the screens that hold play.
 *
 * Call ct_session_step() at the top of every update in place of
 * ct_input_frame(); it reads the pads, then applies START:
 *
 * - On the title, a new START press on pad 1, or START held on pad 2,
 *   clears *title and returns CT_SESSION_BEGIN, or CT_SESSION_CONTINUE when
 *   X is held on either pad (the player asks for the saved game).
 *   With a title menu (title.h) pad 1 picks a choice instead, and the
 *   code says which; pad 2's START and X + START still work.
 * - In play, a new START press on pad 1 toggles *paused and holds, or
 *   returns CT_SESSION_RESET on the game-over (hearts == 0) and clear
 *   screens.
 * - Otherwise the update holds while clear, paused or out of hearts.
 *
 * BEGIN and CONTINUE do not check the hold conditions: the title shows a
 * freshly reset stage, so the update runs (after the game sets up the stage
 * or loads the save). */
#ifndef CETRAS_SESSION_H
#define CETRAS_SESSION_H

#define CT_SESSION_PLAY 0     /* run the update */
#define CT_SESSION_BEGIN 1    /* the title ended this update; run it */
#define CT_SESSION_CONTINUE 2 /* the title ended with X held; load the save, run */
#define CT_SESSION_HOLD 3     /* no update: title, pause, game over or clear */
#define CT_SESSION_RESET 4    /* START on game over or clear: restart, no update */

u16 ct_session_step(u16 *title, u16 *paused, u16 clear, u16 hearts);

#endif
