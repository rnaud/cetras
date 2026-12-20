/* Core self-test ROM. Each check writes its result into ct_user, which the
 * harness reads after every frame wait (tools/corelib.py test). reg0..reg11
 * hold values; `clear` becomes 1 once the first phase has run. After 20
 * updates a second phase overwrites reg0..reg11 and sets `section` to 2. */
#include "cetras/core.h"

u16 ct_user[16]; /* ticks clear paused section reg0..reg11 */
static u16 published[CT_TELEMETRY_WORDS];

static u8 score[5];
static u16 live[6];
static const u8 no_phrases[2];
static const u16 no_cues[6], no_levels[3];

/* Phase 2: sprite writers (assembly), bands, fx timers, effects, banner. */
static void phase2(void) {
    u8 *m = oamMemory;
    ct_oam8(3, 100, 50, 0x42, 0x35);
    ct_user[4] = m[12] | (m[13] << 8);
    ct_user[5] = m[14] | (m[15] << 8);
    ct_oam8(4, 249, 10, 1, 2);  /* x > 248: hidden */
    ct_oam8(5, -1, 10, 1, 2);   /* x < 0: hidden */
    ct_oam8(6, 0, -5, 1, 2);    /* negative y wraps, still written */
    ct_user[6] = (m[17] == 224) + 2 * (m[21] == 224) + 4 * (m[25] == 251);
    m[514] = 0xf3;
    ct_oam(9, -8, 20, 0x1a3, CT_OBJ_ATTR(2, 3, 0), 1);
    ct_user[7] = m[36] | (m[37] << 8);
    ct_user[8] = m[38] | (m[39] << 8);
    ct_oam(10, 30, 20, 5, 0x30, 0); /* small, on-screen: clears its two bits */
    ct_user[9] = m[514];
    ct_oam(11, -32, 0, 1, 0x30, 1);
    ct_oam(12, 256, 0, 1, 0x30, 1);
    ct_oam(13, 0, -32, 1, 0x30, 1);
    ct_oam(14, -31, -31, 1, 0x30, 1);
    ct_user[10] = (m[45] == 224) + 2 * (m[49] == 224) + 4 * (m[53] == 224) + 8 * (m[57] == 225);
    ct_bands_set(0, 40, 3, 0xe5);
    ct_bands_end(1);
    ct_user[11] = ct_bands[0] + ct_bands[1] * 256;
    ct_user[12] = ct_bands[2] + ct_bands[3] * 256;
    ct_shake(5, 2);
    ct_shake(3, 4);
    ct_hitstop(6);
    ct_hitstop(2);
    ct_user[13] = ct_shake_ticks * 16 + ct_shake_mag;
    ct_user[14] = ct_hitstop_ticks;
    ct_music_song(no_phrases, no_cues, no_cues, no_cues, no_levels);
    ct_note(0x1234, 40);
    ct_note(0x0800, 30); /* quieter: loses to the first */
    ct_music_frame(0, 0, 0);
    ct_banner_commit();  /* never set up: must do nothing */
    ct_music_publish(published);
    ct_user[15] = (ct_music_effect == 0x1234) + 2 * (ct_banner_phase == 0) +
                  4 * (published[CT_T_SFX_PITCH] == 0x1234 &&
                       published[CT_T_AUDIO_FAULTS] == ct_audio_faults);
    ct_user[3] = 2;
}

int main(void) {
    u8 payload[3];
    u16 i, a, b;

    consoleInit();

    /* bcd: 99 tens + 7 tens at the tens digit -> 00 1060; then saturate */
    ct_bcd_add(score, 5, 3, 99);
    ct_bcd_add(score, 5, 3, 7);
    ct_user[4] = (u16)score[1] * 100 + score[2] * 10 + score[3];
    ct_bcd_add(score, 5, 3, 60000);
    ct_user[5] = score[0] + score[1] + score[2] + score[3] + score[4];

    /* pool: take 3, free the middle one, take again -> reuses index 1 */
    a = ct_pool_take(live, 0, 6);
    a = ct_pool_take(live, 0, 6);
    b = ct_pool_take(live, 0, 6);
    live[a] = 0;
    ct_user[6] = ct_pool_take(live, 0, 6);
    ct_user[7] = ct_pool_count(live, 6);

    /* rng is deterministic */
    ct_rng_state = 1;
    a = ct_rng();
    b = ct_rng();
    ct_user[8] = a;
    ct_user[9] = b;

    /* save journal: two stores, load picks the newest; corrupt magic rejected */
    ct_save_setup('C', 'X', 1, 3, 3, 0);
    ct_save_load();
    payload[0] = 1; payload[1] = 42; payload[2] = 7;
    ct_save_store(payload, 3);
    payload[0] = 2; payload[1] = 43;
    ct_save_store(payload, 3);
    ct_saved = 0;
    ct_save_load();
    ct_user[10] = ct_saved;
    ct_user[11] = ct_save_byte(0) * 256 + ct_save_byte(1);
    ct_save_setup('C', 'Y', 1, 3, 3, 0);
    ct_user[12] = ct_save_load();
    ct_save_setup('C', 'X', 1, 3, 2, 0); /* stage 2 now out of range: older slot wins */
    ct_save_load();
    ct_user[13] = ct_save_byte(0);

    /* math */
    ct_user[14] = CT_OVERLAP(10, 10, 18, 14, 8, 4) + 2 * CT_OVERLAP(10, 10, 19, 10, 8, 4);
    ct_user[15] = (u16)CT_CLAMP(-5, 0, 9) + 16 * (u16)CT_ABS(-3);

    setScreenOn();
    ct_user[1] = 1;
    for (i = 0;; i++) {
        ct_frame_begin();
        ct_user[0] = i;
        if (i == 20)
            phase2();
        ct_game_wait();
    }
    return 0;
}
