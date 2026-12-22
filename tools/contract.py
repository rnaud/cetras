"""Small, closed JSON contracts shared by the CLI, its validators and agents."""

import copy
import hashlib
import json
import re

import circuit
import entity_kinds
import rpg_text
import scene
import scene_fx


def obj(**fields):
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


def number(lo, hi):
    return dict(type="integer", minimum=lo, maximum=hi)


def array(item, lo, hi):
    return dict(type="array", items=item, minItems=lo, maxItems=hi)


def string(pattern):
    return dict(type="string", pattern=pattern)


ART = string("^[a-z][a-z0-9_]{0,47}$")
SCHEMA = obj(
    format={"const": 1},
    title=string("^[A-Z][A-Z0-9 .-]{0,20}$"),
    district=string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
    distance=number(256, 8192),
    movement=obj(
        speed=number(1, 4),
        jump=number(30, 90),
        gravity=number(2, 6),
        grace=number(0, 12),
        buffer=number(1, 12),
    ),
    rescue=array(number(12, 8180), 1, 8),
    guards=array(number(96, 8180), 0, 16),
    postcard=number(12, 8180),
    art=obj(
        sky=ART,
        street=ART,
        ground=ART,
        players=array(ART, 2, 2),
        runs=ART,
        car=ART,
        civilian=ART,
        guard=ART,
    ),
    melody=array(number(0, 96), 1, 128),
)
SCHEMA["properties"]["art"]["properties"].update(
    sky_crop=array(number(0, 8192), 4, 4),
    street_crop=array(number(0, 8192), 4, 4),
    street_bands=array(array(number(0, 8192), 2, 2), 1, 8),
    street_inset=number(0, 16),
    passing_rise=number(0, 24),
    street_repeat={"enum": ["wrap", "mirror", "panorama"]},
    briefs=obj(**{k: string(r"[^\r\n]{1,512}") for k in ("sky", "street", "ground")}),
    passing_frame=string("^[a-z0-9_]{1,48}$"),
)
RAMP = array(string("^[0-9a-fA-F]{6}$"), 15, 15)
SCHEMA["properties"]["palettes"] = obj(p1=RAMP, p2=RAMP)
CLIPS = {"idle": 3, "run": 8, "jump": 3, "land": 1, "win": 2}
POSE = obj(atlas=ART, frame=string("^[a-z0-9_]{1,48}$"))
POSE["properties"]["pin"] = string("^[a-f0-9]{64}$")
ACTOR = obj(
    source_palette=RAMP, **{name: array(POSE, n, n) for name, n in CLIPS.items()}
)
ACTOR["properties"]["details"] = obj(asset=ART, sha256=string("^[a-f0-9]{64}$"))
ACTOR["properties"]["expression_ticks"] = number(1, 120)
DETAILS = obj(
    version={"const": 1},
    height={"enum": [32, 40]},
    parts=array(obj(name=ART, rows=array(string("^[.0-9a-f]{1,32}$"), 1, 40)), 1, 128),
    placements=array(
        obj(
            atlas=ART,
            frame=POSE["properties"]["frame"],
            x=number(0, 31),
            y=number(0, 39),
            layers=array(obj(part=ART, dx=number(-31, 31), dy=number(-39, 39)), 1, 16),
        ),
        1,
        128,
    ),
)
SCHEMA["properties"]["facade_tint"] = obj(rgb=RAMP["items"], percent=number(0, 80))
SCHEMA["properties"]["awning_tint"] = obj(rgb=RAMP["items"], percent=number(0, 80))
SCHEMA["properties"]["animation"] = obj(
    version={"const": 1},
    idle_ticks=number(4, 120),
    land_ticks=number(1, 12),
    win_ticks=number(4, 90),
    p1=ACTOR,
    p2=ACTOR,
)
SCHEMA["properties"]["animation"]["properties"]["height"] = {
    "type": "integer",
    "enum": [32, 40, 48],
}
# The seat remains ID 17. These optional clips are appended at IDs 18..30.
ACTION_CLIPS = {"shoot": 3, "fire": 8, "up": 2}
ACTION_SET = obj(**{name: array(POSE, n, n) for name, n in ACTION_CLIPS.items()})
ACTION_SET["properties"]["head_rows"] = number(0, 16)
SCHEMA["properties"]["animation"]["properties"]["actions"] = obj(
    version={"const": 1}, p1=ACTION_SET, p2=ACTION_SET
)
SCHEMA["properties"]["animation"]["properties"]["actions"]["properties"]["reach"] = number(1, 6)
HEAVY_CLIPS = {
    "heavy_idle": 1, "heavy_run": 8, "heavy_shoot": 3, "heavy_fire": 8,
    "heavy_up": 2, "heavy_jump": 3, "heavy_land": 1,
}
HEAVY_POSE = dict(POSE, properties=dict(POSE["properties"], crop_below_anchor=number(1, 1)))
HEAVY_SET = obj(**{name: array(HEAVY_POSE, n, n) for name, n in HEAVY_CLIPS.items()})
SCHEMA["properties"]["animation"]["properties"]["actions"]["properties"]["heavy"] = obj(
    p1=HEAVY_SET, p2=HEAVY_SET
)
SPREAD_CLIPS = {name.replace("heavy_", "spread_"): count for name, count in HEAVY_CLIPS.items()}
SPREAD_SET = obj(**{name: array(HEAVY_POSE, n, n) for name, n in SPREAD_CLIPS.items()})
SCHEMA["properties"]["animation"]["properties"]["actions"]["properties"]["spread"] = obj(
    p1=SPREAD_SET, p2=SPREAD_SET
)
LOW_SET = obj(low=array(POSE, 2, 2))
LOW_SET["properties"].update(low_heavy=array(POSE, 2, 2), low_spread=array(POSE, 2, 2))
SCHEMA["properties"]["animation"]["properties"]["actions"]["properties"]["low"] = obj(
    p1=LOW_SET, p2=LOW_SET
)
SCHEMA["properties"]["vehicle"] = obj(
    version={"const": 1},
    start=number(32, 8160),
    speed16=number(32, 64),
    boost16=number(33, 80),
    accel16=number(1, 8),
    brake16=number(1, 12),
    jump=number(32, 72),
)
SCHEMA["properties"]["animation"]["properties"]["cast"] = obj(
    version={"const": 1}, cheer_frame=number(0, 255), cheer_ticks=number(18, 90)
)
POST = obj(x=number(96, 8180), source=number(0, 65535),
           idle={"enum": ["watch", "eat", "nap", "smoke", "argue"]})
POST["properties"].update(
    partner={"enum": [-1, 1]},
    descent=obj(camera=number(0, 7936), delay=number(0, 255), drift=number(0, 8)),
    role={"enum": ["soldier", "officer", "thrower"]},
    perch=number(128, 182),
    entry=obj(camera=number(0, 7936), delay=number(0, 255), start=number(96, 8180)),
)
POST["properties"]["entry"]["properties"]["direction"] = {"enum": ["right"]}
SCHEMA["properties"]["patrol"] = obj(version={"const": 1}, posts=array(POST, 1, 32))
SCHEMA["properties"]["patrol"]["properties"].update(
    animation=obj(idle=ART, march=ART), lead_x=number(48, 128),
    specials=obj(officer=ART, thrower=ART, items=ART, heavy_at=number(12, 8180)),
    lookahead=obj(start=number(0, 8180), end=number(0, 8180), lead_x=number(48, 127)),
    ride=obj(source=number(1, 65535), at=number(0, 7936)),
    sidecar=obj(source=number(1, 65535), at=number(0, 7936), x=number(0, 8180),
                camera=number(256, 7936), atlas=ART),
    barriers=obj(atlas=ART, posts=array(obj(source=number(1, 65535), at=number(0, 7936),
                                          x=number(512, 8180)), 1, 8)),
    spread=obj(source=number(1, 65535), at=number(0, 7936), x=number(12, 8180), items=ART),
)
SCHEMA["properties"]["patrol"]["properties"]["sidecar"]["properties"]["followups"] = array(
    obj(source=number(1, 65535), at=number(0, 7936), x=number(0, 8180),
        camera=number(256, 7936)), 1, 7
)
SCHEMA["properties"]["patrol"]["properties"]["convoy"] = obj(
    version={"const": 1}, atlas=ART,
    outpost=obj(x=number(256, 7900), top=number(128, 174)),
    rides=array(obj(source=number(1, 65535), x=number(32, 8160), at=number(0, 7936),
                    model={"enum": ["traction", "tram", "moto", "wing", "launch", "blind"]}), 1, 2),
    finale={"enum": ["mill", "draisine", "tank", "dirigible", "engine", "pump", "walker"]},
    rewards=array({"enum": ["heavy", "shotgun", "bombs", "rocket", "medal"]}, 1, 8),
    trucks=array(
        obj(source=number(1, 65535), at=number(0, 7936), troops={"const": 3}), 0, 3
    )
)
SCHEMA["properties"]["finale"] = obj(
    version={"const": 1},
    kind={"enum": ["sweeper"]},
    name=string("^[A-Z][A-Z0-9 .-]{0,11}$"),
    atlas=ART,
    poses=array(string("^[a-z0-9_]{1,48}$"), 4, 4),
    hp=number(16, 360),
    bell=number(42, 100),
    rush=number(24, 36),
    stall=number(30, 90),
    reverse=number(72, 110),
)
SCHEMA["properties"]["finale"]["properties"]["component"] = obj(
    atlas=ART, frame=string("^[a-z0-9_]{1,48}$"), hp=number(1, 32), stun=number(12, 180)
)
COUNTERS = ("shell", "high", "low", "double", "double_drop")
# Minimum periods include the last projectile's travel to the left edge.
# Index in this order is the cartridge opcode in engine/sequence.h.
ARENA_PERIOD = dict(ram=160, burst=120, shell=86, troops=324, push=104,
                    stomp=132, pulse=146, vent=132)
