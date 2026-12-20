"""Per-game bespoke SNES BG3 HUD themes (distinct palettes, 2bpp bezel geometry, and gauge pips)."""


def _bgr555(r, g, b):
    return (int(r) >> 3) | ((int(g) >> 3) << 5) | ((int(b) >> 3) << 10)


HUD_STYLES = (
    "classic",
    "clockwork_duel",
    "crystal_cavern",
    "diesel_cockpit",
    "desert_tablet",
    "steel_tactical",
    "brass_sonar",
    "celestial_grimoire",
)


def hud_palette16(style):
    """Return 16 BGR555 words for BG3 palettes 0..3 (4x 4-color 2bpp ramps)."""
    if style == "clockwork_duel":
        # Rich deep burgundy-lacquer backing + warm ivory text + burnished bronze/gold + electric cyan parry/super!
        bg = _bgr555(36, 10, 14)
        return [
            bg, bg, _bgr555(212, 168, 136), _bgr555(255, 246, 224),   # Pal 0: Ivory parchment & warm rose-bronze
            0,  bg, _bgr555(204, 112, 28),  _bgr555(255, 224, 80),    # Pal 1: Burnished clockwork gold & amber
            0,  bg, _bgr555(28, 168, 196),  _bgr555(168, 252, 255),   # Pal 2: Electric cyan steam/overclock
            0,  bg, _bgr555(88, 26, 32),    _bgr555(228, 56, 64),     # Pal 3: Deep lacquer recess & crimson life
        ]
    if style == "crystal_cavern":
        # Deep amethyst-obsidian backing + moon-lavender text + glowing turquoise crystal bezel + amber relic!
        bg = _bgr555(20, 10, 34)
        return [
            bg, bg, _bgr555(164, 132, 220), _bgr555(242, 236, 255),   # Pal 0: Moon-lavender & star-white
            0,  bg, _bgr555(32, 164, 188),  _bgr555(140, 252, 244),   # Pal 1: Luminous faceted turquoise crystal
            0,  bg, _bgr555(216, 144, 36),  _bgr555(255, 232, 112),   # Pal 2: Glowing amber spore-gold
            0,  bg, _bgr555(58, 32, 88),    _bgr555(184, 72, 140),    # Pal 3: Amethyst socket & magenta shard
        ]
    if style == "diesel_cockpit":
        # Matte charcoal-carbon cockpit + crisp aviation white + checkered copper/brass + lime-green RPM turbo!
        bg = _bgr555(22, 24, 28)
        return [
            bg, bg, _bgr555(156, 164, 176), _bgr555(252, 252, 252),   # Pal 0: Aviation steel & bright white
            0,  bg, _bgr555(196, 108, 36),  _bgr555(248, 200, 72),    # Pal 1: Brushed copper & brass bezel
            0,  bg, _bgr555(44, 184, 88),   _bgr555(152, 252, 132),   # Pal 2: Emerald-lime RPM / turbo green
            0,  bg, _bgr555(56, 58, 64),    _bgr555(232, 72, 48),     # Pal 3: Carbon recess & redline amber
        ]
    if style == "desert_tablet":
        # Warm sun-baked sandstone tablet backing + ivory carved runes + gilded terracotta relief + lapis turquoise!
        bg = _bgr555(46, 30, 16)
        return [
            bg, bg, _bgr555(204, 164, 116), _bgr555(255, 248, 228),   # Pal 0: Sandstone & ivory carved glyphs
            0,  bg, _bgr555(196, 128, 40),  _bgr555(255, 220, 92),    # Pal 1: Carved desert gold & ochre relief
            0,  bg, _bgr555(36, 136, 188),  _bgr555(120, 232, 255),   # Pal 2: Inlaid lapis-lazuli turquoise
            0,  bg, _bgr555(86, 54, 30),    _bgr555(208, 76, 60),     # Pal 3: Carved recess & terracotta ruby
        ]
    if style == "steel_tactical":
        # Military olive-drab gunmetal backing + stencil khaki-white + caution hazard-amber + warhead crimson!
        bg = _bgr555(20, 28, 18)
        return [
            bg, bg, _bgr555(132, 156, 116), _bgr555(244, 248, 228),   # Pal 0: Olive steel & stencil off-white
            0,  bg, _bgr555(196, 140, 24),  _bgr555(252, 216, 48),    # Pal 1: Industrial caution hazard-amber
            0,  bg, _bgr555(184, 56, 36),   _bgr555(255, 132, 68),    # Pal 2: Ordnance orange-crimson
            0,  bg, _bgr555(44, 56, 40),    _bgr555(148, 60, 48),     # Pal 3: Armored recess & dark rust
        ]
    if style == "brass_sonar":
        # Deep bathysphere sea-teal backing + sonar-foam cyan + patinated brass rivets + glowing aqua!
        bg = _bgr555(8, 28, 36)
        return [
            bg, bg, _bgr555(104, 188, 196), _bgr555(232, 255, 252),   # Pal 0: Sea-glass & sonar foam
            0,  bg, _bgr555(176, 116, 40),  _bgr555(248, 212, 88),    # Pal 1: Patinated Nautilus brass
            0,  bg, _bgr555(24, 176, 168),  _bgr555(120, 255, 232),   # Pal 2: Bioluminescent sonar aqua
            0,  bg, _bgr555(28, 62, 72),    _bgr555(172, 68, 72),     # Pal 3: Porthole shadow & pressure red
        ]
    if style == "celestial_grimoire":
        # Deep midnight-velvet JRPG window + moonlit silver text + antique star-gold filigree + astral cyan MP!
        bg = _bgr555(12, 14, 38)
        return [
            bg, bg, _bgr555(152, 160, 216), _bgr555(248, 248, 255),   # Pal 0: Starlight silver & crisp white
            0,  bg, _bgr555(188, 128, 44),  _bgr555(255, 224, 112),   # Pal 1: Antique celestial gold filigree
            0,  bg, _bgr555(44, 156, 216),  _bgr555(148, 244, 255),   # Pal 2: Astral sapphire & glowing cyan MP
            0,  bg, _bgr555(36, 132, 92),   _bgr555(104, 248, 172),   # Pal 3: Emerald HP bar & shaded emerald text
        ]
    # Classic default (exact legacy palette for bit-for-bit compatibility!)
    slate = _bgr555(12, 22, 38)
    return [
        slate, slate, _bgr555(124, 168, 196), _bgr555(248, 252, 255),
        0, slate, _bgr555(184, 124, 44), _bgr555(248, 232, 96),
        0, slate, _bgr555(36, 152, 208), _bgr555(136, 248, 255),
        0, slate, _bgr555(44, 58, 76), _bgr555(124, 56, 68),
    ]


