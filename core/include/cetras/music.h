/* Phrase sequencer for the three-instrument CETRAS score format.
 *
 * A song is a list of cues (1-based; 0 is silence). Cue c starts at word
 * base[c] of the phrase table and runs steps[c] beats of period[c] updates.
 * Each beat holds three lanes (voices 0..2) of one 16-bit command: 0 rest,
 * 1 key-off, otherwise a pitch. Lane levels come from levels[0..2].
 * Cue 5 is the jingle: it plays once and holds.
 *
 * One-shot effects (ct_note) share voices 3..5 by loudness; a loud effect
 * ducks the music for 12 updates. Before ct_music_song() (a game with no
 * score), ct_note() plays the tone sample (id 0) at once instead.
 *
 * Call ct_music_frame() once per update with the cue the game wants. Pass
 * hold=1 while the screen is blanked or a transition runs: the cue keeps its
 * place but does not advance. */
#ifndef CETRAS_MUSIC_H
#define CETRAS_MUSIC_H

#define CT_CUE_JINGLE 5

extern u16 ct_music_cue, ct_music_beat, ct_music_phase, ct_music_sustained, ct_music_attacks;
extern u16 ct_music_effect; /* pitch of the effect committed this update, else 0 */

/* Loads the reed, bass and brush instruments into samples 1..3 and sets the
 * lead envelopes. Returns 0 if the APU refused. */
u16 ct_music_boot(const u8 *reed, u16 reed_size, const u8 *bass, u16 bass_size,
                  const u8 *brush, u16 brush_size);
void ct_music_song(const u8 *phrases, const u16 *base, const u16 *steps,
                   const u16 *period, const u16 *levels);
void ct_note(u16 pitch, u16 volume);
void ct_music_frame(u16 cue, u16 paused, u16 hold);
/* Copy the music and audio state into the replay telemetry slots of `t`
 * (CT_T_SFX_PITCH, CT_T_SCORE_*, CT_T_AUDIO_FAULTS). */
void ct_music_publish(u16 *t);

#endif
