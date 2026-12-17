/* A collection is accessed only at the title. Keep the two moving layers
 * and their palettes separate from the existing results font on BG3. */
static u16 gallery_entry, gallery_ready, gallery_pose, gallery_open, gallery_cards;
static u16 gallery_dma, gallery_restore, gallery_load, gallery_bank_no;
static u16 gallery_part, gallery_next, gallery_hold, gallery_buffer;
static u16 garage_mask;
static u8 garage[12];
static u8 *gallery_source;

/* One independent two-byte marker per vehicle, after Story and both scores.
 * A torn marker cannot unlock an entry or invalidate another ride. */
static void garage_read(void) {
    u16 i;
    gallery_entry = gallery_ready = gallery_pose = gallery_open = gallery_cards = 0;
    gallery_restore = gallery_dma = garage_mask = 0;
    if (sramLoadOffset(garage, 12, 64) != SRAM_OK)
        return;
    for (i = 0; i < 6; i++)
        if (garage[i*2] == 81+i && garage[i*2+1] == 174-i)
            garage_mask |= 1u << i;
}

static void garage_add(void) {
    u16 slot = current_model * 2;
    if (practice || run_mode || current_model >= 6 || garage_mask & (1u << current_model))
        return;
    garage[slot] = 81 + current_model;
    garage[slot+1] = 174 - current_model;
    if (sramSaveOffset(garage+slot, 2, 64+slot) == SRAM_OK &&
        sramLoadOffset(readback, 2, 64+slot) == SRAM_OK &&
        readback[0] == garage[slot] && readback[1] == garage[slot+1])
        garage_mask |= 1u << current_model;
}

static void gallery_select(u16 index) {
    /* Runtime model order is traction, tram, moto, wing, launch, blind. */
    static const u16 fleet[] = {1, 4, 32, 2, 16, 8};
    u16 bits = gallery_cards, count = 0;
    gallery_entry = index + 1;
    gallery_pose = gallery_next = gallery_ready = gallery_part = gallery_hold = 0;
    if (index < 4) {
        while (bits) {
            count += bits & 1;
            bits >>= 1;
        }
        gallery_open = index < 2 || (index == 2 ? count >= 2 : count >= 4);
    } else if (index < 10)
        gallery_open = (garage_mask & fleet[index-4]) != 0;
    else
        gallery_open = (gallery_cards & (1u << (index-10))) != 0;
}

static void gallery_input(u16 press) {
    u16 n;
    if (!gallery_entry) {
#ifdef LIFETIME_POSTCARDS
        gallery_cards = collected_cards();
#else
        gallery_cards = saved_game ? journal[journal_slot][7] : 0;
#endif
        gallery_load = 1;
        gallery_buffer = 0;
        gallery_select(0);
        note(4220, 88);
        return;
    }
    if (press & (KEY_Y | KEY_START | KEY_B | KEY_A)) {
        gallery_restore = 1;
        gallery_entry = gallery_ready = gallery_open = gallery_pose = gallery_dma = 0;
        route_request = 5;
        load_phase = 1;
        return;
    }
    n = gallery_entry - 1;
    if (press & KEY_RIGHT)
        n = n == 16 ? 0 : n+1;
    else if (press & KEY_LEFT)
        n = n ? n-1 : 16;
    else if (press & KEY_DOWN)
        n = n < 4 ? 4 : (n < 10 ? 10 : 0);
    else if (press & KEY_UP)
        n = n < 4 ? 10 : (n < 10 ? 0 : 4);
    else
        return;
    gallery_select(n);
    note(3350, 76);
}

/* Compute the bank and byte offset outside VBlank. A pose is 7,680 bytes,
 * in three transfers to the page the PPU is not currently displaying. */
