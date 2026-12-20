/* Controller edges. The NMI handler fills pad_keys[]; call ct_input_frame()
 * once per update, before reading ct_pad_down. */
#ifndef CETRAS_INPUT_H
#define CETRAS_INPUT_H

#define CT_PADS 2

extern u16 ct_pad_now[CT_PADS];  /* buttons held this update */
extern u16 ct_pad_down[CT_PADS]; /* buttons that went down this update */

void ct_input_frame(void);

#endif
