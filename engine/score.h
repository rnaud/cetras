/* Optional version 1 score. One row is an eighth note, interleaved
 * reed / bass / brush as three little-endian DSP commands. Commit one
 * lane per update so a downbeat cannot start three voices at once. */
u16 cue, beat_index, phase, sustained, attacks, was_paused, duck;
u16 audio_faults;

#ifndef PV
static u16 load_score(void) {
    if (audioLoadSample(1, ct_reed, REED_SIZE, 0) != AUDIO_OK ||
        audioLoadSample(2, ct_bass, BASS_SIZE, 0) != AUDIO_OK ||
        audioLoadSample(3, ct_brush, BRUSH_SIZE, 0) != AUDIO_OK)
        return 0;
    if (audioSetADSR(0, 12, 5, 5, 10) != AUDIO_OK ||
        audioSetADSR(1, 14, 6, 3, 16) != AUDIO_OK)
        return 0;
    return 1;
}
#endif

static void key_off(u16 mask) {
#ifndef PV
    if (sound && audioStopVoices(mask) != AUDIO_OK)
        audio_faults++;
#endif
    sustained &= ~mask;
}

static void strike(u16 voice, u16 sample, u16 level, u16 pitch) {
#ifndef PV
    if (sound && audioPlaySampleOn(voice, sample, level, AUDIO_PAN_CENTER, pitch) != voice)
        audio_faults++;
#endif
}

static u16 scene_cue(void) {
#ifdef HAS_CAMPAIGN
    if (!STAGE_SCORE)
        return 0;
#endif
    if (title)
        return 0;
#ifdef SCORECARDS_SIZE
    if (run_end == 1)
        return 0;
#endif
    if (clear)
        return CUE_CLEAR;
#ifdef HAS_FINALE
    if (boss == RETRY || boss == WRECK)
        return 0;
    if (boss)
        return CUE_BOSS;
#endif
#ifdef HAS_SCENE_SHMUP
    if (!hearts || sh_boss_state == 3)
        return 0;
    if (sh_boss_state == 1 || sh_boss_state == 2)
        return CUE_BOSS;
    if (scene_level == 1)
        return CUE_ROOM;
    if (scene_level >= 2)
        return CUE_DRIVE;
#endif
#ifdef HAS_SCENE_TOPDOWN
    if (!hearts)
        return 0;
    if (td_boss_alive)
        return CUE_BOSS;
    if (td_rm_theme[td_room] >= 1)
        return CUE_ROOM;
    return CUE_STREET;
#endif
#ifdef HAS_SCENE_KART
    if (kt_track >= 2)
        return CUE_BOSS;
    if (kt_track == 1)
        return CUE_DRIVE;
    return CUE_STREET;
#endif
#ifdef SIGNALS_SIZE
    if (front_kind)
        return front_kind == DEFEND ? CUE_BOSS : (front_kind == RELAY ? CUE_DRIVE : CUE_ROOM);
#endif
    if (room)
        return CUE_ROOM;
#ifdef HAS_VEHICLE
    if (driver)
        return CUE_DRIVE;
#endif
    return CUE_STREET;
}

/* Voices 0..2 never take a gameplay sound. Reserve 5 for warnings,
 * damage and rewards. A second action can only replace the lower
 * priority request for this same update. */
static void commit_effect(void) {
    u16 voice;
    if (!effect_level)
        return;
    voice = effect_level >= 96 ? 5 : (effect_level >= 62 ? 4 : 3);
    if (voice == 5) {
        duck = 12;
        /* A sustained lead would otherwise mask the opening bell. */
        if (sustained & 1)
            key_off(1);
    }
    strike(voice, 0, effect_level, effect_pitch);
    telemetry[64] = effect_pitch;
    effect_level = 0;
}

static void music_lane(void) {
    u16 pos, command, mask, level;
    pos = cue_base[cue] + beat_index * 6 + phase * 2;
    command = ct_phrases[pos];
    command |= (u16)ct_phrases[pos + 1] << 8;
    if (!command)
        return;
    mask = 1u << phase;
    if (command == 1) {
        if (sustained & mask)
            key_off(mask);
        return;
    }
    level = cue_levels[phase];
    if (duck && level > 1)
        level >>= 1;
    strike(phase, phase + 1, level, command);
    if (phase < 2)
        sustained |= mask;
    attacks++;
}

static void score_update(void) {
    u16 next;
    telemetry[64] = 0;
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
    next = scene_cue();
    if (cue != next) {
        if (cue)
            key_off(7);
        cue = next;
        beat_index = phase = attacks = duck = 0;
    }
    commit_effect();
    if (!cue || transition || blanked || reload || title)
        return;
    if (beat_index == cue_steps[cue]) {
        if (cue == CUE_CLEAR) {
            if (sustained)
                key_off(7);
            return;
        }
        beat_index = 0;
    }
    if (phase < 3)
        music_lane();
    if (++phase == cue_period[cue]) {
        phase = 0;
        beat_index++;
    }
}

static void score_frame(void) {
    score_update();
    telemetry[59] = cue;
    telemetry[60] = beat_index;
    telemetry[61] = phase;
    telemetry[62] = sustained;
    telemetry[63] = attacks;
    telemetry[65] = audio_faults;
}