static void gallery_prepare(void) {
    u16 n = gallery_entry - 1;
    if (gallery_load) {
        gallery_dma = gallery_load <= 4 ? (gallery_load == 4 ? 2592 : 3072) : 2048;
        if (gallery_load == 7)
#ifdef LIFETIME_POSTCARDS
            gallery_dma += 114;
#else
            gallery_dma += 98;
#endif
        return;
    }
    gallery_dma = 0;
    if (!gallery_open) {
        if (!gallery_ready)
            gallery_dma = 176;
        return;
    }
    if (gallery_hold) {
        gallery_hold--;
        return;
    }
    if (gallery_ready && (n == 4 || n >= 10))
        return;
    if (!gallery_part) {
        gallery_bank_no = n < 4 ? n*4 + (gallery_next >> 2) : n + 12;
        gallery_source = gallery_bank(gallery_bank_no) + (gallery_next & 3)*7680;
    }
    gallery_dma = 2560;
    if (gallery_part == 2 && !gallery_ready)
        gallery_dma += 208;
}

static void gallery_label(void) {
    u16 offset = ((gallery_entry-1)*2 + !gallery_open) * 176;
    u8 *labels = ct_glabels + offset;
    dmaCopyVram(labels, INTRO_ADDR + 4*32+5, 44);
    dmaCopyVram(labels+44, INTRO_ADDR + 5*32+5, 44);
    dmaCopyVram(labels+88, INTRO_ADDR + 20*32+5, 44);
    dmaCopyVram(labels+132, INTRO_ADDR + 12*32+5, 44);
}

static void gallery_commit(void) {
    u16 address;
#ifdef HAS_TRAFFIC_LAYER
    road_scroll[0] = 0;
#endif
    if (gallery_load) {
        if (gallery_load == 1) {
            setScreenOff();
#ifdef BANNER_SIZE
            dmaCopyCGram(ct_colors, 0, 32);
#endif
            bgSetScrollX(0, 0);
            bgSetScrollX(1, 0);
        }
        if (gallery_load <= 4) {
            address = (gallery_load-1)*1536;
            dmaCopyVram(ct_gpaper + address*2, SKY_ADDR+address, gallery_dma);
        } else if (gallery_load == 5)
            dmaCopyVram(ct_gmap, SKYMAP_ADDR, 2048);
        else if (gallery_load == 6)
            dmaCopyVram(ct_gphotos, STREETMAP_ADDR, 2048);
        else {
            dmaCopyVram(ct_gpanel, INTRO_ADDR, 2048);
#ifdef LIFETIME_POSTCARDS
            dmaCopyVram(ct_albumrow + (gallery_cards << 4), INTRO_ADDR + 21*32+15, 16);
#endif
            dmaCopyCGram(ct_gink, 32, 32);
            dmaCopyCGram(ct_colors+2, 0, 2);
            dmaCopyVram(ct_gpaper, 0, 32);
            dmaCopyVram(ct_gpaper, 4096, 32);
            setMainScreen(0x06);
            setScreenOn();
        }
        if (++gallery_load > 7)
            gallery_load = 0;
        return;
    }
    if (!gallery_dma)
        return;
    if (!gallery_open) {
        gallery_label();
        setMainScreen(0x06);
        gallery_ready = 1;
        return;
    }
    address = gallery_buffer ? 0 : 4096;
    dmaCopyVram(gallery_source, address + 16 + gallery_part*1280, 2560);
    if (++gallery_part != 3) {
        gallery_source += 2560;
        return;
    }
    if (!gallery_ready) {
        gallery_label();
        dmaCopyCGram(ct_gpal + (gallery_entry-1)*32, 48, 32);
    }
    bgSetGfxPtr(0, address);
    setMainScreen(0x07);
    gallery_buffer ^= 1;
    gallery_ready = 1;
    gallery_pose = gallery_next;
    gallery_part = 0;
    if (gallery_entry <= 4)
        gallery_next = (gallery_pose+1) & 15;
    else if (gallery_entry <= 10 && gallery_entry != 5) {
        gallery_next = (gallery_pose+1) & 3;
        gallery_hold = 27;
    }
}
