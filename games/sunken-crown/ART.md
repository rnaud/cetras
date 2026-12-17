# Sunken Crown Art Provenance

All gameplay, title, HUD, platform, creature, relic, and weapon artwork for **Sunken Crown** is original and was developed through a holistic **Nano Banana 3** (`gemini-nano-banana-3`) visual exploration pass prior to slicing and 4bpp SNES quantization:

## Holistic Concept Exploration (`reference/`)
1. `reference/concept_gameplay.png` — Full-screen SNES gameplay & HUD visual target (dark-navy/gold HUD bar, sunlit Atlantean ruins, carved marble-coral platforms, brass diver, glowing harpoon spear, jellyfish, horned abyssal guardian, pearl clam, Sunken Crown).
2. `reference/title_banner.png` — Illustrated Mode 1 `SUNKEN CROWN` title screen concept (golden beveled typography, jeweled crown, sunken temple arches, diver gazing into the trench).
3. `reference/sprites_sheet.png` — Cohesive 3×2 magenta-keyed creature & relic sheet (bioluminescent jellyfish, horned abyssal guardian, aged brass shipwreck valve, open clam pearl, glowing Atlantean trident upgrade, jeweled Sunken Crown).
4. `reference/platform_and_harpoon.png` — Cohesive magenta-keyed carved Atlantean marble-coral platform slab and glowing cyan/silver barbed harpoon spear projectile.

## Derived SNES Production Assets (`art/`)
- **Mode 1 Title Screen Banner:** `art/title_banner_nb3.png` (256×112, 7×15-color Mode 1 tile subpalettes via `marquee.banner`, paired with a gold-framed dark-navy BG3 title menu).
- **Framed SNES HUD:** `scene.hud_frame: true` — gold-trimmed dark-navy top status bar (`CORAL SHELF` / `KELP TRENCH` / `CROWN VAULT`, red hearts, pearl goal markers) and bottom dialogue bar.
- **Backgrounds:** `art/sky_76b61516d141058f.png` (sunlit ocean surface & rays), `art/street_2e78f801bcce4c1e.png` (sunken Atlantean temple ruins), `art/ground_71a1726ba90f46ae.png` (sandy reef floor), plus per-level CGRAM depth tints.
- **Carved Marble-Coral Platforms:** `art/platform_nb3.png` (3-sliced into dedicated BG palette bank 7 across every platform).
- **Custom Harpoon Spear Projectile:** `art/harpoon_nb3.png` (24×8 3-tile OBJ sprite in `ICON + 17..19`, horizontally flipped when firing left).
- **Hero Sprite Sheet:** `art/diver_nb3.png` + `art/diver_nb3.json` (17 poses at 32×40, P1 brass/navy suit + P2 brass/rose suit).
- **Creatures & Relics:** `art/relics.pixels.json` (7× 32×32 frames across OBJ palette 2 for valve/pearl/trident/crown and `palettes.enemy` OBJ palette 3 for jellyfish/guardian, verified offline via `./cetras art-bible --project games/sunken-crown --verify`).
