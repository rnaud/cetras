/* Decimal scores kept as one digit per byte, most significant first, so the
 * HUD can draw them without division. ct_bcd_add() adds `amount` at digit
 * `place` (counted from the left) and saturates every digit at 9. */
#ifndef CETRAS_BCD_H
#define CETRAS_BCD_H

void ct_bcd_add(u8 *digits, u16 count, u16 place, u16 amount);

#endif
