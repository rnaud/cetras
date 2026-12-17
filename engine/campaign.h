/* One-based district numbers in the replay trace, bit zero for district one. */
static void campaign_state(void) {
    telemetry[77] = stage_index + 1;
    telemetry[78] = load_phase;
    telemetry[79] = completed;
    telemetry[80] = album;
    telemetry[81] = rescued_total;
#ifdef HAS_CONVOY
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
    if (route_request == 3) {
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
    if (team == 2)
        spawn(&players[1], 60);
    /* The complete OBJ atlas is about to replace the previous pose cache. */
    loaded[0] = loaded[1] = 12;
#ifdef HAS_ACTIONS
    motion_cache[0] = motion_cache[1] = 12;
#endif
    top_cache[0] = top_cache[1] = 0;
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
    label = 0xffff;
    for (i = 0; i < OAM_COUNT; i++)
        oamMemory[(i << 2) + 1] = 224;
#ifdef PV
    dot_mask = 0xfffe;
    scroll_street = scroll_sky = 0;
#endif
}

/* Keep one wait per update, including while the display is blanked.
 * Latch a fresh pair of actors before revealing the new district. */
static void change_district(void) {
    last = pad_keys[0];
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
    if (load_phase == 1)
        setScreenOff();
    else if (load_phase == 2) {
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
    else {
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
