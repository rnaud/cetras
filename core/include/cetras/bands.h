/* Horizontal colour-math bands, for water, fog, light shafts or tinted
 * floors.
 *
 * An HDMA channel writes CGADSUB ($2131) and COLDATA ($2132) at the start of
 * each band, so the bands cost no CPU time while the screen draws. Build the
 * table with ct_bands_set() for bands 0..n-1, close it with ct_bands_end(n),
 * then commit in VBlank (the HDMA reads the table while the frame draws).
 * ct_bands_off() turns colour math off and empties the table. */
#ifndef CETRAS_BANDS_H
#define CETRAS_BANDS_H

#define CT_BANDS_MAX 6

/* The HDMA table: 3 bytes per band (line count, CGADSUB, COLDATA) and a
 * zero line count after the last band. Written directly so that bands with
 * constant indices cost a few stores in VBlank, not a call each. */
extern u8 ct_bands[3 * CT_BANDS_MAX + 1];
#define ct_bands_set(i, lines, cgadsub, coldata) \
    (ct_bands[3 * (i)] = (u8)(lines), ct_bands[3 * (i) + 1] = (u8)(cgadsub), \
     ct_bands[3 * (i) + 2] = (u8)(coldata))
#define ct_bands_end(i) (ct_bands[3 * (i)] = 0)

void ct_bands_init(u8 channel);
void ct_bands_off(void);
u16 ct_bands_on(void);

/* Screen fade-in: ct_fade_reset() goes dark, ct_fade_step() advances one
 * update, ct_fade_commit() writes brightness from VBlank (it leaves the
 * register alone once the fade has finished). */
void ct_fade_reset(void);
void ct_fade_step(u16 ticks);
void ct_fade_commit(u16 ticks);

#endif
