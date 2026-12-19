/* One-based district numbers in the replay trace, bit zero for district one. */
static void campaign_state(void) {
    telemetry[77] = stage_index + 1;
    telemetry[78] = load_phase;
    telemetry[79] = completed;
    telemetry[80] = album;
    telemetry[81] = rescued_total;
#ifdef HAS_CONVOY
#ifdef SCORECARDS_SIZE
    telemetry[183] = tour_choice;
    telemetry[184] = run_mode;
    telemetry[185] = run_points;
    telemetry[186] = best[1];
    telemetry[187] = best[2];
    telemetry[188] = run_end;
    telemetry[189] = score_saved;
#ifdef GPANEL_SIZE
    telemetry[190] = gallery_entry;
    telemetry[191] = gallery_ready;
    telemetry[192] = gallery_pose;
    telemetry[193] = gallery_open;
    telemetry[194] = garage_mask;
    telemetry[195] = gallery_cards;
    telemetry[196] = gallery_dma;
#ifdef CREWPAL_SIZE
    telemetry[197] = crew_pick[0] + 1;
    telemetry[198] = crew_pick[1] + 1;
    telemetry[199] = crew_count;
#endif
#endif
#endif
    telemetry[138] = route_request;
    telemetry[139] = route_choice;
    telemetry[140] = practice;
    telemetry[141] = level;
    telemetry[142] = FIGHT;
    telemetry[143] = truck_stop[bike_index] ? bike_index + 1 : 0;
    telemetry[144] = outpost_age;
    telemetry[145] = blasts;
    telemetry[146] = rockets[0];
    telemetry[147] = rockets[1];
#ifdef HAS_COMPONENT
    telemetry[150] = component_life;
    telemetry[151] = stun;
    telemetry[152] = component_hits;
    telemetry[153] = component_player;
    telemetry[154] = component_bonus;
#endif
#ifdef HAS_ASSAULT
    telemetry[155] = attack_phase;
    telemetry[156] = attack_clock;
    telemetry[157] = wind;
    telemetry[158] = volley[0];
    telemetry[159] = volley[1];
    telemetry[160] = volley_count;
    telemetry[161] = surge_ticks;
    telemetry[162] = depth;
    telemetry[163] = trooper_y;
    telemetry[164] = trooper_hits;
    telemetry[165] = arena_hits;
    telemetry[166] = height_b;
#endif
#ifdef SIGNALS_SIZE
    telemetry[167] = front_kind ? front_done + 1 : 0;
    telemetry[168] = front_kind;
    telemetry[169] = front_wave;
    telemetry[170] = front_goal;
    telemetry[171] = front_time;
    telemetry[172] = front_lives;
    telemetry[173] = front_hits;
    telemetry[174] = front_kills;
    telemetry[175] = front_carry;
    telemetry[176] = front_target;
    telemetry[177] = front_partner;
    telemetry[178] = front_kind && !front_ready ? flank[0].hp + flank[1].hp : 0;
    telemetry[179] = front_done;
    telemetry[180] = front_faults;
    telemetry[181] = front_shots;
    telemetry[182] = front_owner;
#endif
#ifdef ENDCARDS_SIZE
    telemetry[149] = ending_page;
#endif
#ifdef HAS_PROGRESS
    telemetry[148] = saved_game ? journal[journal_slot][6] : 0;
#endif
#endif
}

