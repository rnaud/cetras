/* Two-slot journaled SRAM saves.
 *
 * A record is 16 bytes: 4 magic bytes, a sequence byte, 9 payload bytes, a
 * checksum and its complement. A save writes the slot not holding the newest
 * record, so a power cut during a write leaves the previous record intact.
 * Loading picks the newest valid record (sequence compared modulo 256).
 *
 * ct_save_setup() names the game's magic and the exclusive upper bounds of
 * payload bytes 0 and 1 (0 = unchecked), used to reject corrupt records. */
#ifndef CETRAS_SAVE_H
#define CETRAS_SAVE_H

#define CT_SAVE_PAYLOAD 9

extern u16 ct_saved; /* 1 when a valid record exists */

void ct_save_setup(u8 m0, u8 m1, u8 m2, u8 m3, u16 limit0, u16 limit1);
u16 ct_save_load(void);
u8 ct_save_byte(u16 index);
/* Writes payload[0..count) (count <= 9; the rest is zero). Returns 1 on success. */
u16 ct_save_store(const u8 *payload, u16 count);

#endif