SCHEMA["properties"]["finale"]["properties"].update(
    attack={"enum": ["dive", "surge", "charge", "sequence"]},
    cycles=array(obj(percent=number(1, 100), moves=array(obj(
        action={"enum": list(ARENA_PERIOD)}, period=number(1, 360)), 1, 5)), 1, 3),
    pattern=array(obj(bell=number(36, 100), stall=number(30, 90),
                      reverse=number(72, 120), counter={"enum": list(COUNTERS)}), 3, 3),
)
# A bar is one group of straight eighths in 3/4 or 4/4.
CUES = ("street", "room", "drive", "boss", "clear")
BAR = obj(
    reed=array(number(-1, 88), 6, 8),
    bass=array(number(-1, 88), 6, 8),
    brush=array(number(0, 3), 6, 8),
)
CUE = obj(
    beats={"enum": [3, 4]},
    ticks=number(10, 24),
    bars=array(BAR, 1, 32),
    order=array(number(0, 31), 1, 64),
)
SCHEMA["properties"]["score"] = obj(
    version={"const": 1},
    levels=array(number(1, 64), 3, 3),
    **dict.fromkeys(CUES, CUE),
)
LEDGE = array(number(0, 255), 3, 3)
SCHEMA["properties"]["awning"] = LEDGE
PAGE = obj(
    name=string("^[A-Z][A-Z0-9 .-]{0,11}$"),
    shift=number(0, 255),
    platforms=array(LEDGE, 0, 2),
    material={"enum": ["awning", "timber"]},
    scenery=array(
        obj(
            atlas=ART,
            frame=string("^[a-z0-9_]{1,48}$"),
            left=number(0, 255),
            bottom=number(81, 191),
            width=number(1, 256),
        ),
        0,
        12,
    ),
    exit={"enum": ["open", "rescue"]},
)
PAGE["properties"]["setback"] = number(0, 48)
SCHEMA["properties"]["sections"] = obj(version={"const": 1}, pages=array(PAGE, 1, 32))
SCHEMA["properties"]["sections"]["properties"]["upper_rescues"] = array(
    number(12, 8180), 0, 8
)
SCHEMA["properties"]["sections"]["properties"]["hoist"] = obj(
    version={"const": 1},
    center=number(24, 8168), rescue=number(12, 8180),
    high=number(128, 168), low=number(144, 180), dwell=number(16, 120),
)
SCHEMA["properties"]["sections"]["properties"]["sky_travel"] = number(0, 2048)
SCHEMA["properties"]["sections"]["properties"]["room"] = obj(
    name=string("^[A-Z][A-Z0-9 .-]{0,17}$"),
    background=ART,
    ledge=LEDGE,
    hold=number(1, 60),
    exit=obj(atlas=ART, frame=string("^[a-z0-9_]{1,48}$")),
    card=obj(atlas=ART, frame=string("^[a-z0-9_]{1,48}$")),
)
# A separate closed contract keeps street-only fields out of new puzzle projects.
common = SCHEMA["properties"]
CIRCUIT = obj(
    **{k: common[k] for k in (
        "format", "title", "district", "distance", "movement", "melody",
        "animation", "palettes",
    )},
    art=obj(sky=ART, street=ART, ground=ART, lamps=ART),
    sections=obj(version={"const": 1}, pages=array(PAGE, 1, 32)),
    circuit=obj(
        version={"const": 1},
        boards=array(obj(initial=number(0, 14), raised=number(0, 15),
                         switches=array(number(1, 15), 4, 4)), 1, 32),
    ),
)
CIRCUIT["properties"]["art"]["properties"]["briefs"] = common["art"]["properties"]["briefs"]
CIRCUIT["properties"]["score"] = common["score"]
CIRCUIT["properties"]["facade_tint"] = common["facade_tint"]
for layout in (SCHEMA, CIRCUIT):
    layout["properties"]["sections"]["properties"]["tile_storage"] = {"enum": ["shared", "pages"]}
NATIVE = obj(format={"const": 1}, title=common["title"],
             native=obj(version={"const": 1}, banks={"enum": [8, 16, 32, 64, 128]},
                        audio={"enum": ["required", "silent"]}))
# All addresses use hardware units. Byte counts describe transfer lengths.
def memory_region(address, last):
    region = obj(owner=ART)
    region["properties"].update({
        address: number(0, last), "align": number(1, last + 1),
        "bytes": number(2, (last + 1) * 2), "assets": array(ART, 1, 128),
        "skip_bytes": number(0, 32767), "take_bytes": number(2, 32768),
    })
    return region


OAM_RANGE = obj(owner=ART, slots=number(1, 128))
OAM_RANGE["properties"]["slot"] = number(0, 127)
CHANNEL = obj(owner=ART, mode={"enum": ["dma", "hdma"]})
CHANNEL["properties"]["channel"] = number(0, 7)
UPLOAD = obj(owner=ART, bytes=number(2, 65536))
UPLOAD["properties"].update(offset_bytes=number(0, 65534), asset=ART)
LAYOUT = obj(version={"const": 1}, vram=array(memory_region("word", 32767), 1, 128))
LAYOUT["properties"].update(
    cgram=array(memory_region("color", 255), 1, 128),
    oam=array(OAM_RANGE, 1, 128), channels=array(CHANNEL, 1, 8),
    vblank=obj(limit_bytes=number(1, 65536), oam_bytes=number(0, 544),
               uploads=array(UPLOAD, 0, 128)))
NATIVE["properties"]["native"]["properties"]["layout"] = LAYOUT

PHASE = obj(ticks=number(1, 600), dx=number(-4, 4), dy=number(-4, 4),
            frame=string("^[a-z0-9_]{1,48}$"), effect={"enum": list(scene.EFFECTS)})
PHASE["properties"]["palette"] = number(2, 5)
COLLIDER = obj(layer={"enum": ["team", "p1", "p2"]},
               half_width=number(1, 16), half_height=number(1, 16))
PROGRAM = array(PHASE, 1, 8)
COMPONENTS = obj(version={"const": 1},
                 colliders=array(obj(id=ART, **COLLIDER["properties"]), 0, 64),
                 behaviors=array(obj(id=ART, phases=PROGRAM), 0, 64))
BEHAVIOR_REF = obj(ref=ART)
BEHAVIOR_REF["properties"]["mirror"] = {"enum": ["x", "y", "xy"]}
ENTITY = obj(id=ART, x=number(16, 8176), y=number(48, 180),
             collider={"oneOf": [COLLIDER, ART]},
             phases={"oneOf": [PROGRAM, BEHAVIOR_REF]})
ENTITY["properties"]["after"] = {"oneOf": [ART, array(ART, 1, scene.CAPACITY - 1)]}
ENTITY["properties"]["until"] = {"oneOf": [ART, array(ART, 1, scene.CAPACITY - 1)]}
ENTITY["properties"]["counts"] = {"type": "boolean"}
ENTITY["properties"]["grants"] = {"enum": ["speed", "jump", "heart", "shot"]}
OBJECTIVE = obj(collect=number(0, scene.CAPACITY), finish={"enum": ["instant", "exit"]})
OBJECTIVE["properties"]["require"] = array(ART, 1, scene.CAPACITY)
SCENE_RULES = {
    "type": "object",
    "required": [],
    "properties": {
        "immunity_ticks": number(1, 300),
        "hazard_damage": number(1, 3),
        "stomp_bounce": number(0, 90),
    },
    "additionalProperties": False,
}
SCENE_CAMERA = {
    "type": "object",
    "required": [],
    "properties": {
        "mode": {"enum": list(scene.CAMERAS)},
        "lock_x": number(0, 8192),
        "left_margin": number(16, 240),
        "right_margin": number(16, 240),
        "min_x": number(0, 8192),
        "max_x": number(0, 8192),
        "max_speed": number(1, 16),
    },
    "additionalProperties": False,
}
SCENE = obj(
    **{k: CIRCUIT["properties"][k] for k in CIRCUIT["required"] if k not in ("art", "circuit")},
    art=obj(sky=ART, street=ART, ground=ART, objects=ART),
    scene=obj(version={"const": 1}, camera_lead=number(48, 200), hearts=number(1, 3),
              instruction=string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
              objective=OBJECTIVE,
              entities=array(ENTITY, 1, scene.CAPACITY)),
)
SCENE["properties"]["art"]["properties"]["title_banner"] = ART
SCENE["properties"]["art"]["properties"]["hud_portrait"] = ART
SCENE["properties"]["art"]["properties"]["ui_frame"] = dict(ART, description=(
    "framed HUD and menu pieces: a 64x16 sheet of 8x8 tiles (corner, beam, pillar, joint, ribbon, "
    "jewel, dash, bullet / plaque_corner, plaque_edge, plaque_side, fill, cell_empty, cell_lit, "
    "socket, pip_socket), indices 0..3, palettes text, accent, highlight, recess and backdrop; "
    "needs scene.hud_frame (docs/kit-art.md §2.6)"))
SCENE["properties"]["art"]["properties"]["ui_font"] = dict(ART, description=(
    "framed HUD and menu font: a 104x24 sheet of 8x8 glyphs, A-Z, 0-9, '-' and '.', 13 to a row, "
    "indices 0..3 (1 shadow, 2 and 3 tones); needs scene.hud_frame (docs/kit-art.md §2.6)"))
