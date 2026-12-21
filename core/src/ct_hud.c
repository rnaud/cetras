#include "cetras/core.h"

u16 ct_hud_label, ct_hud_shown;

static const u8 *hud_labels;
static u16 hud_label_vram, hud_pages;

void ct_hud_setup(const u8 *labels, u16 label_vram, u16 pages) {
    hud_labels = labels;
    hud_label_vram = label_vram;
    hud_pages = pages;
    ct_hud_label = 0xffff;
    ct_hud_shown = 0xffff;
}

void ct_hud_map(u16 vram) {
    if (vram != ct_hud_shown) {
        ct_hud_shown = vram;
        bgSetMapPtr(2, vram, SC_32x32);
    }
}

void ct_hud_status(u16 lost, u16 paused, u16 done, u16 page) {
    u16 label = lost ? hud_pages + 1 : (paused ? hud_pages + 2 : (done ? hud_pages : page));
    if (label != ct_hud_label) {
        ct_hud_label = label;
        dmaCopyVram(hud_labels + label * CT_HUD_LABEL_BYTES, hud_label_vram, CT_HUD_LABEL_BYTES);
    }
}
