/* Development-only host harness. Compile the real combat tick with a
 * level floor, no graphics or audio. Its routes must pass on the SNES. */
#include <stdio.h>
#include <stdlib.h>
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned char u8;
#define KEY_UP 1
#define KEY_Y 2
#define KEY_B 4
#define KEY_DOWN 8
#define KEY_RIGHT 16
#define KEY_LEFT 32
#define HAS_ASSAULT
#define HAS_CONVOY
#define HAS_SEQUENCE
#define HAS_COMPONENT
#define HAS_SCORE
#define LOW_START 1
#define ATTACK_KIND 4
#define COMPONENT_HP 8
#define COMPONENT_STUN 55
#define DISTANCE 256
#define PAGE_COUNT 1
#define SPEED 2
#define GRAVITY 3
#define JUMP 66
#define GRACE 3
#define BUFFER 5
#define FLOOR 191
#define ICON 452
#define BOSS_BELL 50
#define BOSS_RUSH 29
#define BOSS_REVERSE 80
#define BOSS_STALL 50
#define note(a,b) ((void)0)
#define cap_row(...) ((void)0)
#define big(...) ((void)0)
#define sprite(...) ((void)0)
#define spawn(...) ((void)0)
u8 oamMemory[544];
typedef struct {
    s16 x, y20, velocity;
    u16 face, angled, action_ticks, held, buffer, grace, grounded, pose, stride;
} Actor;
typedef struct { s16 x, y, speed; } Shot;
Actor players[2];
Shot shots[3];
s16 FIGHT, BOSS_HP, guard, car, rise[2], charge_plan[36], rush_path[40], gates[1];
s16 platforms[] = {256, 256, 0, 256, 256, 0};
u16 level, ticks, struck, immunity, hearts=3, flash, active, bonus, rockets[2], pad_keys[2], room, blocked, collected;
#include "movement.h"
#include "combat.h"

/* Enter on the last approach update. The controller reacts only to the
 * committed move, elapsed updates and attachment state. No memory writes
 * or hooks are added to the target ROM. */
int main(int argc, char **argv) {
    int i, n, prev = -1;
    if (argc < 21 || argc > 45 || (argc - 9) % 12)
        return 1;
    FIGHT = atoi(argv[1]);
    BOSS_HP = atoi(argv[2]);
    active = atoi(argv[3]);
    if (active < 1 || active > 2)
        return 1;
    rockets[0] = atoi(argv[4]);
    rockets[1] = atoi(argv[5]);
    ticks = atoi(argv[6]) - 1;
    for (i = 0; i < active; i++) {
        players[i].x = atoi(argv[7+i]);
        players[i].y20 = FLOOR * 20;
        players[i].grounded = 1;
    }
    for (i = 9; i < argc; i++)
        charge_plan[i-9] = atoi(argv[i]);
    /* A malformed host input must not walk past the last cycle row. */
    for (i = 0; i < argc - 9; i += 12)
        if (charge_plan[i+1] < 1 || charge_plan[i+1] > 5 ||
            (i + 12 == argc - 9 && charge_plan[i]))
            return 1;
    start_boss();
    part = 6;
    bx = 162;
    for (n = 0; n < 8000; n++) {
        int t = attack_clock + 1;
        int jump = drop == 14 || (!stun && (
            (seq_action == SEQ_RAM && t == 58 && active == 2 && players[1].x >= 89) ||
            (seq_action == SEQ_STOMP && t == 49)));
        int low = !stun && t >= 15 && (seq_action == SEQ_PULSE ||
                  seq_action == SEQ_BURST || seq_action == SEQ_TROOPS);
        int pad = KEY_Y | (jump ? KEY_B : 0) | (low ? KEY_DOWN : component_life ? KEY_UP : 0);
        pad_keys[0] = pad_keys[1] = pad;
        boss_step();
        if (!n || attack_clock == 1 || pad != prev || boss >= WRECK ||
            stun == COMPONENT_STUN || stun == 1 || hearts < 3)
            printf("%d %d %d %d %d %d %d %d %d %d %d %d\n", n, pad, attack_phase,
                   attack_clock, life, stun, component_life, volley_count, arena_hits,
                   trooper_hits, contacts, component_player);
        prev = pad;
        if (boss >= WRECK || hearts < 3)
            break;
    }
    return boss == WRECK && !arena_hits ? 0 : 1;
}
