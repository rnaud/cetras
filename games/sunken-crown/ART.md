# Sunken Crown Art Provenance

All gameplay, title, HUD, submarine, weapon, enemy, boss, and explosion artwork for **Sunken Crown** is original and was developed through a holistic **Nano Banana 3** (`gemini-nano-banana-3`) visual exploration pass prior to slicing and 4bpp SNES quantization:

## Holistic Concept Exploration (`reference/`)
1. `reference/rtype_concept.png` — Full-screen 1994 SNES underwater R-Type gameplay mockup (riveted brass HUD with submarine emblem, WAVE & BOSS meters, Nautilus mini-sub firing plasma torpedoes & crescent Wave Cannon, jellyfish, nautilus drones, fiery explosions, and giant biomechanical Kraken boss).
2. `reference/rtype_sub_and_fx.png` — Magenta-keyed 3×2 sheet: brass-and-navy mini-submarine, 32×32 electric-cyan R-Type Wave Cannon beam, blazing crimson-orange-white enemy plasma orb, and 3-frame animated underwater explosion (starburst flash → billowing fireball → crimson smoke + cyan shockwave bubble ring).
3. `reference/rtype_bosses_and_foes.png` — Magenta-keyed 3×2 sheet: bioluminescent jellyfish, armored mechanical nautilus drone, glowing Force Pod power-up, and three giant 64×64 multi-sprite bosses (*Coral Leviathan*, *Abyssal Manta*, *Kraken King*).
4. `reference/hud_explorations.png` — Three 1993–1994 SNES-era riveted brass & Atlantean stone HUD explorations.
5. `reference/title_banner.png` — Illustrated Mode 1 `SUNKEN CROWN` title banner.

## Derived SNES Production Assets (`art/`)
- **Resident Shmup Sprite Pack (`art/shmup_sprites.json`):** 23× 32×32 OBJ VRAM slots (`0..22`) across 6 dedicated 15-color palettes (`p1` brass/navy sub, `p2` rose/brass sub, `weapon` cyan/gold energy + Wave Cannon + Force Pod + Crown, `bio` crimson/coral Jellyfish + Coral Leviathan + Kraken King, `mech` teal/brass Nautilus + Abyssal Manta, `fx` fiery explosions + 16×16/8×8 blazing enemy plasma orbs).
- **Mode 1 Title Screen Banner (`art/title_banner_nb3.png`):** 256×112, 7×15-color Mode 1 tile subpalettes via `marquee.banner`.
- **1993–1994 Riveted Brass HUD (`scene.hud_frame: true`):** 2bpp BG3 3-tone metallic-shaded 7×7 font, 16×16 brass mini-submarine emblem, recessed heart sockets, live cyan `WAVE` charge bar, live `BOSS` HP bar, and chiseled stone bottom warning ribbon.
- **Ocean Ruins Backdrops:** `art/sky_76b61516d141058f.png`, `art/street_2e78f801bcce4c1e.png`, `art/ground_71a1726ba90f46ae.png` with per-stage depth CGRAM tints and HDMA shimmering water.

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn in code by `source/ui/make_ui.py`; no AI generation and no tracing. The script places every pixel and rewrites both sheets (and their `.preview.png`) byte for byte: `python3 games/sunken-crown/source/ui/make_ui.py`.

- **Frame:** brass. HUD bars are brass pipes with a coupling ring in every tile and rounded elbows at the corners. Box frames are porthole rings with bolts. The PRESS START bar and the results strip are edged with foam-crested waves and rising bubbles. Gauge cells are verdigris bubbles and coral pearls, heart sockets are verdigris portholes, and coral pearls mark the bar ends.
- **Font:** a rounded 6×7 nautical serif, with bracketed feet on B, D, E, F, L, P, R and T. It has foam on the upper rows, sea-glass below and a navy outline all round.
- **Palettes:** abyss navy colour 1 in all four; foam and sea-glass text, brass accent, coral highlight, verdigris recess; a deep-water backdrop under the banner.
- **Layout (`scene.menu`):** the title menu is frameless, with centred lines set straight into the deep water below the banner and a brass-and-wave PRESS START bar. The clear screen is the `minimal` results strip between two wave ribbons, with the bar.
