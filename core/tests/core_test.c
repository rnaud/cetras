/* Core self-test ROM. Each check writes its result into ct_user, which the
 * harness reads after every frame wait (tools/core_tests.py). reg0..reg11
 * hold values; `clear` becomes 1 once every check has run. */
#include "cetras/core.h"

u16 ct_user[16]; /* ticks clear paused section reg0..reg11 */

static u8 score[5];
static u16 live[6];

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
        ct_game_wait();
    }
    return 0;
}
