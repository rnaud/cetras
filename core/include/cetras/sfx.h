/* Sound effects on the SPC700 through OpenSNES audio.
 *
 * ct_sfx() queues one effect for this update; the loudest request wins and
 * ct_sfx_flush() sends it, so a busy frame costs one APU command. Pan
 * follows the effect's screen X (16 steps). Nothing plays while ct_sound is 0.
 *
 * ct_audio_boot() starts the driver and loads the tone sample into id 0;
 * ct_sample() loads further BRR samples and counts failures. */
#ifndef CETRAS_SFX_H
#define CETRAS_SFX_H

extern u16 ct_sound;        /* 1 once the driver and tone sample are loaded */
extern u16 ct_audio_faults; /* failed APU commands since boot */

u16 ct_audio_boot(const u8 *tone, u16 tone_size);
u16 ct_sample(u8 id, const u8 *brr, u16 size);
void ct_sfx(u16 voice, u16 sample, u16 pitch, u16 volume, s16 screen_x);
void ct_sfx_flush(void);
void ct_sfx_cancel(void); /* drop the queued effect without playing it */
void ct_sfx_now(u16 voice, u16 sample, u16 pitch, u16 volume, s16 screen_x);

#endif
