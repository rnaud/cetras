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
    """Return 16 BGR555 words for BG3 palettes 0..3 — 7 radically distinct genre color worlds."""
    if style == "clockwork_duel":
        # FIGHTER (Street Fighter II): Molten Yellow-to-Crimson Flame + Hot-Magenta Super + Pure White!
        bg = _bgr555(36, 8, 12)
        return [
            bg, _bgr555(20, 4, 8),   _bgr555(176, 160, 168), _bgr555(255, 252, 248),  # Pal 0: Crisp Arcade White/Silver
            0,  _bgr555(20, 4, 8),   _bgr555(228, 48, 20),   _bgr555(255, 244, 64),   # Pal 1: SF2 Yellow-to-Flame-Red!
            0,  _bgr555(20, 4, 8),   _bgr555(192, 36, 196),  _bgr555(255, 160, 255),  # Pal 2: Hot-Magenta / Plasma Super!
            0,  _bgr555(20, 4, 8),   _bgr555(96, 16, 28),    _bgr555(224, 36, 48),    # Pal 3: Deep Crimson bar recess
        ]
    if style == "crystal_cavern":
        # PLATFORMER (Mega Man X): Electric Cyan-Blue LIFE + Radioactive Acid-Lime Blink + Ice White!
        bg = _bgr555(14, 12, 32)
        return [
            bg, _bgr555(8, 8, 20),   _bgr555(116, 184, 224), _bgr555(236, 252, 255),  # Pal 0: Cyber Ice-White
            0,  _bgr555(8, 8, 20),   _bgr555(20, 132, 236),  _bgr555(132, 252, 255),  # Pal 1: Mega Man X Electric Blue-Cyan!
            0,  _bgr555(8, 8, 20),   _bgr555(40, 184, 56),   _bgr555(196, 255, 84),   # Pal 2: Radioactive Acid-Lime!
            0,  _bgr555(8, 8, 20),   _bgr555(44, 28, 88),    _bgr555(136, 52, 184),   # Pal 3: Ultraviolet empty cells
        ]
    if style == "diesel_cockpit":
        # MODE 7 RACER (F-Zero / Ferrari / SMK): Pure White + Motorsport Red-Orange + Neon Tachometer Green!
        bg = _bgr555(20, 22, 26)
        return [
            bg, _bgr555(10, 12, 16), _bgr555(168, 176, 192), _bgr555(255, 255, 255),  # Pal 0: Pure Motorsport White
            0,  _bgr555(10, 12, 16), _bgr555(212, 24, 24),   _bgr555(255, 136, 64),   # Pal 1: Racing Red & Flame Orange!
            0,  _bgr555(10, 12, 16), _bgr555(24, 168, 60),   _bgr555(128, 255, 100),  # Pal 2: Tachometer Neon Green!
            0,  _bgr555(10, 12, 16), _bgr555(52, 56, 68),    _bgr555(128, 132, 144),  # Pal 3: Slate Carbon empty bars
        ]
    if style == "desert_tablet":
        # TOP-DOWN ZELDA (A Link to the Past): Warm Mahogany Sandstone + Parchment + Terracotta Copper + Forest Jade + Ruby!
        bg = _bgr555(54, 26, 12)
        return [
            bg, bg,                  _bgr555(204, 164, 108), _bgr555(255, 244, 208),  # Pal 0: Warm Cream Parchment
            0,  bg,                  _bgr555(184, 88, 32),   _bgr555(252, 196, 92),   # Pal 1: Carved Terracotta Copper
            0,  bg,                  _bgr555(28, 144, 56),   _bgr555(108, 236, 120),  # Pal 2: Forest Emerald-Jade!
            0,  bg,                  _bgr555(100, 48, 24),   _bgr555(224, 52, 56),    # Pal 3: Mahogany recess & Ruby Hearts
        ]
    if style == "steel_tactical":
        # RUN-AND-GUN (Contra III / Metal Slug): Military Olive-Drab + Ammo-Crate Khaki + Signal-Flare Yellow + Ordnance Scarlet!
        bg = _bgr555(22, 34, 18)
        return [
            bg, _bgr555(12, 20, 10), _bgr555(148, 160, 104), _bgr555(244, 240, 196),  # Pal 0: Ammo-Crate Khaki Cream
            0,  _bgr555(12, 20, 10), _bgr555(212, 116, 16),  _bgr555(255, 224, 40),   # Pal 1: Signal-Flare Yellow-Amber
            0,  _bgr555(12, 20, 10), _bgr555(188, 28, 24),   _bgr555(255, 108, 68),   # Pal 2: Ordnance Signal Scarlet!
            0,  _bgr555(12, 20, 10), _bgr555(48, 64, 40),    _bgr555(108, 116, 76),   # Pal 3: Gunmetal Olive recess
        ]
    if style == "brass_sonar":
        # HORIZONTAL SHMUP (R-Type III / Gradius III): Deep Abyssal Teal + Phosphor Seafoam + Coral-Orange + Electric Sea-Green!
        bg = _bgr555(6, 36, 44)
        return [
            bg, _bgr555(4, 18, 24),  _bgr555(92, 188, 160),  _bgr555(228, 255, 240),  # Pal 0: Phosphor Seafoam-White
            0,  _bgr555(4, 18, 24),  _bgr555(204, 52, 28),   _bgr555(255, 148, 76),   # Pal 1: Vibrant Coral-Vermilion!
            0,  _bgr555(4, 18, 24),  _bgr555(24, 168, 112),  _bgr555(112, 255, 184),  # Pal 2: Bioluminescent Sea-Green!
            0,  _bgr555(4, 18, 24),  _bgr555(24, 68, 84),    _bgr555(68, 128, 144),   # Pal 3: Abyssal Steel empty gauge
        ]
    if style == "celestial_grimoire":
        # CLASSIC 16-BIT JRPG (Final Fantasy VI / Chrono Trigger): Royal Sapphire-Blue Window + Pearl White + Blossom Peach + Periwinkle + Mint HP!
        bg = _bgr555(16, 32, 112)
        return [
            bg, bg,                  _bgr555(136, 156, 232), _bgr555(252, 252, 255),  # Pal 0: Royal FF6 Blue & Pearl White!
            0,  bg,                  _bgr555(208, 112, 128), _bgr555(255, 212, 172),  # Pal 1: Blossom Peach-Rose Filigree!
            0,  bg,                  _bgr555(116, 92, 228),  _bgr555(212, 188, 255),  # Pal 2: Luminous Periwinkle-Violet!
            0,  bg,                  _bgr555(28, 160, 100),  _bgr555(104, 252, 164),  # Pal 3: Bright Mint-Emerald HP!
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
        # Render the game's completely bespoke 7x7 genre bitmap font from hud_fonts.py!
        import hud_fonts
        font_map = hud_fonts.STYLE_FONTS.get(style, {})
        for ch, rows_txt in font_map.items():
            fg = np.zeros((8, 8), dtype=bool)
            for ry, rstr in enumerate(rows_txt[:7]):
                for rx, bit in enumerate(rstr[:7]):
                    if bit == "#":
                        fg[ry, rx] = True
            out = np.zeros((8, 8), dtype=np.uint8)
            # 4-way + drop-shadow outline in dark ink (1) so floating glyphs stay razor-sharp over bright art!
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                y0, y1 = max(0, dy), min(8, 8 + dy)
                x0, x1 = max(0, dx), min(8, 8 + dx)
                sy0, sy1 = max(0, -dy), min(8, 8 - dy)
                sx0, sx1 = max(0, -dx), min(8, 8 - dx)
                out[y0:y1, x0:x1][fg[sy0:sy1, sx0:sx1]] = 1
            if style == "celestial_grimoire":
                # Classic Square JRPG crisp pure white with delicate 1px bottom-right periwinkle drop-shadow
                out[1:8, 1:8][fg[:7, :7]] = 2
                out[fg] = 3
            elif style == "desert_tablet":
                # Classic Zelda ALttP carved crisp serif (bright ivory top 5 rows, warm lower bevel)
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 5 else 2
            elif style == "clockwork_duel":
                # Street Fighter II molten yellow-to-flame-red arcade gradient!
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 4 else 2
            elif style == "crystal_cavern":
                # Mega Man X cyber-tech crisp top-edge neon highlight
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 3 else 2
            elif style == "diesel_cockpit":
                # 7-segment LCD + motorsport crisp bright numerals & racing bevel
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 4 else 2
            elif style == "brass_sonar":
                # R-Type III / Gradius III sharp horizontal scan-bevel arcade letters
                for y in range(8):
                    out[y][fg[y]] = 3 if (y in (0, 1, 2, 4)) else 2
            else:
                # Military stencil block: high-contrast bold upper 4 rows
                for y in range(8):
                    out[y][fg[y]] = 3 if y < 4 else 2
            glyph(ord(ch))[:] = out

        # Mirror each bespoke genre font into opaque panel lettering (91..126) too!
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