SCENE["properties"]["art"]["properties"]["horizon"] = ART
SCENE["properties"]["art"]["properties"]["platform"] = ART
SCENE["properties"]["art"]["properties"]["weapon"] = ART
SCENE["properties"]["art"]["properties"]["shmup_pack"] = ART
SCENE["properties"]["art"]["properties"]["rungun_pack"] = ART
SCENE["properties"]["art"]["properties"]["topdown_tiles"] = ART
SCENE["properties"]["art"]["properties"]["topdown_sprites"] = ART
SCENE["properties"]["art"]["properties"]["kart_sprites"] = ART
SCENE["properties"]["art"]["properties"]["kart_pylons"] = ART
SCENE["properties"]["art"]["properties"]["fighter_sprites"] = ART
SCENE["properties"]["art"]["properties"]["platformer_tiles"] = ART
SCENE["properties"]["art"]["properties"]["platformer_sprites"] = ART
SCENE["properties"]["art"]["properties"]["rpg_tiles"] = ART
SCENE["properties"]["art"]["properties"]["rpg_battle_bg"] = ART
SCENE["properties"]["art"]["properties"]["rpg_overworld"] = ART
SCENE["properties"]["art"]["properties"]["rpg_battle_sprites"] = ART
SCENE["properties"]["scene"]["properties"]["components"] = COMPONENTS
SCENE["properties"]["scene"]["properties"]["rules"] = SCENE_RULES
SCENE["properties"]["scene"]["properties"]["camera"] = SCENE_CAMERA
SCENE["properties"]["scene"]["properties"]["hud_frame"] = {"type": "boolean"}
SCENE["properties"]["scene"]["properties"]["menu"] = dict(
    type="object", required=[], additionalProperties=False,
    description="layout of the framed title menu and clear screen; needs scene.hud_frame "
                "(docs/kit-art.md §2.6). Left out, the kit's usual layout is kept.",
    properties=dict(
        title=dict(
            type="object", required=[], additionalProperties=False,
            description="the title menu over art.title_banner",
            properties=dict(
                layout=dict(enum=["panel", "frameless"],
                            description="panel: a framed box (default); frameless: shadowed letters over the banner"),
                position=dict(enum=["bottom", "top", "centre", "left", "right"],
                              description="where the box sits (default bottom); left and right are centred vertically"),
                x=dict(number(0, 31), description="box column, overriding position"),
                y=dict(number(0, 27), description="box row, overriding position"),
                width=dict(number(4, 32), description="box width in tiles, frame included (default 28)"),
                height=dict(number(1, 28), description="box height in tiles, frame included (default 12)"),
                align=dict(enum=["centre", "left"], description="text alignment in the box (default centre)"),
                start_bar=dict(type="boolean",
                               description="put PRESS START in its own bar on rows 25-27 (default false)"),
                lines=dict(array(string("^[A-Z0-9][A-Z0-9 .-]{0,29}$"), 1, 8), description=(
                    "the menu's lines above the prompt, replacing the kit's (start, saves, controls, "
                    "tagline); the first is drawn in the accent palette, the rest in text. Say what "
                    "the kit does: START begins, X START resumes a save, P2 START joins co-op")),
                items=dict(array(dict(
                    type="object", required=["action"], additionalProperties=False,
                    properties=dict(
                        action=dict(enum=["start", "coop", "continue"], description=(
                            "start: a new game; coop: a new game with player 2 in (the rival in a "
                            "fighter); continue: the save, shown only when there is one")),
                        label=dict(string("^[A-Z0-9][A-Z0-9 .-]{0,19}$"), description=(
                            "default 1 PLAYER, 2 PLAYERS or CONTINUE")),
                    )), 1, 3), description=(
                    "a menu of choices with a cursor, in place of lines, prompt and start_bar; the "
                    "default layout is then frameless, sized to the words")),
                cursor=dict(oneOf=[
                    dict(type="string", enum=["jewel", "bullet"]),
                    dict(type="object", required=["tiles", "size"], additionalProperties=False,
                         properties=dict(
                             tiles=dict(array(number(0, 511), 1, 4),
                                        description="first tile of each animation frame, in the kit's sprite sheet"),
                             size=dict(enum=[8, 16, 32], description="one of the kit's two sprite sizes"),
                             palette=number(0, 7), flip=dict(type="boolean", description="mirror it"),
                             dx=dict(number(-32, 32), description="pixels right of its place beside the choice"),
                             dy=number(-16, 16)))],
                    description=("what marks the choice: a ui_frame piece (default jewel), or one of "
                                 "the game's own sprites")),
                letters=dict(enum=["small", "block", "stencil", "serif", "italic", "round"], description=(
                    "small: the 8x8 ui_font (default); the others are bold letters 16 pixels high, "
                    "shaded and outlined; frameless only")),
                colors=dict(type="object", required=[], additionalProperties=False, properties={
                    k: dict(array(string("^[0-9a-fA-F]{6}$"), 3, 3), description=d) for k, d in (
                        ("idle", "outline, lower and upper tone of the other choices"),
                        ("lit", "the same for the choice under the cursor"),
                        ("glow", "lit pulses toward this"))},
                    description="the title's own menu colours; needs art.title_banner"),
                selected=dict(enum=["accent", "text"], description=(
                    "the palette of the choice under the cursor (default accent); the others use "
                    "the other one. Pick the brighter")),
                prompt=dict(string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
                            description="the prompt line (default PRESS START TO BEGIN)"),
            ),
        ),
        clear=dict(
            type="object", required=[], additionalProperties=False,
            description="the clear (victory) screen",
            properties=dict(
                layout=dict(enum=["panel", "full", "minimal"],
                            description="panel: header plaque and boxed results (default); full: full-width "
                                        "header and letter-spaced result lines over the stage art; minimal: "
                                        "one banner strip on rows 7-11"),
                start_bar=dict(type="boolean",
                               description="show the PRESS START TO REPLAY bar on rows 25-27 (default: "
                                           "true for full, false for minimal; panel always has it)"),
            ),
        ),
    ),
)
SCENE["properties"]["scene"]["properties"]["hud_style"] = {
    "enum": [
        "classic",
        "clockwork_duel",
        "crystal_cavern",
        "diesel_cockpit",
        "desert_tablet",
        "steel_tactical",
        "brass_sonar",
        "celestial_grimoire",
    ]
}
SCENE_GRAPHICS = {
    "type": "object",
    "required": [],
    "properties": {
        "parallax": obj(sky_shift=number(0, 3)),
        "water": {
            "type": "object",
            "required": ["line"],
            "properties": {
                "line": number(32, 216),
                "cyan": number(0, 31),
                "mode": {"enum": ["add", "sub"]},
                "shimmer": {"type": "boolean"},
            },
            "additionalProperties": False,
        },
        "lighting": {
            "type": "object",
            "required": ["mode"],
            "properties": {
                "mode": {"enum": list(scene_fx.LIGHT_MODES)},
                "r": number(0, 31),
                "g": number(0, 31),
                "b": number(0, 31),
            },
            "additionalProperties": False,
        },
        "particles": {
            "type": "object",
            "required": ["kind", "count"],
            "properties": {
                "kind": {"enum": list(scene_fx.PARTICLE_KINDS)},
                "count": number(1, 6),
                "speed_x": number(-3, 3),
                "speed_y": number(-3, 3),
                "palette": number(2, 5),
            },
            "additionalProperties": False,
        },
        "transition": obj(fade_ticks=number(1, 30)),
        "attachments": array(
            {
                "type": "object",
                "required": ["id", "owner", "dx", "dy"],
                "properties": {
                    "id": ART,
                    "owner": {"enum": ["p1", "p2"]},
                    "dx": number(-24, 24),
                    "dy": number(-24, 24),
                    "tile_offset": number(0, 16),
                    "palette": number(2, 5),
                },
                "additionalProperties": False,
            },
            1,
            2,
        ),
        "clips": array(
            obj(id=ART, frames=array(ART, 1, 16), ticks=number(1, 60)),
            1,
            16,
        ),
    },
    "additionalProperties": False,
}
SCENE_LEVEL = {
    "type": "object",
    "required": ["id", "name", "objective", "entities"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "dialogue": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "distance": number(256, 1024),
        "water_line": number(32, 216),
        "tint": obj(rgb=string("^[0-9a-f]{6}$"), percent=number(0, 80)),
        "objective": OBJECTIVE,
        "entities": array(ENTITY, 1, scene.CAPACITY),
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["graphics"] = SCENE_GRAPHICS
SCENE["properties"]["scene"]["properties"]["levels"] = array(SCENE_LEVEL, 1, 8)
SCENE["properties"]["scene"]["properties"]["saves"] = {"type": "boolean"}
SCENE["properties"]["scene"]["properties"]["combat"] = {
    "type": "object",
    "required": ["enabled"],
    "properties": {"enabled": {"type": "boolean"}},
    "additionalProperties": False,
}
SCENE_SHMUP_WAVE = {
    "type": "object",
    "required": ["frame", "kind", "y"],
    "properties": {
        "frame": number(1, 6000),
        # weaver, striker, powerup, turret, diver, block, torpedo (or jelly,
        # nautilus, pod, mine, dart, reef, homing) or a scene.shmup.kinds name
        "kind": string("^[a-z][a-z0-9_]{0,15}$"),
        "y": number(48, 178),
        "hp": number(1, 24),
        "speed": number(1, 5),
        "fire_rate": number(0, 120),
        "count": number(1, 8),
        "gap": number(6, 90),
        "dy": number(-40, 40),
    },
    "additionalProperties": False,
}
SCENE_SHMUP_BOSS = {
    "type": "object",
    "required": ["name", "kind", "hp"],
    "properties": {
        "name": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "kind": {"enum": ["spread", "swoop", "barrage", "leviathan", "manta", "kraken"]},
        "hp": number(4, 160),
        "speed": number(1, 4),
        "fire_rate": number(16, 120),
    },
    "additionalProperties": False,
}
SCENE_SHMUP_CURRENT = {
    "type": "object",
    "required": ["frame_start", "frame_end", "x_min", "x_max"],
    "properties": {
        "frame_start": number(1, 6000),
        "frame_end": number(2, 6000),
        "x_min": number(16, 240),
        "x_max": number(24, 248),
        "dx": number(-2, 2),
        "dy": number(-2, 2),
    },
    "additionalProperties": False,
}
SCENE_SHMUP_TERRAIN = {
    "type": "object",
    "required": ["frame_start", "frame_end"],
    "properties": {
        "frame_start": number(1, 6000),
        "frame_end": number(2, 6000),
        "top_y": number(44, 112),
        "bot_y": number(120, 184),
    },
    "additionalProperties": False,
}
SCENE_SHMUP_STAGE = {
    "type": "object",
    "required": ["id", "name", "dialogue", "waves", "boss"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "dialogue": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "water_line": number(32, 216),
        "tint": obj(rgb=string("^[0-9a-f]{6}$"), percent=number(0, 80)),
        "waves": array(SCENE_SHMUP_WAVE, 1, 64),
        "currents": array(SCENE_SHMUP_CURRENT, 0, 8),
        "terrain": array(SCENE_SHMUP_TERRAIN, 0, 8),
        "boss": SCENE_SHMUP_BOSS,
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["shmup"] = {
    "type": "object",
    "required": ["stages"],
    "properties": {
        "stages": array(SCENE_SHMUP_STAGE, 1, 6),
        "kinds": array(entity_kinds.schema(number, string, array, obj, ("blast",),
                                           game_flags=("smoke", "sturdy", "heavy", "rises")), 1, 16),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "player_speed": number(1, 4),
        "charge_ticks": number(8, 48),
        "wave_damage": number(1, 12),
    },
    "additionalProperties": False,
}
SCENE_RUNGUN_SPAWN = {
    "type": "object",
    "required": ["x", "kind"],
    "properties": {
        "x": number(140, 2400),
        "y": number(72, 188),
        # trooper, grenadier, sniper, tank, crate, pickup or a scene.rungun.kinds name
        "kind": string("^[a-z][a-z0-9_]{0,15}$"),
        "hp": number(1, 24),
        "fire_rate": number(0, 120),
        "drop": {"enum": ["none", "spread", "heavy", "grenades", "heart"]},
    },
    "additionalProperties": False,
}
SCENE_RUNGUN_BOSS = {
    "type": "object",
    "required": ["name", "kind", "hp"],
    "properties": {
        "name": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "kind": {"enum": ["tank", "gunship", "mech"]},
        "hp": number(6, 160),
        "speed": number(1, 4),
        "fire_rate": number(18, 120),
    },
    "additionalProperties": False,
}
SCENE_RUNGUN_PLAT = array(number(0, 2400), 3, 3)
SCENE_RUNGUN_STAGE = {
    "type": "object",
    "required": ["id", "name", "dialogue", "spawns", "boss"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "dialogue": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "length": number(384, 2400),
        "sky": ART,
        "street": ART,
        "tint": obj(rgb=string("^[0-9a-f]{6}$"), percent=number(0, 80)),
        "platforms": array(SCENE_RUNGUN_PLAT, 0, 16),
        "spawns": array(SCENE_RUNGUN_SPAWN, 1, 48),
        "boss": SCENE_RUNGUN_BOSS,
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["rungun"] = {
    "type": "object",
    "required": ["stages"],
    "properties": {
        "stages": array(SCENE_RUNGUN_STAGE, 1, 6),
        "kinds": array(entity_kinds.schema(number, string, array, obj, ("tumble", "shatter", "blast")), 1, 16),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
    },
    "additionalProperties": False,
}
SCENE_TOPDOWN_ENEMY = {
    "type": "object",
    "required": ["x", "y", "kind"],
    "properties": {
        "x": number(24, 232),
        "y": number(48, 176),
        # slime, knight, archer, boss or a scene.topdown.kinds name
        "kind": string("^[a-z][a-z0-9_]{0,15}$"),
        "hp": number(1, 60),
    },
    "additionalProperties": False,
}
SCENE_TOPDOWN_ROOM = {
    "type": "object",
    "required": ["id", "name", "dialogue", "grid"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,8}$"),  # the HUD shows 9 characters
        "dialogue": string("^[A-Z0-9][A-Z0-9 .-]{0,27}$"),
        "theme": {"enum": ["overworld", "dungeon", "sanctum"]},
        "grid": dict(array(string("^[.#~BSLGCPXN]{16}$"), 10, 10), description=(
            "10 rows of 16 cells. . floor; # wall; ~ water or pit (boomerang and arrows "
            "fly over); B bush or pot (sword cuts it, may drop a pickup); S switch (step "
            "or boomerang opens the room's gates); L locked door (opens with a key); G "
            "gate (opens when the switch is on or the room's enemies are cleared); C "
            "chest (grants chest_item; a relic clears the game); P torch or pillar "
            "(solid, projectiles fly over); X cracked wall (bombs open it); N elder "
            "(gives bombs and heals)")),
        "exits": {
            "type": "object",
            "required": [],
            "properties": {
                "north": number(-1, 15),
                "east": number(-1, 15),
                "south": number(-1, 15),
                "west": number(-1, 15),
            },
            "additionalProperties": False,
        },
        "chest_item": {"enum": ["none", "key", "boomerang", "sword", "heart", "relic", "bombs"]},
        "enemies": array(SCENE_TOPDOWN_ENEMY, 0, 6),
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["topdown"] = {
    "type": "object",
    "required": ["rooms"],
    "properties": {
        "rooms": array(SCENE_TOPDOWN_ROOM, 1, 16),
        "kinds": array(entity_kinds.schema(number, string, array, obj, ("loot", "relic"), game_flags=("solid",)), 1, 16),
        "start_room": number(0, 15),
        "start_x": number(24, 232),
        "start_y": number(48, 176),
        "start_boomerang": {"type": "boolean"},
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
    },
    "additionalProperties": False,
}
SCENE_KART_WP = array(number(80, 944), 2, 2)
SCENE_KART_TRACK = {
    "type": "object",
    "required": ["id", "name", "dialogue", "theme", "laps", "waypoints"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),  # the HUD shows 11 characters
        "dialogue": string("^[A-Z0-9][A-Z0-9 .!?/-]{0,27}$"),
        "theme": {"enum": ["meadow", "canyon", "starlight", "cloud_arch", "rust_mesa", "aether_peak"]},
        "horizon": ART,
        "laps": number(1, 5),
        "road_width": number(48, 120),
        "rivals": number(0, 3),
        "rival_speed": number(16, 48),
        "waypoints": array(SCENE_KART_WP, 6, 16),
        "boosts": array(number(0, 15), 0, 6),
        "items": array(number(0, 15), 0, 6),
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["kart"] = {
    "type": "object",
    "required": ["tracks"],
    "properties": {
        "tracks": array(SCENE_KART_TRACK, 1, 4),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z][A-Z0-9 .-]{0,17}$"),
    },
    "additionalProperties": False,
}
SCENE_FIGHTER_STAGE = {
    "type": "object",
    "required": ["id", "name", "opponent", "dialogue"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "opponent": string("^[A-Z][A-Z0-9 .-]{0,7}$"),  # the HUD shows 8 characters
        "dialogue": string("^[A-Z0-9][A-Z0-9 .!?/-]{0,27}$"),
        "bg": ART,
        "hp": number(16, 120),
        "ai_level": number(1, 5),
        "palette": {"enum": ["cobalt", "emerald", "crimson", "gold", "shadow"]},
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["fighter"] = {
    "type": "object",
    "required": ["stages"],
    "properties": {
        "stages": array(SCENE_FIGHTER_STAGE, 1, 6),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
    },
    "additionalProperties": False,
}
SCENE_PLATFORMER_ENEMY = {
    "type": "object",
    "required": ["x", "y", "kind"],
    "properties": {
        "x": number(16, 496),
        "y": number(48, 192),
        "kind": string("^[a-z][a-z0-9_]{0,15}$"),
        "hp": number(1, 40),
    },
    "additionalProperties": False,
}
# Entity kinds (core/include/cetras/entity.h). An entry named drone, turret,
# boss or orb changes that built-in kind; other names add kinds.
# tools/scene_platformer.py checks names and references.
SCENE_PLATFORMER_KIND = entity_kinds.schema(number, string, array, obj, ("burst", "boss"))
SCENE_PLATFORMER_MOVER = array(number(16, 496), 3, 3)
SCENE_PLATFORMER_STAGE = {
    "type": "object",
    "required": ["id", "name", "dialogue", "grid"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "dialogue": string("^[A-Z0-9][A-Z0-9 .!?/-]{0,27}$"),
        "grid": dict(array(string(r"^[.#W/=^FG\\]{32}$"), 10, 10), description=(
            "10 rows of 32 cells. . sky; # floor; W wall; / ramp up (left to right); \\ "
            "ramp down; = one-way platform; ^ spikes; F checkpoint flag; G gem")),
        "tint": obj(rgb=string("^[0-9a-f]{6}$"), percent=number(0, 80)),
        "movers": array(SCENE_PLATFORMER_MOVER, 0, 2),
        "enemies": array(SCENE_PLATFORMER_ENEMY, 0, 6),
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["platformer"] = {
    "type": "object",
    "required": ["stages"],
    "properties": {
        "stages": array(SCENE_PLATFORMER_STAGE, 1, 6),
        "kinds": array(SCENE_PLATFORMER_KIND, 1, 16),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
    },
    "additionalProperties": False,
}
SCENE_RPG_ENEMY = {
    "type": "object",
    "required": ["name", "hp", "atk", "def", "xp"],
    "properties": {
        "name": string("^[A-Z][A-Z0-9 .-]{0,13}$"),
        "hp": number(10, 240),
        "atk": number(2, 40),
        "def": number(0, 20),
        "xp": number(5, 99),
        "weak_magic": {"type": "boolean"},
        "boss": {"type": "boolean"},
        # Sprite cells of the rpg_overworld / rpg_battle_sprites sheets
        # (tools/rpg_art.py SPRITE_SLOTS): a name, or the OAM tile number.
        # A boss always draws boss_small / boss_idle in palette 7.
        "ow_tile": {"oneOf": [number(0, 511), {"type": "string", "enum": sorted(rpg_text.OW_TILES)}],
                    "description": "overworld sprite: wisp (10) or sentinel (12); ignored for a boss"},
        "bt_tile": {"oneOf": [number(0, 511), {"type": "string", "enum": sorted(rpg_text.BT_TILES)}],
                    "description": "battle sprite: moth (64), automaton (68) or stalker (72); ignored for a boss"},
        "pal": {"oneOf": [number(0, 7), {"type": "string", "enum": sorted(rpg_text.SPRITE_PALS)}],
                "description": "sprite palette: moth (4), automaton (5), stalker (6), or 0-7; ignored for a boss"},
    },
    "additionalProperties": False,
}
SCENE_RPG_ROOM = {
    "type": "object",
    "required": ["id", "name", "dialogue", "grid"],
    "properties": {
        "id": ART,
        "name": string("^[A-Z][A-Z0-9 .-]{0,10}$"),
        "dialogue": string("^[A-Z0-9][A-Z0-9 .!?/-]{0,27}$"),
        "grid": dict(array(string("^[.#~F,C=P]{16}$"), 10, 10), description=(
            "10 rows of 16 cells. . grass (walk); # wall; ~ water (solid); F fountain "
            "(solid, heals HP and MP); , plaza (walk); C chest (solid, gives loot once); "
            "= bridge (walk); P portal (walk)")),
        "exits": {
            "type": "object",
            "required": [],
            "properties": {
                "n": number(0, 7), "s": number(0, 7), "w": number(0, 7), "e": number(0, 7),
            },
            "additionalProperties": False,
        },
        "npc": {
            "type": "object",
            "required": ["x", "y"],
            "properties": {"x": number(16, 224), "y": number(40, 176), "msg": dict(number(0, 7), description=(
                "index into scene.rpg.npc_lines; talking also restores the party's HP and MP"))},
            "additionalProperties": False,
        },
        "chest": {
            "type": "object",
            "required": ["tx", "ty"],
            "properties": {"tx": number(1, 14), "ty": number(1, 8), "reward": dict(number(0, 1), description=(
                "0: two items (scene.rpg.text.chest_items); 1: a charm, +3 attack "
                "(scene.rpg.text.chest_charm)"))},
            "additionalProperties": False,
        },
        "encounters": array({
            "type": "object",
            "required": ["enemy", "x", "y"],
            "properties": {"enemy": number(0, 7), "x": number(16, 224), "y": number(40, 176),
                           "battle_bg": dict(ART, description=(
                               "this fight's battle backdrop (an art name, 256x144, as art.rpg_battle_bg); "
                               "default: the room's battle_bg, else art.rpg_battle_bg"))},
            "additionalProperties": False,
        }, 0, 2),
        "battle_bg": dict(ART, description=(
            "battle backdrop for this room's encounters (an art name, 256x144, as art.rpg_battle_bg); "
            "a game has at most 4 backdrops, art.rpg_battle_bg included")),
    },
    "additionalProperties": False,
}
SCENE["properties"]["scene"]["properties"]["rpg"] = {
    "type": "object",
    "required": ["rooms", "enemies"],
    "properties": {
        "rooms": array(SCENE_RPG_ROOM, 1, 8),
        "enemies": array(SCENE_RPG_ENEMY, 1, 8),
        "start_room": number(0, 7),
        "start_x": number(16, 224),
        "start_y": number(40, 176),
        "stage_label": string("^[A-Z][A-Z0-9 .-]{0,6}$"),
        "clear_label": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_title": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_subtitle": string("^[A-Z][A-Z0-9 .-]{0,11}$"),
        "clear_banner": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_perfect": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        "clear_good": string("^[A-Z0-9][A-Z0-9 .-]{0,17}$"),
        # Party, arts and messages; each defaults to Astral Loom's (tools/rpg_text.py).
        "party": dict(array({
            "type": "object",
            "required": [],
            "properties": {
                "name": string("^[A-Z][A-Z0-9 .-]{0,4}$"),
                "hp": number(10, 99),
                "mp": number(0, 99),
                "atk": number(1, 40),
                "hp_per_level": dict(number(0, 20), description=(
                    "max HP added at each level-up (default 6); hp plus three level-ups must stay at 99 or less")),
                "mp_per_level": dict(number(0, 20), description=(
                    "max MP added at each level-up (default 3); mp plus three level-ups must stay at 99 or less")),
                "atk_per_level": dict(number(0, 9), description=(
                    "attack is atk + atk_per_level x level (levels 1-4; default 2)")),
            },
            "additionalProperties": False,
        }, 2, 2), description="the two heroes and their level-up gains"),
        "arts": dict(array(array({"oneOf": [string("^[A-Z][A-Z0-9 .-]{0,8}$"), {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": string("^[A-Z][A-Z0-9 .-]{0,8}$"),
                "cost": dict(number(0, 20), description="MP the art takes"),
                "effect": {"type": "string", "enum": list(rpg_text.ART_EFFECTS), "description": (
                    "damage: hits the foe; heal: restores power HP to both heroes; shred: hits the foe, "
                    "halves its defence and weakens its attacks for the rest of the battle")},
                "power": dict(number(1, 60), description="damage before level and charms, or HP healed"),
                "per_level": dict(number(0, 9), description="damage added per hero level (damage and shred)"),
                "weak": dict({"type": "boolean"}, description="1.5x damage against weak_magic foes"),
            },
            "additionalProperties": False,
        }]}, 2, 2), 2, 2), description=(
            "each hero's two arts: a menu name (up to 9 characters; the slot keeps its default rule) or "
            "an object that also sets cost, effect, power, per_level and weak. Defaults: hero 1 a 4 MP "
            "bolt (damage 14 + 3/level, weak) and a 5 MP heal (22 HP); hero 2 a 4 MP strike (damage "
            "18 + 3/level) and a 5 MP shred (13 + 2/level). The menu adds the MP cost")),
        "item_label": dict(string("^[A-Z][A-Z0-9 .-]{0,4}$"), description="the item's name in the HUD"),
        "level_xp": dict(array(number(1, 99), 3, 3), description="XP that reaches levels 2, 3 and 4"),
        "npc_lines": dict(array(string(rpg_text.TEXT_PATTERN), 1, 8),
                          description="what an NPC says; rooms[].npc.msg picks one"),
        "text": {
            "type": "object",
            "required": [],
            "properties": {key: (string("^(|" + rpg_text.TEXT_PATTERN[1:-1] + ")$") if key in rpg_text.TEXT_OPTIONAL
                                 else string(rpg_text.TEXT_PATTERN)) for key in rpg_text.TEXT},
            "additionalProperties": False,
            "description": "battle log and overworld messages (28 columns); see tools/rpg_text.py for each default",
        },
    },
    "additionalProperties": False,
}
# Kit settings. Each defaults to the value the kit used before it became data.
TITLE_LINE = string("^[A-Z0-9 .-]{1,26}$")
KIT_SETTINGS = {
    "shmup": dict(hearts=number(1, 4)),
    "rungun": dict(hearts=number(1, 4), jump=number(40, 110), run_speed=number(1, 3), grenades=number(0, 9)),
    "topdown": dict(hearts=number(1, 4), walk_speed=number(1, 3)),
    "kart": {},
    "fighter": dict(jump=number(5, 10)),
    "platformer": dict(hearts=number(1, 4), jump=number(4, 9), run_speed=number(1, 3)),
    "rpg": {},
}
for _genre, _fields in KIT_SETTINGS.items():
    _props = SCENE["properties"]["scene"]["properties"][_genre]["properties"]
    _props["title_lines"] = array(TITLE_LINE, 1, 2)
    _props.update(_fields)

# What each genre kit leaves unread. A kit game (native.kit_for) validates
# against kit_schema(kit): SCENE without the KIT_UNUSED fields, so none is
# required and naming one is an error that says what to use instead.
# KIT_OPTIONAL fields are not required either. The kit shows them only in the
# cases KIT_SHOWN describes, and naming one in any other case is an error too.
# The generic scene runtime and Liberation keep SCENE and SCHEMA. Removing these
# fields from the showcase games leaves their ROMs byte-identical. "<genre>"
# names the kit.
#
# Still required, although kits draw neither the heroes nor the entities:
# animation (five kits time the clear screen with animation.win_ticks, and the
# p1/p2 atlases are compiled into every kit ROM), palettes (they colour those
# atlases) and scene.entities (scene.objective counts them and names them in
# require).
_KIT_UNUSED = {
    "movement": "use the kit's own settings under scene.<genre> (e.g. jump, run_speed)",
    "scene.hearts": "use scene.<genre>.hearts where the kit offers it",
    "scene.camera_lead": "the kit runs its own camera",
    "scene.camera": "the kit runs its own camera",
    "scene.rules": "the kit has its own damage and invulnerability rules",
    "art.objects": "the kit draws its own pickups and enemies from its art",
}
KIT_UNUSED = {kit: dict(_KIT_UNUSED) for kit in KIT_SETTINGS}
# Only the shmup, run-and-gun and RPG HUDs draw a stage counter.
for _kit in ("topdown", "kart", "fighter", "platformer"):
    KIT_UNUSED[_kit][f"scene.{_kit}.stage_label"] = "this kit's HUD shows no stage counter"
# Shmup also shows the shared backdrop, one panel per sections page, so it
# keeps sections. The other kits build their maps from scene.<genre>.
KIT_OPTIONAL = {
    kit: dict(district="shown only on a HUD without scene.hud_frame, or under a one-word "
                       "title without art.title_banner",
              **({} if kit == "shmup" else dict(
                  sections="the kit builds its levels from scene.<genre>; a HUD without "
                           "scene.hud_frame shows the first page name")))
    for kit in KIT_SETTINGS
}
# When a kit shows each KIT_OPTIONAL field. scene.hud_frame replaces the HUD
# line that names the district and the page. A title screen without a banner
# puts the district under a one-word title (tools/art.py overlay).
KIT_SHOWN = {
    "district": lambda g: (not g["scene"].get("hud_frame") or (
        "title_banner" not in g.get("art", {}) and not g.get("title", "").partition(" ")[2])),
    "sections": lambda g: not g["scene"].get("hud_frame"),
}


def kit_guidance(kit, path):
    """What to use instead of `path`, which the `kit` kit does not read."""
    settings = KIT_SETTINGS[kit]
    if path == "scene.hearts":
        return f"use scene.{kit}.hearts" if "hearts" in settings else "this kit has no lives setting"
    if path == "movement":
        knobs = [f"scene.{kit}.{k}" for k in ("jump", "run_speed", "walk_speed", "player_speed")
                 if k in SCENE["properties"]["scene"]["properties"][kit]["properties"]]
        return "use " + ", ".join(knobs) if knobs else "this kit has no movement settings"
    why = KIT_UNUSED[kit].get(path) or KIT_OPTIONAL[kit][path]
    return why.replace("<genre>", kit)


def kit_of(g):
    """The genre kit that builds this scene game, or None."""
    if not isinstance(g, dict) or not isinstance(g.get("scene"), dict):
        return None
    import native
    return native.kit_for(g)


def kit_unread(g):
    """Paths present in kit game `g` that its kit will not read: KIT_UNUSED
    fields, and KIT_OPTIONAL ones that KIT_SHOWN says this game never shows."""
    kit = kit_of(g)
    if not kit:
        return []
    paths = list(KIT_UNUSED[kit]) + [p for p in KIT_OPTIONAL[kit] if not KIT_SHOWN[p](g)]
    found = []
    for path in paths:
        node = g
        for key in path.split("."):
            node = node.get(key) if isinstance(node, dict) else None
        if node is not None:
            found.append(path)
    return found


def drop_kit_unread(g):
    """Remove kit_unread(g) from `g` in place and return the paths removed."""
    paths = kit_unread(g)
    for path in paths:
        *parents, leaf = path.split(".")
        node = g
        for key in parents:
            node = node[key]
        del node[leaf]
    return paths


_KIT_SCHEMAS = {}


def kit_schema(kit):
    """SCENE as the `kit` kit reads it. Built on first use, so later SCENE
    additions are included."""
    if kit not in _KIT_SCHEMAS:
        spec = copy.deepcopy(SCENE)
        for path in KIT_UNUSED[kit]:
            *parents, leaf = path.split(".")
            node = spec
            for key in parents:
                node = node["properties"][key]
            node["properties"][leaf] = {
                "not": {}, "description": f"ignored by the {kit} kit ({kit_guidance(kit, path)}); remove it"}
            if leaf in node["required"]:
                node["required"].remove(leaf)
        for path in KIT_OPTIONAL[kit]:
            *parents, leaf = path.split(".")
            node = spec
            for key in parents:
                node = node["properties"][key]
            node["required"].remove(leaf)
            node["properties"][leaf] = dict(
                node["properties"][leaf], description=f"optional for the {kit} kit: "
                f"{kit_guidance(kit, path)}; leave it out otherwise")
        # Another genre's settings and art belong to another kit.
        scene_props = spec["properties"]["scene"]["properties"]
        art_props = spec["properties"]["art"]["properties"]
        for other in KIT_SETTINGS:
            if other == kit:
                continue
            note = f"belongs to the {other} kit; this game uses the {kit} kit"
            if other in scene_props:
                scene_props[other] = {"not": {}, "description": note}
            for key in [k for k in art_props if k.startswith(other + "_")]:
                art_props[key] = {"not": {}, "description": note}
        _KIT_SCHEMAS[kit] = spec
    return _KIT_SCHEMAS[kit]


SCENE["properties"]["scene"]["properties"]["prompts"] = array(
    obj(after=array(ART, 0, scene.CAPACITY), text=string("^[A-Z][A-Z0-9 .-]{0,11}$")), 1, 16)
SCENE["properties"]["score"] = common["score"]
SCENE["properties"]["palettes"] = obj(p1=RAMP, p2=RAMP)
SCENE["properties"]["palettes"]["properties"]["enemy"] = RAMP
FIELDS = "x1 y1 x2 y2 camera rescued card clear ticks players paused audio grounded pose title hearts defeated section blocked room door_hold transition card_player bonus grade street_x1 street_x2 street_camera frame1 frame2 sprite_dma cheering".split()
FIELDS += "draw1 draw2 vehicle_x vehicle_y driver passenger speed16 reverse hull heat hot drift crossed boost".split()
FIELDS += "rescue_mask upper_hint horizon".split()
FIELDS += "boss boss_hp boss_x boss_tick boss_flash boss_hazard boss_target boss_hits boss_last boss_dma".split()
FIELDS += "score_cue score_step score_phase score_mask score_events sfx_pitch audio_faults".split()
FIELDS += "lights presses solved pad1 pad2 resets".split()
FIELDS += "hoist_phase hoist_y riders hoist_oam boardable".split()
FIELDS += "district_no loading completed album rescued_total".split()
FIELDS += "patrol_count patrol_a patrol_b state_a state_b hostile".split()
FIELDS += "patrol_c state_c patrol_x_a patrol_x_b patrol_x_c hostile_x hostile_y".split()
FIELDS += "patrol_d patrol_e state_d state_e patrol_x_d patrol_x_e".split()
FIELDS += "officer_hp orders bursts burst_live arc_phase arc_x arc_y thrown pickup ammo1 ammo2 heavy_fired".split()
FIELDS += "bike_phase bike_x bike_hp bike_warn bike_fired bike_shots bike_face bike_pose bike_dma bike_cache".split()
FIELDS += "gift spread1 spread2 spread_fired pellets".split()
FIELDS += "wall_x wall_hp wall_warn wall_fired wall_live wall_dma wall_ready wall_pose low1 low2".split()
FIELDS += "route_request route_choice practice difficulty encounter_kind truck_index post_age blast_count remaining1 remaining2 saved_clear ending_page".split()
FIELDS += "part_hp part_stun part_hits part_player part_bonus".split()
FIELDS += "attack_phase attack_clock attack_wind volley_x volley_next volley_count surge_ticks water_depth trooper_y trooper_hits arena_hits boss_height".split()
FIELDS += "front_no front_kind front_wave front_goal front_time front_lives front_hits front_kills front_carry front_target front_partner front_remaining front_done front_faults front_shots front_owner".split()
FIELDS += "tour_choice run_mode run_points arcade_best rush_best run_end score_saved".split()
FIELDS += "gallery_entry gallery_ready gallery_pose gallery_open garage_mask gallery_cards gallery_dma".split()
FIELDS += "hero1 hero2 crew_count".split()
BUTTONS = dict(
    zip(
        "b y select start up down left right a x l r".split(),
        [1 << n for n in range(15, 3, -1)],
    )
)
MAX_FRAMES = 43200
PAD = array(
    obj(frame=number(0, MAX_FRAMES - 1), buttons=array({"enum": list(BUTTONS)}, 0, 12)),
    0,
    1500,
)
SCENE_FIELDS = FIELDS[:66] + "events live taken last_actor last_player lost".split()
for slot in range(1, scene.CAPACITY + 1):
    SCENE_FIELDS.extend(f"entity{slot}_{key}" for key in ("x", "y", "phase"))
SCENE_WORLD_FIELDS = SCENE_FIELDS + ["level", "upgrades", "saved", "shots_fired"]
USER_FIELDS = ["ticks", "clear", "paused", "section"] + [f"reg{i}" for i in range(12)]
EXPECT = obj(**{field: number(0, 65535) for field in FIELDS + SCENE_WORLD_FIELDS + USER_FIELDS})
for player in (1, 2):
    EXPECT["properties"][f"obj_tile{player}"] = number(0, 511)
    EXPECT["properties"][f"obj_flip{player}"] = number(0, 1)
    EXPECT["properties"][f"obj_size{player}"] = {"enum": [8, 32]}
    EXPECT["properties"][f"obj_top{player}"] = number(0, 255)
    EXPECT["properties"][f"obj_y{player}"] = number(0, 255)
    EXPECT["properties"][f"obj_palette{player}"] = number(0, 7)
for suffix in ("a", "b", "c", "d", "e"):
    EXPECT["properties"]["patrol_flip_" + suffix] = number(0, 1)
    EXPECT["properties"]["patrol_tile_" + suffix] = number(0, 511)
    EXPECT["properties"]["patrol_y_" + suffix] = number(0, 255)
EXPECT["properties"]["bike_tile"] = number(0, 511)
EXPECT["properties"]["bike_y"] = number(0, 255)
EXPECT["properties"]["deck_y"] = number(0, 255)
EXPECT["properties"]["civilian_y"] = number(0, 255)
EXPECT["properties"]["civilian_tile"] = number(0, 511)
EXPECT["properties"]["hud_prompt"] = string("^[ -~]{0,12}$")
EXPECT["required"] = []
REPLAY = obj(
    frames=number(1, MAX_FRAMES),
    p1=PAD,
    p2=PAD,
    checks=array(obj(frame=number(0, MAX_FRAMES - 1), state=EXPECT), 0, 640),
)
# Fail the replay if any update reaches its frame wait later than this
# scanline (VBlank starts at 225 on NTSC).
REPLAY["properties"]["max_wait_scanline"] = number(1, 261)
# Rules that must hold on every update, not just at checked frames.
INVARIANT = obj(state=string("^[a-z][a-z0-9_]{0,47}$"))
INVARIANT["properties"].update({"min": number(-32768, 65535), "max": number(-32768, 65535),
                                "never_decreases": {"type": "boolean"},
                                "from": number(0, MAX_FRAMES - 1)})
REPLAY["properties"]["invariants"] = array(INVARIANT, 1, 32)
REPLAY["properties"]["pcm"] = array(
    obj(
        first=number(0, MAX_FRAMES - 1),
        last=number(0, MAX_FRAMES - 1),
        min_rms=number(0, 32768),
        max_rms=number(0, 32768),
    ),
    1,
    64,
)

REPLAY["properties"]["pcm"]["items"]["properties"]["tone"] = obj(
    midi=number(36, 88), min_rms=number(1, 32768)
)


class SchemaError(ValueError):
    def __init__(self, path, message, spec, field=None):
        super().__init__(f"{path}: {message}")
        rules = {k: v for k, v in spec.items() if k not in ("properties", "items", "oneOf")}
        if "oneOf" in spec:
            rules["types"] = [s["type"] for s in spec["oneOf"]]
        self.issue = dict(code="schema.invalid", path=path, rules=rules)
        if field is not None:
            allowed = [k for k, v in spec["properties"].items() if "not" not in v]
            code = ("schema.forbidden" if field in spec["properties"] and field not in allowed
                    else "schema.missing" if field in spec["properties"] else "schema.unknown")
            self.issue.update(field=field, fields=allowed, code=code)


_CHARSET = re.compile(r"^\^(?:\[([^\]]+)\])?\[([^\]]+)\]\{(\d+),(\d+)\}\$$")


def describe_pattern(pattern):
    """A text pattern in words, for the common one-line form, else None:
    ^[A-Z][A-Z0-9 .-]{0,10}$ -> '1 to 11 characters: A-Z first, then A-Z 0-9 space . -'."""
    m = _CHARSET.match(pattern)
    if not m:
        return None
    first, rest, lo, hi = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))

    def words(chars):
        out, i = [], 0
        while i < len(chars):
            if i + 2 < len(chars) and chars[i + 1] == "-":
                out.append(chars[i:i + 3])
                i += 3
            else:
                out.append({" ": "space"}.get(chars[i], chars[i]))
                i += 1
        return " ".join(out)

    lo, hi = (lo + 1, hi + 1) if first else (lo, hi)
    size = f"at most {hi} characters" if lo <= 1 else f"{lo} to {hi} characters"
    if first:
        return f"{size}: {words(first)} first, then {words(rest)}"
    return f"{size} of {words(rest)}"


def validate_all(value, spec, path="$"):
    """Every schema error in `value`, in document order, instead of the first."""
    if isinstance(value, dict) and "oneOf" not in spec and "enum" not in spec and spec.get("type") == "object":
        found = []
        props = spec["properties"]
        for k in value:
            if "not" in props.get(k, {}):
                found.append(SchemaError(f"{path}.{k}", props[k]["description"], spec, k))
        for k in spec["required"]:
            if k not in value:
                found.append(SchemaError(path, f"missing {k}", spec, k))
        for k, v in value.items():
            if k not in props:
                found.append(SchemaError(path, f"unknown field {k}", spec, k))
            elif "not" not in props[k]:
                found += validate_all(v, props[k], path + "." + k)
        return found
    if isinstance(value, list) and spec.get("type") == "array" and "oneOf" not in spec:
        found = []
        if not spec["minItems"] <= len(value) <= spec["maxItems"]:
            found.append(SchemaError(path, f"expected {spec['minItems']} to {spec['maxItems']} items", spec))
        for i, item in enumerate(value):
            found += validate_all(item, spec["items"], f"{path}[{i}]")
        return found
    try:
        validate(value, spec, path)
    except SchemaError as error:
        return [error]
    return []


def validate_report(value, spec):
    """validate(), but the error names every problem: the first in full, then
    the others (issue["others"] lists their issues)."""
    found = validate_all(value, spec)
    if not found:
        validate(value, spec)  # a union validate_all does not descend
        return
    first = found[0]
    if len(found) > 1:
        first.args = (f"{first.args[0]} (and {len(found) - 1} more: "
                      + "; ".join(str(e) for e in found[1:6]) + ("; ..." if len(found) > 6 else "") + ")",)
        first.issue["others"] = [e.issue for e in found[1:]]
    raise first


def validate(value, spec, path="$"):
    def require(ok, message, field=None):
        if not ok:
            raise SchemaError(path, message, spec, field)

    if "oneOf" in spec:
        # The scene unions use distinct JSON types. Keep the exact nested error.
        kind = {dict: "object", list: "array", str: "string", int: "integer"}.get(type(value))
        choices = {s["type"]: s for s in spec["oneOf"]}
        require(kind in choices, "expected " + " or ".join(choices))
        validate(value, choices[kind], path)
    elif "const" in spec:
        require(type(value) is int and value == spec["const"], "expected format 1")
    elif "enum" in spec:
        require(
            any(type(v) is type(value) and v == value for v in spec["enum"]),
            f"choose from {spec['enum']}",
        )
    elif spec["type"] == "object":
        require(type(value) is dict, "expected object")
        for k in value:
            if "not" in spec["properties"].get(k, {}):
                raise SchemaError(f"{path}.{k}", spec["properties"][k]["description"], spec, k)
        for k in spec["required"]:
            require(k in value, f"missing {k}", k)
        for k, v in value.items():
            require(k in spec["properties"], f"unknown field {k}", k)
            validate(v, spec["properties"][k], path + "." + k)
    elif spec["type"] == "boolean":
        require(type(value) is bool, "expected boolean")
    elif spec["type"] == "integer":
        require(
            type(value) is int and spec["minimum"] <= value <= spec["maximum"],
            f"expected integer in [{spec['minimum']}, {spec['maximum']}]",
        )
    elif spec["type"] == "array":
        require(
            type(value) is list and spec["minItems"] <= len(value) <= spec["maxItems"],
            f"expected {spec['minItems']} to {spec['maxItems']} items",
        )
        for i, item in enumerate(value):
            validate(item, spec["items"], f"{path}[{i}]")
    else:
        words = describe_pattern(spec["pattern"])
        got = f" (got {len(value)}: {value!r})" if isinstance(value, str) else ""
        require(
            type(value) is str and re.fullmatch(spec["pattern"], value),
            f"expected {words}{got}" if words else f"expected {spec['pattern']}{got}",
        )


def pages(g):
    if "sections" in g:
        return g["sections"]["pages"]
    if kit_of(g):
        # Genre kits build their own stages. The shared backdrop pipeline
        # still lays out one empty page per screen.
        return [dict(name="", shift=0, platforms=[], scenery=[], exit="open")] * (
            (g["distance"] + 255) // 256)
    if "awning" not in g:
        raise ValueError("$.sections: provide sections or a legacy awning")
    return [
        dict(name="", shift=0, platforms=[g["awning"]], scenery=[], exit="open")
    ] * ((g["distance"] + 255) // 256)


def rescue_heights(g):
    """A raised objective must have room for both feet on its own page."""
    heights = [191] * len(g["rescue"])
    for i, x in enumerate(g.get("sections", {}).get("upper_rescues", [])):
        path = f"$.sections.upper_rescues[{i}]"
        if x not in g["rescue"] or heights[g["rescue"].index(x)] != 191:
            raise ValueError(f"{path}: expected a distinct rescue position")
        local = x % 256
        for left, right, y in pages(g)[x // 256]["platforms"]:
            if left + 12 <= local <= right - 12:
                heights[g["rescue"].index(x)] = y
                break
        else:
            raise ValueError(
                f"{path}: keep the civilian at least 12px inside a platform"
            )
    return heights


def check_score(score):
    for name in CUES:
        cue = score[name]
        path = "$.score." + name
        for j, index in enumerate(cue["order"]):
            if index >= len(cue["bars"]):
                raise ValueError(f"{path}.order[{j}]: missing bar {index}")
        for i, bar in enumerate(cue["bars"]):
            for voice, notes in bar.items():
                where = f"{path}.bars[{i}].{voice}"
                if len(notes) != 2 * cue["beats"]:
                    raise ValueError(f"{where}: expected {2 * cue['beats']} eighths")
                if voice != "brush":
                    for n, pitch in enumerate(notes):
                        if 0 < pitch < 36:
                            raise ValueError(f"{where}[{n}]: use -1, 0 or MIDI 36..88")
        # A tie must have an onset in the actual play order. Check
        # across bar boundaries, including duplicated and skipped bars.
        for voice in ("reed", "bass"):
            previous = 0
            for j, index in enumerate(cue["order"]):
                for n, pitch in enumerate(cue["bars"][index][voice]):
                    if pitch == -1:
                        if not previous:
                            raise ValueError(
                                f"{path}.bars[{index}].{voice}[{n}]: tie after silence at order[{j}]"
                            )
                    else:
                        previous = pitch
        if not any(
            v > 0
            for index in cue["order"]
            for row in cue["bars"][index].values()
            for v in row
        ):
            raise ValueError(f"{path}.order: no sounding events")


def check_room_links(scene_spec, kit):
    """Room numbers that point at rooms: the start room, exits and RPG
    encounters. The schema only bounds them by the largest possible game."""
    spec = scene_spec.get(kit, {})
    if kit not in ("topdown", "rpg"):
        return
    rooms = spec.get("rooms", [])
    path = f"$.scene.{kit}"
    if spec.get("start_room", 0) >= len(rooms):
        raise ValueError(f"{path}.start_room: room {spec['start_room']} does not exist "
                         f"(there are {len(rooms)} rooms, numbered from 0)")
    for i, room in enumerate(rooms):
        for side, target in room.get("exits", {}).items():
            if target >= len(rooms) and not (kit == "topdown" and target == -1):
                raise ValueError(f"{path}.rooms[{i}].exits.{side}: room {target} does not exist "
                                 f"(there are {len(rooms)} rooms, numbered from 0"
                                 + ("; -1 means no exit)" if kit == "topdown" else ")"))
        for j, enc in enumerate(room.get("encounters", [])):
            if enc["enemy"] >= len(spec.get("enemies", [])):
                raise ValueError(f"{path}.rooms[{i}].encounters[{j}].enemy: enemy {enc['enemy']} "
                                 f"does not exist (there are {len(spec['enemies'])}, numbered from 0)")
    if kit == "rpg":
        rpg_text.check(spec, path)


def check_game(g):
    if isinstance(g, dict) and "native" in g:
        validate(g, NATIVE)
        if g["title"].strip() != g["title"]:
            raise ValueError("$.title: remove trailing spaces")
        return
    custom = isinstance(g, dict) and "scene" in g
    puzzle = custom or (isinstance(g, dict) and "circuit" in g)
    if custom and isinstance(g["scene"], dict):
        blocks = [k for k in KIT_SETTINGS if k in g["scene"]]
        if len(blocks) > 1:
            raise ValueError(f"$.scene: has settings for the {' and '.join(blocks)} kits; "
                             "a game uses one kit, so keep one of these blocks")
    kit = kit_of(g) if custom else None
    validate_report(g, kit_schema(kit) if kit else SCENE if custom else CIRCUIT if puzzle else SCHEMA)
    if kit:
        check_room_links(g["scene"], kit)
        if kit == "rpg":
            rpg_text.backdrops(g)
    unread = kit_unread(g) if kit else []
    if unread:
        raise ValueError(f"$.{unread[0]}: unread by the {kit} kit in this game "
                         f"({kit_guidance(kit, unread[0])}); remove it")
    if puzzle:
        if g["animation"].get("height") != 40 or "cast" in g["animation"]:
            raise ValueError("$.animation: scenes and circuits require 40px cells without cast")
        (scene if custom else circuit).describe(g)
    if custom and g["scene"].get("platformer"):
        import scene_platformer
        scene_platformer.check(g["scene"]["platformer"])
    if custom and g["scene"].get("rungun"):
        import scene_rungun
        scene_rungun.check(g["scene"]["rungun"])
    if custom and g["scene"].get("topdown"):
        import scene_topdown
        scene_topdown.check(g["scene"]["topdown"])
    if custom and g["scene"].get("shmup"):
        import scene_shmup
        scene_shmup.check(g["scene"]["shmup"])
    if custom and g["scene"].get("platformer") and "graphics" in g["scene"]:
        raise ValueError("$.scene.graphics: the platformer kit does not support fade, particles "
                         "or water yet; remove scene.graphics")
    if "score" in g:
        check_score(g["score"])
    if "passing_rise" in g["art"] and "passing_frame" not in g["art"]:
        raise ValueError("$.art.passing_rise: select a passing_frame")
    if "vehicle" in g:
        if "passing_frame" in g["art"]:
            raise ValueError("$.art.passing_frame: remove vehicle for passing scenery")
        v = g["vehicle"]
        if "cast" not in g.get("animation", {}) or g["animation"].get("height") not in (40, 48):
            raise ValueError("$.vehicle: requires animation.cast and 40- or 48-pixel heroes")
        if v["start"] > g["distance"] - 32:
            raise ValueError("$.vehicle.start: car extends beyond street")
        if v["boost16"] <= v["speed16"]:
            raise ValueError("$.vehicle.boost16: expected more than speed16")
    if "animation" in g and "palettes" not in g:
        raise ValueError("$.palettes: animation requires locked player palettes")
    if "animation" in g:
        if g["animation"].get("height") == 48 and "cast" not in g["animation"]:
            raise ValueError("$.animation.height: 48-pixel heroes require animation.cast")
        if "actions" in g["animation"] and "patrol" not in g:
            raise ValueError("$.animation.actions: requires a patrol street")
        if "heavy" in g["animation"].get("actions", {}) and "specials" not in g["patrol"]:
            raise ValueError("$.animation.actions.heavy: requires a patrol reward")
        for p in ("p1", "p2"):
            if (
                g["animation"][p].get("expression_ticks", 1)
                > g["animation"]["idle_ticks"]
            ):
                raise ValueError(
                    f"$.animation.{p}.expression_ticks: exceeds idle_ticks"
                )
    if g["title"].strip() != g["title"]:
        raise ValueError("$.title: remove trailing spaces")
    if not puzzle and (
        g["rescue"] != sorted(set(g["rescue"])) or g["rescue"][-1] > g["distance"] - 12
    ):
        raise ValueError("$.rescue: sort distinct positions within the route")
    if "patrol" in g:
        if g["guards"] or "vehicle" not in g or "hoist" in g.get("sections", {}):
            raise ValueError("$.patrol: use empty guards, open cab and no lift")
        posts = g["patrol"]["posts"]
        convoy = g["patrol"].get("convoy")
        specials = g["patrol"].get("specials")
        if specials and ("animation" not in g["patrol"] or specials["heavy_at"] not in g["rescue"]):
            raise ValueError("$.patrol.specials: select an existing rescue and animation atlases")
        bike = g["patrol"].get("sidecar")
        gift = g["patrol"].get("spread")
        actions = g["animation"].get("actions", {})
        if bike:
            if not specials or bike["camera"] + 326 >= g["distance"] - 256:
                raise ValueError("$.patrol.sidecar: requires specials and space before the finale")
            previous = bike
            for item in bike.get("followups", []):
                if (item["at"] <= previous["at"] or item["camera"] < previous["camera"] + 512
                        or item["camera"] + 326 >= g["distance"] - 256):
                    raise ValueError("$.patrol.sidecar.followups: leave two screens between ordered arrivals before finale")
                previous = item
            if any(p["idle"] == "smoke" and p["x"] > bike["camera"] - 144 for p in posts):
                raise ValueError("$.patrol.sidecar: smoke poses share the sidecar cache")
        if gift and (not specials or gift["x"] not in g["rescue"] or gift["x"] == specials["heavy_at"]):
            raise ValueError("$.patrol.spread: select a separate rescue after enabling specials")
        if convoy:
            from convoy import traffic
            if not specials or "low" not in actions or "spread" not in actions:
                raise ValueError("$.patrol.convoy: requires specials and full actions")
            rides = convoy["rides"]
            if (rides[0]["x"] != g["vehicle"]["start"] or rides[-1]["x"] > g["distance"] - 332
                    or any(a["x"] + 320 > b["x"] for a, b in zip(rides, rides[1:]))):
                raise ValueError("$.patrol.convoy.rides: check first position, separation and parking")
            if len(convoy["rewards"]) != len(g["rescue"]) or convoy["outpost"]["x"] >= g["distance"] - 288:
                raise ValueError("$.patrol.convoy: expected one reward per rescue and an outpost before the finale")
            cues = [v["camera"] for v in traffic(g["patrol"])]
            if len(cues) > 4 or any(b - a < 256 for a, b in zip(cues, cues[1:])):
                raise ValueError("$.patrol.convoy: allow a screen between up to four vehicles")
            if any(v["at"] + 580 >= g["distance"] - 256 for v in convoy["trucks"]):
                raise ValueError("$.patrol.convoy: leave space for truck entrance")
        if "spread" in actions and ((not gift and not convoy) or "heavy" not in actions):
            raise ValueError("$.animation.actions.spread: requires heavy poses and a spread rescue")
        if "low" in actions:
            expected = {"low"} | {"low_" + k for k in ("heavy", "spread") if k in actions}
            if any(set(actions["low"][p]) != expected for p in ("p1", "p2")):
                raise ValueError("$.animation.actions.low: match the equipped action sets")
        walls = g["patrol"].get("barriers", {}).get("posts", [])
        focus = g["patrol"].get("lookahead")
        if focus:
            ramp = (g["patrol"].get("lead_x", 72) - focus["lead_x"]) * 4
            if ramp <= 0 or not ramp <= focus["start"] < focus["end"] <= g["distance"] - ramp:
                raise ValueError("$.patrol.lookahead: reduce lead_x and leave room for both ramps")
        ride = g["patrol"].get("ride")
        if ride and ride["at"] > g["vehicle"]["start"] - 288:
            raise ValueError("$.patrol.ride.at: spawn the car beyond the right edge")
        if walls:
            if not specials or "low" not in actions:
                raise ValueError("$.patrol.barriers: requires specials and low poses")
            coords = [w["x"] for w in walls]
            if coords[-1] > g["distance"] - 288 or any(b - a < 320 for a, b in zip(coords, coords[1:])):
                raise ValueError("$.patrol.barriers: separate positions by 320 pixels before finale")
            # A barrier borrows the meal, officer and thrower slots. The
            # argument briefly borrows the first two after the first clear.
            partners = [p["x"] for p in posts if p["idle"] == "argue"]
            end = max(partners) + 96 if partners else coords[0]
            if not convoy and partners and len(coords) > 1 and end >= coords[1] - 416:
                raise ValueError("$.patrol.barriers: leave room to restore shared argument art")
            for p in posts:
                if convoy or p["idle"] == "argue" or (p["idle"] != "eat" and
                        p.get("role") not in ("officer", "thrower")):
                    continue
                x = p["x"]
                if any(w - (464 if not i else 392) < x < w + 320
                       for i, w in enumerate(coords)) or (partners and coords[0] < x < end + 352):
                    raise ValueError("$.patrol.barriers: shared meal, officer or thrower art too close")
        capacity = 5 if specials else 3
        ids = [p["source"] for p in posts if p["source"]]
        ids.extend(item["source"] for item in (bike, gift, ride) if item)
        if bike:
            ids.extend(item["source"] for item in bike.get("followups", []))
        ids.extend(item["source"] for item in walls)
        if convoy:
            ids.extend(item["source"] for item in convoy["trucks"])
        if len(ids) != len(set(ids)):
            raise ValueError("$.patrol: repeated source event")
        xs = [p["x"] for p in posts]
        if xs != sorted(set(xs)) or xs[-1] > g["distance"] - (288 if "finale" in g else 12):
            raise ValueError("$.patrol: sort distinct positions within the street")
        # Sweep the complete travel envelopes, including 16 px of each edge.
        # The maximum overlap occurs where an interval starts.
        ends = [p.get("entry", {}).get("start", p["x"]) for p in posts]
        for i, post in enumerate(posts):
            path = f"$.patrol.posts[{i}]"
            x = post["x"]
            if post["idle"] == "argue":
                # The two facing actors use opposite halves of a four-frame loop.
                direction = post.get("partner", 0)
                j = i + direction
                if (not direction or not 0 <= j < len(posts) or posts[j]["idle"] != "argue" or
                        posts[j].get("partner") != -direction or abs(xs[j] - x) >= 120):
                    raise ValueError(f"{path}.partner: need two nearby actors facing each other")
                if "perch" in post or post.get("role") == "officer":
                    raise ValueError(f"{path}.role: argument needs a ground soldier or thrower")
                if not convoy and (not walls or x < walls[0]["x"] + 320):
                    raise ValueError(f"{path}: argument poses reuse the first barrier after it clears")
            elif "partner" in post:
                raise ValueError(f"{path}.partner: only for an argument")
            elif post.get("role", "soldier") != "soldier":
                if not specials or post["idle"] != "watch" or ("perch" in post and post["role"] != "thrower"):
                    raise ValueError(f"{path}.role: requires patrol specials and a watch, officers on ground")
            if "entry" in post or post["idle"] == "smoke":
                if "animation" not in g["patrol"]:
                    raise ValueError(f"{path}: requires patrol animation atlases")
            if "descent" in post and (not convoy or any(k in post for k in ("entry", "perch", "partner"))):
                raise ValueError(f"{path}.descent: requires a free landing in a convoy district")
            if "entry" in post:
                cue = post["entry"]["camera"]
                if post["idle"] != "watch" or "perch" in post:
                    raise ValueError(f"{path}: entrances require a ground watch")
                if post["entry"].get("direction") == "right":
                    if not x - 255 <= ends[i] < x or not ends[i] - 384 <= cue <= ends[i]:
                        raise ValueError(f"{path}.entry: invalid approach from the left")
                elif not x < ends[i] <= min(x + 255, g["distance"] - 12) or not x - 271 <= cue <= x:
                    raise ValueError(f"{path}.entry: approach from the right when the target is in view")
            if "perch" in post:
                ledges = pages(g)[x // 256]["platforms"] if x // 256 < len(pages(g)) else []
                if not any(a <= x % 256 <= b and top == post["perch"] for a, b, top in ledges):
                    raise ValueError(f"{path}.perch: expected an authored platform under the actor")
        spans = [(min(x, end), max(x, end)) for x, end in zip(xs, ends)]
        for i, (start, _) in enumerate(spans):
            if sum(a <= start <= b + 286 for a, b in spans) > capacity:
                path = f"$.patrol.posts[{i}]"
                raise ValueError(f"{path}: travel overlaps a full {capacity}-slot viewport")
    for name, spacing in [("guards", 288), ("rescue", 144)]:
        points = g.get(name, [])
        if any(b - a < spacing for a, b in zip(points, points[1:])) or any(
            x > g["distance"] - 12 for x in points
        ):
            raise ValueError(
                f"$.{name}: positions must be on the route, sorted and at least {spacing}px apart for the sprite budget"
            )
    if not puzzle and not 12 <= g["postcard"] <= g["distance"] - 12:
        raise ValueError("$.postcard: outside route")
    route = pages(g)
    if "sections" in g:
        if "awning" in g:
            raise ValueError(
                "$.awning: use section platforms or the legacy awning, never both"
            )
        if len(route) * 256 != g["distance"]:
            raise ValueError("$.sections.pages: provide one page per 256 pixels")
        if not puzzle and route[-1]["exit"] != "rescue":
            raise ValueError(
                f"$.sections.pages[{len(route) - 1}].exit: final exit requires rescue"
            )
    m = g.get("movement")  # kit games have none, and no ledges to reach
    apex = sum(range(m["jump"] - m["gravity"], 0, -m["gravity"])) if m else 0
    found = False
    elevated = []
    reachable = []
    for i, page in enumerate(route):
        prefix = f"$.sections.pages[{i}]"
        if g["art"].get("street_repeat") == "mirror" and page["shift"]:
            raise ValueError(f"{prefix}.shift: mirrored pages require zero shift at every seam")
        if puzzle and page["exit"] != "open":
            raise ValueError(f"{prefix}.exit: non-street pages require open")
        previous = -1
        for j, (left, right, y) in enumerate(page["platforms"]):
            path = f"{prefix}.platforms[{j}]" if "sections" in g else "$.awning"
            if not previous < left <= right or not 128 <= y <= 182:
                raise ValueError(
                    f"{path}: expected sorted non-overlapping [left,right,top], top 128..182"
                )
            target = (i * 256 + left, i * 256 + right, y, path)
            if apex < (191 - y) * 20:
                if puzzle:
                    raise ValueError(f"{path}[2]: ledge must be reachable from floor")
                elevated.append(target)
            else:
                reachable.append(target)
            previous = right
            if not puzzle and left <= g["postcard"] - 256 * i <= right:
                found = True
        for j, prop in enumerate(page["scenery"]):
            if prop["left"] + prop["width"] > 256:
                raise ValueError(f"{prefix}.scenery[{j}].width: prop crosses page edge")

    room = g.get("sections", {}).get("room")
    if room:
        left, right, top = room["ledge"]
        if not (52 <= left <= right - 24 and right <= 208 and 128 <= top <= 175):
            raise ValueError(
                "$.sections.room.ledge: keep the ledge between the exits, at least 24px wide, top 128..175"
            )
        if apex < (191 - top) * 20:
            raise ValueError("$.sections.room.ledge[2]: jump cannot reach the postcard")

    # Landing is only possible on the descending half of a jump.
    def jump_link(a, b):
        gap = max(0, b[0] - a[1], a[0] - b[1])
        y = a[2] * 20
        v = -m["jump"]
        steps = 0
        while y <= 191 * 20:
            v += m["gravity"]
            steps += 1
            if v >= 0 and y <= b[2] * 20 <= y + v:
                return gap <= steps * m["speed"]
            y += v
        return False

    hoist = g.get("sections", {}).get("hoist")
    if hoist:
        path = "$.sections.hoist"
        x, goal = hoist["center"], hoist["rescue"]
        high, low = hoist["high"], hoist["low"]
        if "cast" not in g.get("animation", {}) or g["animation"].get("height") not in (40, 48):
            raise ValueError(f"{path}: requires animation.cast and 40px or 48px cells")
        if not 24 <= x % 256 <= 219 or x + 24 > g["distance"]:
            raise ValueError(f"{path}.center: keep the deck within one page before the gate")
        if low - high < 8 or apex < (191 - low) * 20:
            raise ValueError(f"{path}.low: need 8px of travel and a jump from the street")
        if any(a <= x + 23 and b >= x - 24 for a, b, _, _ in reachable + elevated):
            raise ValueError(f"{path}.center: deck overlaps a fixed platform")
        if goal not in g["sections"].get("upper_rescues", []) or goal // 256 != x // 256:
            raise ValueError(f"{path}.rescue: select an upper rescue on the same page")
        if route[x // 256]["exit"] != "rescue":
            raise ValueError(f"{path}.rescue: add a rescue exit on the lift page")
        landing = next((b for b in elevated if b[0] <= goal <= b[1]), None)
        deck = (x - 24, x + 23, high, path)
        if not landing or not jump_link(deck, landing):
            raise ValueError(f"{path}.rescue: require a high ledge reachable from the lift")
        reachable.append(deck)
    while elevated:
        next_step = next(
            (b for b in elevated if any(jump_link(a, b) for a in reachable)), None
        )
        if not next_step:
            raise ValueError(f"{elevated[0][3]}[2]: jump cannot reach this platform")
        elevated.remove(next_step)
        reachable.append(next_step)
    if not puzzle:
        if not found:
            raise ValueError("$.postcard: place over a platform")
        rescue_heights(g)
    if "finale" in g:
        if "component" in g["finale"] and "convoy" not in g.get("patrol", {}):
            raise ValueError("$.finale.component: requires the convoy profile")
        attack = g["finale"].get("attack")
        if attack and ("component" not in g["finale"] or "low" not in g.get("animation", {}).get("actions", {})):
            raise ValueError("$.finale.attack: equip a component and a low pose")
        if (attack == "charge") != ("pattern" in g["finale"]):
            raise ValueError("$.finale.pattern: supply three phases only for a charge attack")
        if (attack == "sequence") != ("cycles" in g["finale"]):
            raise ValueError("$.finale.cycles: supply cycles only for a sequence attack")
        if attack == "sequence":
            previous = 101
            for i, phase in enumerate(g["finale"]["cycles"]):
                prefix = f"$.finale.cycles[{i}]"
                if phase["percent"] >= previous or (not i and phase["percent"] != 100):
                    raise ValueError(f"{prefix}.percent: start at 100 and decrease at each phase")
                previous = phase["percent"]
                for j, move in enumerate(phase["moves"]):
                    minimum = ARENA_PERIOD[move["action"]]
                    if move["period"] < minimum:
                        raise ValueError(f"{prefix}.moves[{j}].period: allow at least {minimum} updates")
        elif attack == "charge":
            if g["patrol"]["convoy"]["finale"] not in ("mill", "engine"):
                raise ValueError("$.finale.attack: charge requires mill or engine")
            for i, row in enumerate(g["finale"]["pattern"]):
                if row["counter"] == "high" and row["reverse"] < 104:
                    raise ValueError(f"$.finale.pattern[{i}].reverse: allow 104 ticks for both high shots")
                if row["counter"] == "low" and row["reverse"] < 80:
                    raise ValueError(f"$.finale.pattern[{i}].reverse: allow 80 ticks for a low shot")
        elif attack and g["patrol"]["convoy"]["finale"] != {"dive": "dirigible", "surge": "pump"}[attack]:
            raise ValueError("$.finale.attack: dive requires dirigible and surge requires pump")
        if "cast" not in g.get("animation", {}) or g["animation"].get("height") not in (40, 48):
            raise ValueError("$.finale: requires animation.cast and 40- or 48-pixel heroes")
        if "vehicle" in g and g["vehicle"]["start"] > g["distance"] - 332:
            raise ValueError("$.vehicle.start: parked beyond the pre-finale stop")
        if len(route) < 2 or route[-1]["platforms"]:
            raise ValueError("$.finale: reserve a flat final page after the approach")
        if max(g["rescue"] + g["guards"] + [g["postcard"]]) >= g["distance"] - 288:
            raise ValueError(
                "$.finale: keep objectives and posts at least 32px before the arena"
            )
        if not any(
            page["exit"] == "rescue" and g["rescue"][-1] < (i + 1) * 256
            for i, page in enumerate(route[:-1])
        ):
            raise ValueError(
                "$.finale: require a rescue exit after the last civilian before locking the arena"
            )
        if len(set(g["finale"]["poses"])) < (3 if "convoy" in g.get("patrol", {}) else 4):
            raise ValueError("$.finale.poses: supply distinct animation frames")
        if apex < 20 * 20:
            raise ValueError("$.finale: jump must clear the brush")
    count = len(g["melody"])
    if count & (count - 1) or any(n and n < 36 for n in g["melody"]):
        raise ValueError(
            "$.melody: use a power of two notes, MIDI 36..96 or 0 for rest"
        )


def merge(base, patch):
    if not isinstance(patch, dict):
        return patch
    out = dict(base) if isinstance(base, dict) else {}
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = merge(out.get(k), v)
    return out


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
