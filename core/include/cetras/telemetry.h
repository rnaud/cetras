/* Game state the test harness reads from WRAM after every update.
 *
 * tools/play.py breaks on the frame wait (WaitForVBlank) and reads the
 * `telemetry` array, which the game defines with CT_TELEMETRY_WORDS entries.
 * Field names match tools/contract.py (SCENE_WORLD_FIELDS); replays check
 * them by name. Write only the slots a game has; the rest stay 0.
 *
 * The harness recognises this layout by the symbols `scene_events` and
 * `scene_level`, so a game using it must define both. */
#ifndef CETRAS_TELEMETRY_H
#define CETRAS_TELEMETRY_H

#define CT_TELEMETRY_WORDS 106

#define CT_T_X1 0
#define CT_T_Y1 1
#define CT_T_X2 2
#define CT_T_Y2 3
#define CT_T_CAMERA 4
#define CT_T_RESCUED 5
#define CT_T_CARD 6
#define CT_T_CLEAR 7
#define CT_T_TICKS 8
#define CT_T_PLAYERS 9
#define CT_T_PAUSED 10
#define CT_T_AUDIO 11
#define CT_T_GROUNDED 12
#define CT_T_POSE 13
#define CT_T_TITLE 14
#define CT_T_HEARTS 15
#define CT_T_DEFEATED 16
#define CT_T_SECTION 17
#define CT_T_BLOCKED 18
#define CT_T_ROOM 19
#define CT_T_TRANSITION 21
#define CT_T_BONUS 23
#define CT_T_GRADE 24
#define CT_T_STREET_X1 25
#define CT_T_STREET_X2 26
#define CT_T_STREET_CAMERA 27
#define CT_T_SPRITE_DMA 30
#define CT_T_DRAW1 32
#define CT_T_DRAW2 33
#define CT_T_COLLECTED 46
#define CT_T_UPPER_HINT 47
#define CT_T_HORIZON 48
#define CT_T_BOSS 49
#define CT_T_BOSS_HP 50
#define CT_T_BOSS_X 51
#define CT_T_SCORE_CUE 59
#define CT_T_SCORE_STEP 60
#define CT_T_SCORE_PHASE 61
#define CT_T_SCORE_MASK 62
#define CT_T_SCORE_EVENTS 63
#define CT_T_SFX_PITCH 64
#define CT_T_AUDIO_FAULTS 65
#define CT_T_EVENTS 66
#define CT_T_LIVE 67
#define CT_T_TAKEN 68
#define CT_T_LAST_ACTOR 69
#define CT_T_LAST_PLAYER 70
#define CT_T_LOST 71
#define CT_T_ENTITY 72 /* 10 x (x, y, phase) */
#define CT_T_LEVEL 102
#define CT_T_UPGRADES 103
#define CT_T_SAVED 104
#define CT_T_SHOTS_FIRED 105

#endif
