/* Fixed-capacity object pools stored as parallel arrays ("structure of
 * arrays"), which index faster on the 65816 than arrays of structs.
 *
 * A pool is a `u16 live[N]` flag array plus whatever field arrays the game
 * needs. ct_pool_take() returns the first free index from `first` (or
 * `count` if full) and marks it live; ct_pool_count() counts live entries. */
#ifndef CETRAS_POOL_H
#define CETRAS_POOL_H

u16 ct_pool_take(u16 *live, u16 first, u16 count);
u16 ct_pool_count(const u16 *live, u16 count);

#endif
