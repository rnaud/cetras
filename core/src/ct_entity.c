#include "cetras/core.h"

u16 ct_ent_live[CT_ENT_MAX], ct_ent_kind[CT_ENT_MAX], ct_ent_hp[CT_ENT_MAX];
u16 ct_ent_flash[CT_ENT_MAX], ct_ent_cd[CT_ENT_MAX], ct_ent_state[CT_ENT_MAX];
u16 ct_ent_timer[CT_ENT_MAX], ct_ent_aux[CT_ENT_MAX];
s16 ct_ent_x[CT_ENT_MAX], ct_ent_y[CT_ENT_MAX], ct_ent_vx[CT_ENT_MAX], ct_ent_vy[CT_ENT_MAX];
s16 ct_ent_home_y[CT_ENT_MAX];
u16 ct_ent_flags[CT_ENT_MAX], ct_ent_sprite[CT_ENT_MAX], ct_ent_hw[CT_ENT_MAX], ct_ent_hh[CT_ENT_MAX];
s16 ct_ent_dy[CT_ENT_MAX];
u16 ct_ent_move[CT_ENT_MAX], ct_ent_ma[CT_ENT_MAX], ct_ent_mb[CT_ENT_MAX], ct_ent_mc[CT_ENT_MAX];
u16 ct_ent_md[CT_ENT_MAX], ct_ent_fire[CT_ENT_MAX];
u16 ct_ent_n;

u16 ct_shot_live[CT_SHOT_MAX], ct_shot_kind[CT_SHOT_MAX];
s16 ct_shot_x[CT_SHOT_MAX], ct_shot_y[CT_SHOT_MAX], ct_shot_vx[CT_SHOT_MAX], ct_shot_vy[CT_SHOT_MAX];
u16 ct_shot_hw[CT_SHOT_MAX], ct_shot_hh[CT_SHOT_MAX];
s16 ct_shot_dy[CT_SHOT_MAX];
u16 ct_shot_n;

u16 ct_ent_ticks;
s16 ct_ent_view_lo, ct_ent_view_hi, ct_ent_aim_x;
s16 ct_shot_lo, ct_shot_hi, ct_shot_top, ct_shot_bottom;

void ct_entity_init(u16 entities, u16 shots) {
    u16 i;
    ct_ent_n = entities > CT_ENT_MAX ? CT_ENT_MAX : entities;
    ct_shot_n = shots > CT_SHOT_MAX ? CT_SHOT_MAX : shots;
    for (i = 0; i < CT_ENT_MAX; i++) ct_ent_live[i] = 0;
    for (i = 0; i < CT_SHOT_MAX; i++) ct_shot_live[i] = 0;
}

/* ct_entity_spawn, ct_entity_enter, ct_entity_think and ct_shot_update are
 * in ct_entity_fast.asm. */

/* Spawn the volley of the state at ct_states[b] from slot i; called from
 * ct_entity_think. */
void ct_entity_fire(u16 i, u16 b) {
    u16 n = ct_states[b + CT_S_FIRE_N], j = 0, aim = ct_states[b + CT_S_AIM];
    u16 shot = ct_states[b + CT_S_SHOT];
    s16 speed = (s16)ct_states[b + CT_S_FIRE_SPEED];
    s16 spread = (s16)ct_states[b + CT_S_FIRE_SPREAD];
    s16 x = ct_ent_x[i], vx, vy;
    if (aim == CT_AIM_TARGET ? ct_ent_aim_x < x : aim == CT_AIM_LEFT ? 1 : aim == CT_AIM_FACING ? ct_ent_vx[i] < 0 : 0)
        speed = -speed;
    vx = speed;
    vy = 0;
    for (j = (n - 1) >> 1; j; j--) /* the middle projectile flies level */
        vy -= spread;
    while (n--) {
        for (; j < ct_shot_n; j++) {
            if (!ct_shot_live[j]) {
                ct_shot_live[j] = 1;
                ct_shot_kind[j] = shot;
                ct_shot_hw[j] = ct_kinds[(shot << 4) + CT_K_HALF_W];
                ct_shot_hh[j] = ct_kinds[(shot << 4) + CT_K_HALF_H];
                ct_shot_dy[j] = (s16)ct_kinds[(shot << 4) + CT_K_BOX_DY];
                ct_shot_x[j] = x + (s16)ct_states[b + CT_S_FIRE_DX];
                ct_shot_y[j] = ct_ent_y[i] + (s16)ct_states[b + CT_S_FIRE_DY];
                ct_shot_vx[j] = vx;
                ct_shot_vy[j] = vy;
                break;
            }
        }
        if (j == ct_shot_n)
            return;
        vy += spread;
    }
}

void ct_entity_update(void) {
    u16 i;
    for (i = 0; i < ct_ent_n; i++)
        if (ct_ent_live[i])
            ct_entity_think(i);
}

u16 ct_entity_damage(u16 i, u16 amount) {
    u16 k = ct_ent_kind[i] << 4, s;
    ct_ent_flash[i] = ct_kinds[k + CT_K_FLASH];
    if (ct_ent_hp[i] <= amount) {
        ct_ent_live[i] = 0;
        return 0;
    }
    ct_ent_hp[i] -= amount;
    s = ct_states[(ct_ent_state[i] << 4) + CT_S_ON_HIT];
    if (s != CT_NO_STATE)
        ct_entity_enter(i, s);
    if (!(ct_ent_live[i] & 2) && ct_ent_hp[i] <= ct_kinds[k + CT_K_LOW_HP]) {
        ct_ent_live[i] |= 2;
        ct_entity_enter(i, ct_kinds[k + CT_K_LOW_STATE]);
    }
    return 1;
}

u16 ct_entity_count(void) {
    u16 i, n = 0;
    for (i = 0; i < ct_ent_n; i++)
        if (ct_ent_live[i])
            n++;
    return n;
}

#ifdef CT_DEBUG
static u16 ct_debug_mark(u16 id, u16 last, s16 x, s16 y, u16 hw, u16 hh, u16 tile, u16 attr, u16 size) {
    if (id < last) /* top-left corner */
        ct_oam(id++, x - (s16)hw, y - (s16)hh, tile, attr, 0);
    if (id < last) /* bottom-right corner */
        ct_oam(id++, x + (s16)hw + 1 - (s16)size, y + (s16)hh + 1 - (s16)size, tile, attr, 0);
    return id;
}

void ct_entity_debug_draw(u16 first, u16 last, s16 cam_x, u16 tile, u16 attr, u16 size) {
    u16 i, id = first;
    for (i = 0; i < ct_ent_n; i++)
        if (ct_ent_live[i])
            id = ct_debug_mark(id, last, ct_ent_x[i] - cam_x, ct_ent_y[i] + ct_ent_dy[i],
                               ct_ent_hw[i], ct_ent_hh[i], tile, attr, size);
    for (i = 0; i < ct_shot_n; i++)
        if (ct_shot_live[i])
            id = ct_debug_mark(id, last, ct_shot_x[i] - cam_x, ct_shot_y[i] + ct_shot_dy[i],
                               ct_shot_hw[i], ct_shot_hh[i], tile, attr, size);
    while (id < last)
        ct_oam_hide(id++);
}
#endif