static void enter_district(void) {
    u16 team, i;
    team = active;
    key_off(63);
    cue = phase = beat_index = attacks = duck = was_paused = effect_level = 0;
    for (i = 59; i <= 64; i++)
        telemetry[i] = 0;
#ifdef HAS_PROGRESS
    if (resume_game)
        restore_progress();
#endif
#ifdef HAS_CONVOY
#ifdef CHOICES_SIZE
#ifdef SCORECARDS_SIZE
    ending_delay = shield_dirty = shield_active = 0;
    if (route_request == 5)
        run_mode = run_end = score_saved = run_points = tour_choice = 0;
    if (route_request >= 3) {
#else
    if (route_request == 3) {
#endif
        stage_index = completed = album = rescued_total = practice = 0;
    } else
#endif
    if (route_request == 1) {
        stage_index = route_choice - 1;
        completed = album = rescued_total = 0;
    } else
#endif
    if (++stage_index == TOTAL_DISTRICTS) {
        stage_index = completed = album = rescued_total = 0;
#ifdef HAS_CONVOY
        practice = 0;
#endif
    }
    bind_assets(stage_index);
    bind_route(stage_index);
    reset_stage();
    active = team;
    if (team == 2) {
        spawn(&players[1], 60);
#ifdef HAS_COMBAT_OVERHAUL
        if (hearts < 5)
            hearts = 5;
#endif
    }
    /* The complete OBJ atlas is about to replace the previous pose cache. */
    loaded[0] = loaded[1] = 12;
#ifdef HAS_ACTIONS
    motion_cache[0] = motion_cache[1] = 12;
#endif
    top_cache[0] = top_cache[1] = 0;
#ifdef CREWPAL_SIZE
    crew_dirty = crew_pick[0] || crew_pick[1] != 1;
    if (crew_dirty)
        loaded[0] = loaded[1] = 0;
    crew_names = 1;
#endif
#ifdef HAS_HOIST
    deck_visible = 0;
#endif
#ifdef HAS_CONVOY
    /* The full actor upload invalidates both shared pose caches. */
    bike_dirty = bike_restore = bike_part = bike_loading = bike_pose = 0;
    wall_restore = wall_ready = wall_dirty = wall_part = wall_drawn = 0;
    ride_load = heads_dirty = patrol_drawn = shown_hearts = 0;
    dot_mask = 0xfffe;
#endif
    shown_heat = shown_hull = 0;
    first_column = reload = blanked = map_dest = 0;
#ifdef SCORECARDS_SIZE
    if (route_request == 5) {
        active = 1;
        title = 1;
        route_dirty = 2;
        car = 160;
        hud = INTRO_ADDR;
    } else if (route_request == 4 && run_mode == ARCADE_RUN) {
        /* Same initial spacing as a fresh two-pad Story start. */
        spawn(&players[1], 72);
    } else if (run_mode == BOSS_RUN) {
        camera = ARENA;
        first_column = ARENA >> 3;
        area = PAGE_COUNT - 1;
        spawn(&players[0], ARENA + 54);
        spawn(&players[1], ARENA + 90);
        axle = hull = 0;
        rockets[0] = rockets[1] = 180;
        blasts = 5;
        start_boss();
    }
#endif
    label = 0xffff;
    for (i = 0; i < OAM_COUNT; i++)
        oamMemory[(i << 2) + 1] = 224;
#ifdef PV
    dot_mask = 0xfffe;
    scroll_street = scroll_sky = 0;
#endif
}

#ifdef SCORECARDS_SIZE
/* Restore the resident tiles first, then stream the last page through the
 * same 33-slot pattern ring and 64-column map used on a normal approach. */
static void arena_columns(u16 batch) {
    u16 n = (ARENA >> 3) + (batch << 2), i, addr;
    if (!batch)
#ifdef BANNER_SIZE
        dmaCopyVram(ct_scorecards + 3072, HUDMAP_ADDR + 32 + 21, 20);
#else
        dmaCopyVram(ct_scorecards + 3072, HUDMAP_ADDR + 32 + 22, 16);
#endif
    for (i = 0; i < 4; i++, n++) {
        dmaCopyVram(column_data(n), STREET_ADDR + 16 + (n % SLOTS) * (COLUMN_BYTES / 2),
                    COLUMN_BYTES);
        addr = STREETMAP_ADDR + 320 + (n & 31) + ((n & 32) << 5);
        REG_VMAIN = 0x81;
        REG_VMADDL = addr;
        REG_VMADDH = addr >> 8;
        dmaTransfer(0, 1, column_map(n), 0x18, MAP_BYTES);
        REG_VMAIN = 0x80;
    }
}
#endif

/* Keep one wait per update, including while the display is blanked.
 * Latch a fresh pair of actors before revealing the new district. */
static void change_district(void) {
    last = pad_keys[0];
#ifdef CREWPAL_SIZE
    crew_last = pad_keys[1];
#endif
    if (load_phase == 2)
        enter_district();
    if (load_phase == 3) {
        render();
        prepare_scroll();
    }
    campaign_state();
    /* A short transfer can finish inside the same VBlank. Let that blank
     * end before arming the next wait so each phase has its own frame. */
    while (REG_HVBJOY & 0x80) {
    }
    ct_game_wait();
#ifdef HAS_TRAFFIC_LAYER
    traffic_commit();
#endif
    if (load_phase == 1) {
        setScreenOff();
#ifdef BANNER_SIZE
        banner_phase = 0;
        setMainScreen(0x17);
#endif
    }
    else if (load_phase == 2) {
#ifdef GPANEL_SIZE
        if (gallery_restore) {
            bgSetGfxPtr(0, STREET_ADDR);
            setMainScreen(0x17);
            gallery_restore = 0;
        }
#endif
        shown = hud;
        bgSetMapPtr(2, shown, SC_32x32);
#ifdef PV
        bgSetScroll(0, 0, 0xffff);
        bgSetScroll(1, 0, 0xffff);
#else
        bgSetScrollX(0, 0);
        bgSetScrollX(1, 0);
#endif
    } else if (load_phase <= LOAD_PARTS + 2)
        upload_part(stage_index, load_phase - 3);
#ifdef SCORECARDS_SIZE
    else if (run_mode == BOSS_RUN && load_phase < LOAD_PARTS + 11)
        arena_columns(load_phase - LOAD_PARTS - 3);
#endif
    else {
#ifdef SCORECARDS_SIZE
        bgSetScrollX(0, camera);
        bgSetScrollX(1, horizon);
#endif
#ifdef CREWPAL_SIZE
        if (crew_dirty)
            crew_install();
#endif
        commit_poses();
        resume_screen();
        load_phase = 0;
#ifdef HAS_CONVOY
        route_request = route_choice = 0;
#endif
        return;
    }
    load_phase++;
}
