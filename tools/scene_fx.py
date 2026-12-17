"""Compile shared graphics effects (parallax, water HDMA, lighting, particles, fade, attachments)."""

PARTICLE_KINDS = ("bubbles", "rain", "sparks", "snow")
LIGHT_MODES = ("normal", "add", "sub")


def describe(game):
    gfx = game["scene"].get("graphics")
    if not gfx:
        return None
    report = dict(version=1)
    if "parallax" in gfx:
        report["parallax"] = dict(sky_shift=gfx["parallax"]["sky_shift"])
    if "water" in gfx:
        w = gfx["water"]
        report["water"] = dict(
            line=w["line"],
            cyan=w.get("cyan", 10),
            mode=w.get("mode", "add"),
            shimmer=bool(w.get("shimmer", True)),
            hdma=dict(channel=5, mode=1, registers=["CGADSUB", "COLDATA"], table_bytes=16),
        )
    if "lighting" in gfx:
        lt = gfx["lighting"]
        report["lighting"] = dict(
            mode=lt["mode"],
            r=lt.get("r", 0),
            g=lt.get("g", 0),
            b=lt.get("b", 0),
        )
    if "particles" in gfx:
        p = gfx["particles"]
        report["particles"] = dict(
            kind=p["kind"],
            count=p["count"],
            speed_x=p.get("speed_x", 0),
            speed_y=p.get("speed_y", -1 if p["kind"] == "bubbles" else 2),
            palette=p.get("palette", 4),
            oam_slots=list(range(33, 33 + p["count"])),
        )
    if "transition" in gfx:
        report["transition"] = dict(fade_ticks=gfx["transition"]["fade_ticks"])
    if "attachments" in gfx:
        seen = set()
        rows = []
        for i, att in enumerate(gfx["attachments"]):
            if att["id"] in seen:
                raise ValueError(f"$.scene.graphics.attachments[{i}].id: duplicate {att['id']}")
            seen.add(att["id"])
            rows.append(dict(att, oam_slot=39 + i))
        report["attachments"] = rows
    if "clips" in gfx:
        seen = set()
        clips = []
        for i, clip in enumerate(gfx["clips"]):
            if clip["id"] in seen:
                raise ValueError(f"$.scene.graphics.clips[{i}].id: duplicate clip {clip['id']}")
            seen.add(clip["id"])
            clips.append(dict(id=clip["id"], frames=list(clip["frames"]), ticks=clip["ticks"],
                              duration=clip["ticks"] * len(clip["frames"])))
        report["clips"] = clips
    return report


def declarations(game):
    info = describe(game)
    if not info:
        return
    yield "#define HAS_SCENE_FX 1"
    if "parallax" in info:
        yield f"#define SCENE_SKY_SHIFT {info['parallax']['sky_shift']}"
    if "water" in info:
        w = info["water"]
        # CGADSUB bit 7 = subtract (0x80), bit 6 = half (0x40), bits 0..1 = BG1+BG2 (0x03)
        cgadsub = (0x83 if w["mode"] == "sub" else 0x03)
        yield "#define SCENE_FX_WATER 1"
        yield f"#define SCENE_WATER_LINE {w['line']}"
        yield f"#define SCENE_WATER_CGADSUB {cgadsub}"
        yield f"#define SCENE_WATER_CYAN {0xc0 | (w['cyan'] & 31)}"
        yield f"#define SCENE_WATER_SHIMMER {int(w['shimmer'])}"
    if "lighting" in info:
        lt = info["lighting"]
        if lt["mode"] != "normal":
            cgadsub = 0x83 if lt["mode"] == "sub" else 0x03
            yield "#define SCENE_FX_LIGHTING 1"
            yield f"#define SCENE_LIGHT_CGADSUB {cgadsub}"
            yield f"#define SCENE_LIGHT_R {0x20 | (lt['r'] & 31)}"
            yield f"#define SCENE_LIGHT_G {0x40 | (lt['g'] & 31)}"
            yield f"#define SCENE_LIGHT_B {0x80 | (lt['b'] & 31)}"
    if "particles" in info:
        p = info["particles"]
        yield "#define SCENE_FX_PARTICLES 1"
        yield f"#define SCENE_PARTICLE_COUNT {p['count']}"
        yield f"#define SCENE_PARTICLE_KIND {PARTICLE_KINDS.index(p['kind'])}"
        yield f"#define SCENE_PARTICLE_VX {p['speed_x']}"
        yield f"#define SCENE_PARTICLE_VY {p['speed_y']}"
        yield f"#define SCENE_PARTICLE_PAL {p['palette']}"
    if "transition" in info:
        yield "#define SCENE_FX_FADE 1"
        yield f"#define SCENE_FADE_TICKS {info['transition']['fade_ticks']}"
    if "attachments" in info and info["attachments"]:
        atts = info["attachments"]
        yield "#define SCENE_FX_ATTACHMENTS 1"
        yield f"#define SCENE_ATT_COUNT {len(atts)}"
        yield "const s16 sc_att_owner[]={" + ",".join("0" if a["owner"] == "p1" else "1" for a in atts) + "};"
        yield "const s16 sc_att_dx[]={" + ",".join(str(a["dx"]) for a in atts) + "};"
        yield "const s16 sc_att_dy[]={" + ",".join(str(a["dy"]) for a in atts) + "};"
        yield "const s16 sc_att_tile[]={" + ",".join(str(a.get("tile_offset", 1)) for a in atts) + "};"
        yield "const s16 sc_att_pal[]={" + ",".join(str(a.get("palette", 4)) for a in atts) + "};"
