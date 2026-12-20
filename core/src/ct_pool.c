#include "cetras/core.h"

u16 ct_pool_take(u16 *live, u16 first, u16 count) {
    u16 i;
    for (i = first; i < count; i++) {
        if (!live[i]) {
            live[i] = 1;
            return i;
        }
    }
    return count;
}

u16 ct_pool_count(const u16 *live, u16 count) {
    u16 i, n = 0;
    for (i = 0; i < count; i++)
        if (live[i])
            n++;
    return n;
}
