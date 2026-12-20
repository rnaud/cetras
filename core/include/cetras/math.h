/* Small integer helpers for the 65816. Header-only macros: no code unless used. */
#ifndef CETRAS_MATH_H
#define CETRAS_MATH_H

#define CT_ABS(v) ((v) < 0 ? -(v) : (v))
#define CT_MIN(a, b) ((a) < (b) ? (a) : (b))
#define CT_MAX(a, b) ((a) > (b) ? (a) : (b))
#define CT_CLAMP(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))

/* Axis-aligned overlap of two boxes given by centre and half-size.
 * Inclusive on both edges, as every runtime before core used it. */
#define CT_NEAR(a, b, half) ((s16)((a) - (b)) <= (s16)(half) && (s16)((b) - (a)) <= (s16)(half))
#define CT_OVERLAP(ax, ay, bx, by, hw, hh) (CT_NEAR(ax, bx, hw) && CT_NEAR(ay, by, hh))

/* Fixed point: Q8.8 in an s16. */
#define CT_Q8(v) ((s16)((v) << 8))
#define CT_Q8_INT(v) ((s16)(v) >> 8)

/* Linear-congruential generator, 16-bit state. Deterministic per seed. */
extern u16 ct_rng_state;
u16 ct_rng(void);

#endif
