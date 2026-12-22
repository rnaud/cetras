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
- **Mode 1 title screen (`art/title_screen.png`):** 256×224, 7×15-color Mode 1 tile subpalettes via `marquee.banner`; see "Title screen" below. `art/title_banner_nb3.png` is the earlier 256×112 banner.
- **1993–1994 Riveted Brass HUD (`scene.hud_frame: true`):** 2bpp BG3 3-tone metallic-shaded 7×7 font, 16×16 brass mini-submarine emblem, recessed heart sockets, live cyan `WAVE` charge bar, live `BOSS` HP bar, and chiseled stone bottom warning ribbon.
- **Ocean Ruins Backdrops:** `art/sky_76b61516d141058f.png`, `art/street_2e78f801bcce4c1e.png`, `art/ground_71a1726ba90f46ae.png` with per-stage depth CGRAM tints and HDMA shimmering water.

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Redrawn by hand in code by `source/ui/make_ui.py` FROM a Nano Banana 3 exploration of the title menu. The script places every pixel and rewrites both sheets (and their `.preview.png`) byte for byte: `python3 games/sunken-crown/source/ui/make_ui.py`. The exploration is a reference that was looked at and redrawn, not an art input: it is not in the repository, nothing reads, traces or quantizes it, and generation never runs during builds.

**Exploration (reference only):**

- File: `sunken-crown_ui_menu_a.png` (1024×1024), kept on the author's computer
- Model: Nano Banana 3 (`gemini-nano-banana-3`)
- Generated: 2026-12-21T16:15:36Z
- Reference image sent with the request: `art/title_banner_nb3.png`
- SHA-256: `f4dd29dff03a29795fc24b62b7c92e2eb47cb2fdab9afee6a2b5dd414dc3add7`
- Direction: "Brass diving-helmet portholes, rivets and strands of kelp around the menu box"
- Full prompt: "Original Super Nintendo menu art for SUNKEN CROWN, a side-scrolling shoot-'em-up. Brass diving-helmet portholes, rivets and strands of kelp around the menu box. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

What was taken from it: the menu box framed by a polished, riveted brass pipe with rounded elbow corners, a navy-teal fill, a gold START line over cream lines, round brass portholes, and a PRESS START bar between brass pipe edges; the colours were sampled from it. What was left out: the kelp strands over the frame (BG3 has no room for them), the pipe stub off one corner and the horizontal pipe divider inside the box (the box's corners are one flipped tile and `scene.menu` has no divider), the helmet cursor (the PRESS START bar keeps the HUD style's small helmet badge at its left end), and the star bullets beside the prompt.

- **Frame:** one brass pipe for every edge: two transparent rows, a bright highlight line, three rows of brass body, then the fill. The menu box and the HUD bars carry a small bright rivet in every tile; the PRESS START bar and the results strip are the plain pipe. Corners are rounded 90° elbows with a collar ring across the bend, and a HUD divider meets the bar in a pipe tee. Jewels are round brass portholes with teal glass. Gauge cells are small portholes, unlit (dark brass ring, dark glass) or lit (bright brass ring, teal glass; gold when the WAVE gauge is full). Heart and goal sockets are unlit portholes. The bullet is a round rivet on the baseline.
- **Font:** a rounded 6×7 nautical serif, with bracketed feet on B, D, E, F, L, P, R and T. The letters are solid tone 3 (cream on text lines, gold on accent lines) with a one-pixel brass drop shadow and a navy outline all round.
- **Palettes:** navy-teal fill `#1b3244` is colour 1 in all four. `text`: brass `#9b7539`, cream `#f0ead8`. `accent`: brass `#9b7539`, gold `#f0c050`. `highlight`: bright brass `#caa45a`, teal glass `#58c8c0`. `recess`: dark brass `#6e542e`, unlit glass `#285c6c`. `backdrop`: `#0f2030` below the banner. The fill, the brass and bright brass, cream, gold and the backdrop were sampled from the exploration; the teal glass, the unlit glass and the recess brass (lighter than the sampled `#433625`, which vanished against the fill) were chosen to sit with them.
- **Layout (`scene.menu`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save) float in the dark water under the banner, with a porthole as the cursor. The exploration's pipe box, control lines and start bar are left out of the title to keep it simple. The clear screen stays the `minimal` results strip, now between two brass pipes, with the bar.

## Title screen (`art/title_screen.png`)

- **Picture:** `reference/title_banner.png` (1344×756, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save), in serif letters in brass and gold, with the brass submarine from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
