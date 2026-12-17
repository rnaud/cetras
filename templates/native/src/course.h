/* Left edge inclusive, right edge exclusive. Towers run to the bottom.
 * Use the same rectangles for map construction and collision. */
#define ROOMS 3
#define PER_ROOM 3
const s16 west[]  = { 0, 176, 256,   0, 112,  0,    0, 112, 208};
const s16 east[]  = {72, 256, 256,  80, 144, 48,   56, 144, 256};
const s16 top[]   = {192,160, 224, 192,  88, 64,  192, 120,  64};
const s16 goal_x[] = {224, 24, 232};
const s16 goal_y[] = {160, 64, 64};
