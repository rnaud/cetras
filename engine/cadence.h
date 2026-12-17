/* Count actual NTSC VBlank interrupts per completed game update, including
 * loads. The SDK increments frame_count even on an unacknowledged NMI.
 * Only paused gameplay and results pay the cost of formatting the readout. */
static u16 previous_vblank, meter_ready, meter_visible, meter_dirty;
u16 missed_vblanks;
static u8 readout[10];

static void meter_prepare(void) {
    u16 show = (paused && !room) || clear, i, value;
    if (show == meter_visible)
        return;
    meter_visible = show;
    meter_dirty = 1;
    /* Results have space above the panel. On pause use the row below the street. */
    readout[0] = 77;
    readout[1] = 73;
    readout[2] = readout[3] = 83;
    readout[4] = 0;
    value = missed_vblanks;
    for (i = 9; i >= 5; i--) {
        readout[i] = 48 + value % 10;
        value /= 10;
    }
}

static void meter_commit(void) {
    u16 i, address;
    if (!meter_dirty)
        return;
    meter_dirty = 0;
    address = hud + (clear ? 2 : 24) * 32 + 11;
    REG_VMAIN = 0x80;
    REG_VMADDL = address;
    REG_VMADDH = address >> 8;
    for (i = 0; i < 10; i++) {
        REG_VMDATAL = meter_visible ? readout[i] : 0;
        REG_VMDATAH = 0x24;
    }
}

void ct_game_wait(void) {
    u16 now, lost;
    WaitForVBlank();
    now = frame_count;
    lost = now - previous_vblank - 1;
    previous_vblank = now;
    if (meter_ready && lost)
        missed_vblanks = lost > 65535u - missed_vblanks ? 65535u : missed_vblanks + lost;
    meter_ready = 1;
}
