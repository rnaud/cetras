#include "cetras/core.h"
#include <snes/audio.h>

u16 ct_sound, ct_audio_faults;
static u16 queued_pri, queued_voice, queued_sample, queued_pitch, queued_volume;
static s16 queued_x;

u16 ct_audio_boot(const u8 *tone, u16 tone_size) {
    ct_sound = (audioInit() == AUDIO_OK && audioLoadSample(0, tone, tone_size, 0) == AUDIO_OK);
    return ct_sound;
}

u16 ct_sample(u8 id, const u8 *brr, u16 size) {
    if (!ct_sound)
        return 0;
    if (audioLoadSample(id, brr, size, 0) != AUDIO_OK) {
        ct_audio_faults++;
        return 0;
    }
    return 1;
}

void ct_sfx_now(u16 voice, u16 sample, u16 pitch, u16 volume, s16 screen_x) {
    u16 pan;
    if (!ct_sound || !pitch)
        return;
    pan = screen_x <= 16 ? 2 : (screen_x >= 240 ? 13 : (u16)(1 + (screen_x >> 4)));
    if (pan > 14) pan = 14;
    audioPlaySampleOn((u8)voice, (u8)sample, (u8)volume, (u8)pan, pitch);
}

void ct_sfx(u16 voice, u16 sample, u16 pitch, u16 volume, s16 screen_x) {
    if (volume >= queued_pri) {
        queued_pri = volume;
        queued_voice = voice;
        queued_sample = sample;
        queued_pitch = pitch;
        queued_volume = volume;
        queued_x = screen_x;
    }
}

void ct_sfx_flush(void) {
    if (queued_pri) {
        ct_sfx_now(queued_voice, queued_sample, queued_pitch, queued_volume, queued_x);
        queued_pri = 0;
    }
}

void ct_sfx_cancel(void) {
    queued_pri = 0;
}
