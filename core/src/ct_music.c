#include "cetras/core.h"
#include <snes/audio.h>

u16 ct_music_cue, ct_music_beat, ct_music_phase, ct_music_sustained, ct_music_attacks;
u16 ct_music_effect;

static const u8 *song_phrases;
static const u16 *song_base, *song_steps, *song_period, *song_levels;
static u16 effect_pitch, effect_level, was_paused, duck, has_song;

u16 ct_music_boot(const u8 *reed, u16 reed_size, const u8 *bass, u16 bass_size,
                  const u8 *brush, u16 brush_size) {
    if (audioLoadSample(1, reed, reed_size, 0) != AUDIO_OK ||
        audioLoadSample(2, bass, bass_size, 0) != AUDIO_OK ||
        audioLoadSample(3, brush, brush_size, 0) != AUDIO_OK)
        return 0;
    if (audioSetADSR(0, 12, 5, 5, 10) != AUDIO_OK ||
        audioSetADSR(1, 14, 6, 3, 16) != AUDIO_OK)
        return 0;
    return 1;
}

void ct_music_song(const u8 *phrases, const u16 *base, const u16 *steps,
                   const u16 *period, const u16 *levels) {
    song_phrases = phrases;
    song_base = base;
    song_steps = steps;
    song_period = period;
    song_levels = levels;
    has_song = 1;
}

void ct_note(u16 pitch, u16 volume) {
    if (!has_song) {
        /* No score owns the voices: play the tone sample at once. */
        if (ct_sound && pitch)
            audioPlaySampleEx(0, (u8)volume, AUDIO_PAN_CENTER, pitch);
        return;
    }
    if (pitch && volume >= effect_level) {
        effect_pitch = pitch;
        effect_level = volume;
    }
}

static void key_off(u16 mask) {
    if (ct_sound && audioStopVoices(mask) != AUDIO_OK)
        ct_audio_faults++;
    ct_music_sustained &= ~mask;
}

static void strike(u16 voice, u16 sample, u16 level, u16 pitch) {
    if (ct_sound && audioPlaySampleOn(voice, sample, level, 8, pitch) != voice)
        ct_audio_faults++;
}

static void commit_effect(void) {
    u16 voice;
    if (!effect_level)
        return;
    voice = effect_level >= 96 ? 5 : (effect_level >= 62 ? 4 : 3);
    if (voice == 5) {
        duck = 12;
        if (ct_music_sustained & 1)
            key_off(1);
    }
    strike(voice, 0, effect_level, effect_pitch);
    ct_music_effect = effect_pitch;
    effect_level = 0;
}

static void lane(void) {
    u16 pos, command, mask, level;
    pos = song_base[ct_music_cue] + ct_music_beat * 6 + ct_music_phase * 2;
    command = song_phrases[pos];
    command |= (u16)song_phrases[pos + 1] << 8;
    if (!command)
        return;
    mask = 1u << ct_music_phase;
    if (command == 1) {
        if (ct_music_sustained & mask)
            key_off(mask);
        return;
    }
    level = song_levels[ct_music_phase];
    if (duck && level > 1)
        level >>= 1;
    strike(ct_music_phase, ct_music_phase + 1, level, command);
    if (ct_music_phase < 2)
        ct_music_sustained |= mask;
    ct_music_attacks++;
}

void ct_music_frame(u16 cue, u16 paused, u16 hold) {
    ct_music_effect = 0;
    if (paused) {
        if (!was_paused)
            key_off(63);
        was_paused = 1;
        effect_level = 0;
        return;
    }
    was_paused = 0;
    if (duck)
        duck--;
    if (ct_music_cue != cue) {
        if (ct_music_cue)
            key_off(7);
        ct_music_cue = cue;
        ct_music_beat = ct_music_phase = ct_music_attacks = duck = 0;
    }
    commit_effect();
    if (!ct_music_cue || hold)
        return;
    if (ct_music_beat == song_steps[ct_music_cue]) {
        if (ct_music_cue == CT_CUE_JINGLE) {
            if (ct_music_sustained)
                key_off(7);
            return;
        }
        ct_music_beat = 0;
    }
    if (ct_music_phase < 3)
        lane();
    if (++ct_music_phase == song_period[ct_music_cue]) {
        ct_music_phase = 0;
        ct_music_beat++;
    }
}

void ct_music_publish(u16 *t) {
    t[CT_T_SFX_PITCH] = ct_music_effect;
    t[CT_T_SCORE_CUE] = ct_music_cue;
    t[CT_T_SCORE_STEP] = ct_music_beat;
    t[CT_T_SCORE_PHASE] = ct_music_phase;
    t[CT_T_SCORE_MASK] = ct_music_sustained;
    t[CT_T_SCORE_EVENTS] = ct_music_attacks;
    t[CT_T_AUDIO_FAULTS] = ct_audio_faults;
}