def apply_hud_theme_tiles(draw_art, style, glyph=None):
    """Override border, divider, corner jewel, gauge pip, and genre-specific HUD tiles (20..30) + font styling."""
    if style == "classic":
        return

    # Shared genre-specific HUD tiles in free slots 20..30 (0 = hardware transparent!)
    # Tiles 20..23: Vertical Mega Man X-style energy tower (transparent sides!)
    draw_art(20, [
        "01222210",
        "01111110",
        "01211210",
        "01111110",
        "01222210",
        "01111110",
        "01211210",
        "01111110",
    ])
    draw_art(21, [
        "01333310",
        "01332210",
        "01222210",
        "01111110",
        "01333310",
        "01332210",
        "01222210",
        "01111110",
    ])
    draw_art(22, [
        "00000000",
        "00000000",
        "00111100",
        "01333310",
        "01222210",
        "01111110",
        "01222210",
        "01111110",
    ])
    draw_art(23, [
        "01222210",
        "01111110",
        "01222210",
        "01333310",
        "00111100",
        "00000000",
        "00000000",
        "00000000",
    ])
    # Tiles 24..26: Zelda ALttP compact equipped item icons (Sword, Boomerang, Bomb)
    draw_art(24, [
        "11111131",
        "11111331",
        "11113321",
        "11133211",
        "12132111",
        "11221111",
        "12112111",
        "11111111",
    ])
    draw_art(25, [
        "11111111",
        "11333311",
        "13322331",
        "13211121",
        "11111121",
        "11111231",
        "11112211",
        "11111111",
    ])
    draw_art(26, [
        "11111311",
        "11113111",
        "11122111",
        "11233211",
        "12332221",
        "12322221",
        "11222211",
        "11111111",
    ])
    # Tiles 27..28: Floating transparent arcade horizontal meter segments (SF2/F-Zero/Contra!)
    draw_art(27, [
        "00000000",
        "11111111",
        "12222221",
        "12111121",
        "12111121",
        "12222221",
        "11111111",
        "00000000",
    ])
    draw_art(28, [
        "00000000",
        "11111111",
        "13333331",
        "13333321",
        "12222221",
        "12222221",
        "11111111",
        "00000000",
    ])
    # Tile 29: Floating rounded pill corner (0 outside, dark 1 inside, beveled 3/2 rim)
    draw_art(29, [
        "00000000",
        "00111111",
        "01333333",
        "01322222",
        "01321111",
        "01321111",
        "01321111",
        "01321111",
    ])
    # Tile 30: Default emblem (overridden per style below!)
    draw_art(30, [
        "00011000",
        "00133100",
        "01332310",
        "13322231",
        "01222210",
        "00122100",
        "00011000",
        "00000000",
    ])

    # Upgrade floating transparent ASCII glyphs (45..90) with crisp 4-way dark outline
    # so text floating directly over bright skies/water/arenas is 100% razor-sharp!
    if glyph is not None:
        import numpy as np
        # Stamp transparent outlined '-', '.', '/' at ASCII 45, 46, 47
        draw_art(45, [
            "00000000",
            "00000000",
            "01111110",
            "13333331",
            "12222221",
            "01111110",
            "00000000",
            "00000000",
        ])
        draw_art(46, [
            "00000000",
            "00000000",
            "00000000",
            "00000000",
            "00111000",
            "01331000",
            "01221000",
            "00110000",
        ])
        draw_art(47, [
            "00000110",
            "00001310",
            "00013210",
            "00132100",
            "01321000",
            "01210000",
            "01100000",
            "00000000",
        ])
        # Apply full 4-way outline on transparent ASCII digits/letters + subtle per-genre font weight!
        for code in list(range(48, 58)) + list(range(65, 91)):
            g = glyph(code)
            fg = (g == 2) | (g == 3)
            if not np.any(fg):
                continue
            if style == "diesel_cockpit":
                # Sleek racing italic slant on top 3 rows!
                sfg = np.zeros_like(fg)
                sfg[:3, 1:] = fg[:3, :-1]
                sfg[3:, :] = fg[3:, :]
                fg = sfg
            out = np.zeros((8, 8), dtype=np.uint8)
            # 4-way + bottom-right outline in dark ink (1)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                y0, y1 = max(0, dy), min(8, 8 + dy)
                x0, x1 = max(0, dx), min(8, 8 + dx)
                sy0, sy1 = max(0, -dy), min(8, 8 - dy)
                sx0, sx1 = max(0, -dx), min(8, 8 - dx)
                out[y0:y1, x0:x1][fg[sy0:sy1, sx0:sx1]] = 1
            if style == "celestial_grimoire":
                # Crisp JRPG bright white with subtle lower-row shading
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 5 else 2
            elif style == "steel_tactical":
                # Chunky military stencil: bold bright upper 4 rows
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 4 else 2
            elif style == "clockwork_duel":
                # Arcade metallic gold/ivory split bevel
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 3 else (2 if y < 6 else 3)
            else:
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 3 else 2
            g[:] = out

        # Mirror distinctive genre font shading into opaque panel lettering (91..126) too!
        panel_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
        for idx, ch in enumerate(panel_chars):
            if ch == " ":
                continue
            src = glyph(ord(ch))
            dst = glyph(91 + idx)
            dst[:] = 1
            dst[src == 2] = 2
            dst[src == 3] = 3

    if style == "clockwork_duel":
        # Ornate clockwork gear-tooth corner + scalloped filigree rail + solid arcade fighting life bars!
        draw_art(1, [
            "13133333",
            "33322222",
            "13233222",
            "32312321",
            "32223111",
            "32211111",
            "13211111",
            "32111111",
        ])
        draw_art(2, [
            "11111111",
            "33313331",
            "22232223",
            "23322332",
            "11221122",
            "11111111",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "11323111",
            "11232111",
            "11323111",
            "11232111",
            "11323111",
            "11232111",
            "11323111",
            "11232111",
        ])
        draw_art(4, [
            "11111111",
            "33333333",
            "22333222",
            "22323222",
            "11323111",
            "11232111",
            "11323111",
            "11232111",
        ])
        draw_art(5, [
            "11111111",
            "33133313",
            "22322232",
            "11211121",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Sun-gear corner emblem
        draw_art(15, [
            "11131111",
            "13121311",
            "11232111",
            "32313231",
            "11232111",
            "13121311",
            "11131111",
            "11111111",
        ])
        # Connected classic arcade fighting life bar (flush seamless bar segments!)
        draw_art(18, [
            "22222222",
            "11111111",
            "12111121",
            "11111111",
            "11111111",
            "12111121",
            "22222222",
            "11111111",
        ])
        draw_art(19, [
            "33333333",
            "33333333",
            "32222223",
            "22222222",
            "22222222",
            "22222222",
            "33333333",
            "11111111",
        ])
        return

    if style == "crystal_cavern":
        # Angular faceted crystal shard corners, diamond stalactite rails, glowing hex-crystal pips!
        draw_art(1, [
            "11133333",
            "11332222",
            "13323322",
            "33231211",
            "32311111",
            "32211111",
            "32111111",
            "32111111",
        ])
        draw_art(2, [
            "11131111",
            "33333333",
            "22323222",
            "12232211",
            "11121111",
            "11111111",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "11131111",
            "11323111",
            "11232111",
            "11131111",
            "11323111",
            "11232111",
            "11131111",
            "11323111",
        ])
        draw_art(4, [
            "11131111",
            "33333333",
            "22323222",
            "11323111",
            "11232111",
            "11131111",
            "11323111",
            "11232111",
        ])
        draw_art(5, [
            "11111111",
            "13322331",
            "33233233",
            "12211221",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Faceted diamond crystal jewel
        draw_art(15, [
            "11131111",
            "11333111",
            "13323311",
            "33222331",
            "13222311",
            "11222111",
            "11121111",
            "11111111",
        ])
        # Hexagonal crystal energy pips
        draw_art(18, [
            "11222211",
            "12111121",
            "21111112",
            "21111112",
            "21111112",
            "12111121",
            "11222211",
            "11111111",
        ])
        draw_art(19, [
            "11333311",
            "13333231",
            "33322223",
            "33222223",
            "32222223",
            "12222221",
            "11222211",
            "11111111",
        ])
        return

    if style == "diesel_cockpit":
        # Checkered racing flag rails + riveted steel instrument corners + slanted tachometer RPM bars!
        draw_art(1, [
            "33333333",
            "32222222",
            "32331331",
            "32331331",
            "32113211",
            "32111111",
            "32311111",
            "32111111",
        ])
        draw_art(2, [
            "33333333",
            "33113311",
            "33113311",
            "11221122",
            "11221122",
            "22222222",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "11322111",
            "11312111",
            "11322111",
            "11322111",
            "11312111",
            "11322111",
            "11322111",
            "11312111",
        ])
        draw_art(4, [
            "33333333",
            "33113311",
            "33113311",
            "11322111",
            "11322111",
            "22322222",
            "11322111",
            "11322111",
        ])
        draw_art(5, [
            "11111111",
            "33113311",
            "11221122",
            "22222222",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Slanted digital RPM bars
        draw_art(18, [
            "11122221",
            "11211121",
            "11211211",
            "12111211",
            "12112111",
            "21112111",
            "22221111",
            "11111111",
        ])
        draw_art(19, [
            "11133331",
            "11333321",
            "11333221",
            "13332221",
            "13322211",
            "33222211",
            "22222111",
            "11111111",
        ])
        return

    if style == "desert_tablet":
        # Stepped ancient sandstone temple-key fretwork rails + carved column dividers + sun-scarab pips!
        draw_art(1, [
            "33333333",
            "32222222",
            "32333322",
            "32311322",
            "32322311",
            "32221111",
            "32321111",
            "32221111",
        ])
        draw_art(2, [
            "33333333",
            "22222222",
            "33313331",
            "31313131",
            "31333133",
            "11111111",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "13222311",
            "13212311",
            "13222311",
            "13212311",
            "13222311",
            "13212311",
            "13222311",
            "13212311",
        ])
        draw_art(4, [
            "33333333",
            "22222222",
            "33333331",
            "13222311",
            "13212311",
            "13222311",
            "13212311",
            "13222311",
        ])
        draw_art(5, [
            "11111111",
            "33313331",
            "21232123",
            "22222222",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Sun-scarab jewel
        draw_art(15, [
            "11133111",
            "11322311",
            "13233231",
            "13233231",
            "11322311",
            "11211211",
            "11122111",
            "11111111",
        ])
        return

    if style == "steel_tactical":
        # Industrial diagonal caution-stripe rails (///) + quad-bolted heavy armor corners + block ammo pips!
        draw_art(1, [
            "33333333",
            "32222222",
            "32312231",
            "32112211",
            "32222111",
            "32312111",
            "32112111",
            "32222111",
        ])
        draw_art(2, [
            "22222222",
            "33311333",
            "33113331",
            "31133311",
            "22222222",
            "11111111",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "12322211",
            "12322211",
            "12312211",
            "12322211",
            "12322211",
            "12312211",
            "12322211",
            "12322211",
        ])
        draw_art(4, [
            "22222222",
            "33333333",
            "32322231",
            "22322222",
            "12322211",
            "12312211",
            "12322211",
            "12322211",
        ])
        draw_art(5, [
            "11111111",
            "33113311",
            "31133113",
            "22222222",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Tactical cross-bolt
        draw_art(15, [
            "11111111",
            "11233211",
            "12311321",
            "13122131",
            "13122131",
            "12311321",
            "11233211",
            "11111111",
        ])
        return

    if style == "brass_sonar":
        # Rounded brass Nautilus porthole rivets + double-piped submarine bulkhead rails + capsule gauge!
        draw_art(1, [
            "11333333",
            "13322222",
            "33233222",
            "32312321",
            "32222111",
            "32211111",
            "32211111",
            "32111111",
        ])
        draw_art(2, [
            "11111111",
            "33333333",
            "22232222",
            "11111111",
            "33333333",
            "22222222",
            "11111111",
            "11111111",
        ])
        draw_art(5, [
            "11111111",
            "33333333",
            "21222122",
            "22222222",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # Capsule pressure pips
        draw_art(18, [
            "11222211",
            "12111121",
            "12111121",
            "12111121",
            "12111121",
            "12111121",
            "11222211",
            "11111111",
        ])
        draw_art(19, [
            "11333311",
            "13333221",
            "13322221",
            "13222221",
            "12222221",
            "12222221",
            "11222211",
            "11111111",
        ])
        return

    if style == "celestial_grimoire":
        # Classic SNES JRPG double-filigree scroll border + 4-point star clasps + smooth HP/MP bar segments!
        draw_art(1, [
            "11333333",
            "13322222",
            "33233333",
            "32312111",
            "32321111",
            "32311111",
            "32311111",
            "32311111",
        ])
        draw_art(2, [
            "33333333",
            "22232223",
            "13323332",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        draw_art(3, [
            "11323111",
            "11323111",
            "11333111",
            "11323111",
            "11323111",
            "11333111",
            "11323111",
            "11323111",
        ])
        draw_art(4, [
            "33333333",
            "22232222",
            "13323331",
            "11323111",
            "11323111",
            "11333111",
            "11323111",
            "11323111",
        ])
        draw_art(5, [
            "11111111",
            "33323332",
            "22332233",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
            "11111111",
        ])
        # 4-point starlight emblem
        draw_art(15, [
            "11131111",
            "11131111",
            "11232111",
            "33333331",
            "11232111",
            "11131111",
            "11131111",
            "11111111",
        ])
        # Flush JRPG enemy/party HP bar segments
        draw_art(18, [
            "22222222",
            "11111111",
            "11211211",
            "11111111",
            "11111111",
            "11211211",
            "22222222",
            "11111111",
        ])
        draw_art(19, [
            "33333333",
            "33333333",
            "32333323",
            "22222222",
            "22222222",
            "22222222",
            "33333333",
            "11111111",
        ])
