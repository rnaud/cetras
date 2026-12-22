# Art inputs for the genre kits

This page lists what each genre kit (`kits/<genre>/<genre>.c`) expects from the
files named in `games/<game>/game.json` → `art`. Use it to draw your own art
without reading the converters. Everything here was checked against the Python
in `tools/`. Items marked **Unconfirmed** were not traced all the way through.

The showcase games are working examples: `sunken-crown` (shmup), `iron-front`
(rungun), `sunstone-keep` (topdown), `apex-circuit` (kart), `solar-strike`
(fighter), `cobalt-dash` (platformer) and `astral-loom` (rpg). Their art is
mostly 1344×756 generated PNGs, so every converter resizes it heavily. They show
the layouts, not pixel-exact technique.

An `art` value is a file stem in `games/<game>/art/`, with no extension. Each
converter adds `.png`, `.json` or `.pixels.json` itself.

## 0. Two routes: exact indexed sheets first, quantizing optional

Every kit's sprite, tile and portrait inputs, and the full-screen pictures (title
banner, kart horizon, fighter stage `bg`, RPG battle backdrop), take either file
for the same key:

- **`<name>.pixels.json`: the exact route (preferred).** Pixels are packed as
  drawn: no crop, resize, colour keying, hue sorting or contrast boost. Index 0 is
  transparent; 1-15 index the palette of the role's *palette group*. The sheet
  carries its palettes: `palette` is the default for every group and an optional
  `palettes` list names one per group (`{"name": "hero", "colors": [15 × "rrggbb"]}`).
  Colours are stored as 8-bit hex and packed to 5 bits per channel (`c >> 3`).
  Code: `tools/indexed_art.py` (`Layout` and `load` for sheets, `Backdrop` and
  `load_backdrop` for pictures), plus a `pack_*` function in each kit module.
- **`<name>.png`: the high-colour route.** Unchanged: the PNG is keyed, cut,
  scaled and quantized as described in §2.5 and §4. If both files exist, the
  `.pixels.json` wins.

A sheet gives its roles in one of two ways:

1. **One frame the size of the whole grid** (any name). This is what
   `./cetras import-pixels sheet.png --out art/<name>.pixels.json` writes for an
   indexed PNG drawn on the kit's grid. A role smaller than its cell sits at the
   cell's top-left, or at the offset in the tables below. Pixels outside every
   role must be index 0, or the build stops and names the first one.
2. **One frame per role**, named after the role and exactly the role's size
   (what `art quantize` writes).

What the build checks: unknown frame or palette names, wrong frame sizes,
indices above the kit's limit, and missing roles in tile sets. In sprite sheets
every role is optional: **a role left out keeps the kit's built-in sprite for
that slot, and a palette group with no role given keeps its built-in palette.**
(The RPG kit has no built-in sprites, so there a missing role stays empty.)

**Quantize as a visible pre-step.** `./cetras art quantize --project P [--key KEY] [--force]`
runs the high-colour step for each kit input that is a PNG and writes the indexed
sheet it produced as `art/<name>.pixels.json`, plus `art/<name>.preview.png`
(4× scale) to look at. From then on the build reads the sheet exactly, so you
can fix pixels or colours by hand. For all five kit showcases with PNG inputs
(`cobalt-dash`, `sunstone-keep`, `solar-strike`, `apex-circuit`, `astral-loom`),
quantizing and then building from the written sheets, with the PNGs removed,
gives byte-identical compiled assets (`tests/test_exact_art.py`). It refuses to
overwrite an existing sheet without `--force`. The RPG overworld and battle
sheets share palette groups, so they are quantized together.

Quantize also covers the full-screen pictures: `--key title_banner`,
`--key horizon` (`art.horizon` and every track's `horizon`), `--key bg` (every
fighter stage), `--key rpg_battle_bg`, and in shmup and rungun games `--key sky`,
`--key street` (each including every rungun stage's own) and `--key ground`. For these the sheet is what the kit
shows *after* the high-colour step, including any tiles it merged to fit the
tile budget, so the exact build gives the same bytes. Their previews are at
2× scale. For all seven kit
showcases, quantizing every key and building with the PNGs removed gives
byte-identical compiled assets (`tests/test_exact_art.py`).

For the shmup and rungun `sky`, `street` and `ground`, quantize runs a build
that records what the PNG route produced for each name (`street_art.captured`),
so a rungun stage that names the same PNG as `art.street` gets the picture the
stage shows. It refuses a street or ground that page `scenery`, a `setback`, a
`panorama` repeat or `art.platform` blend into (they are composited in RGB and
have no exact equivalent), and it skips a picture sheet (below).

In the other kits, and in shmup and rungun games whose sheet names none of
the backdrop's palettes (the starters' `grid`, `hall` and `deck`), `sky`,
`street` and `ground` sheets are still pictures: drawn, resized and
re-quantized (§1). The platformer `sky` is exact in its own format (below).

**OBJ palettes 4 and 5 belong to the kit.** The engine's 8×8 icon set (slot
29: tiles 452-455 and 468-471, drawn in OBJ palettes 4 and 5, colours 1-4) is
written only for games that draw it: games on the scene runtime, and the shmup
and rungun kits, which draw its heart as the HUD life counter (palette 4) and
its spark as the rungun ambient particle (`scene.graphics.particles.palette`).
Their packs have no palette 4 or 5 of their own (§4.1), so the icons do not
collide with anything. The platformer, top-down, kart, fighter and RPG kits
draw none of these icons, so all 15 colours of their OBJ palettes 4 and 5 are
the sheet's (`draws_icons` in `tools/art.py`). Until 0.4.0 every kit lost
colours 1-4 of those two palettes to the icon colours.

### 0.1 Per-kit exact formats

Each table is the kit's grid; the code is the `Layout` in the named module.
Platformer sky: a frame named `base` (or the only frame), **256×168**, or a
**128×168** half that is mirrored; palette `sky` (or the default); at most 339
unique 8×8 tiles, H-flips shared (an error, not a silent tile swap). A sky sheet
of any other size (for example the starters' 256×104 `grid`) keeps the old
behaviour: the PNG if there is one, else the gradient.

**`platformer_sprites`** (Platformer): grid 4×2 cells of 32×32 = **128×64**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `hero_idle` | 0, 0 | 0, 0 | 32×32 | `hero` |
| `hero_walk` | 0, 1 | 0, 0 | 32×32 | `hero` |
| `hero_air` | 0, 2 | 0, 0 | 32×32 | `hero` |
| `hero_dash` | 0, 3 | 0, 0 | 32×32 | `hero` |
| `drone` | 1, 0 | 0, 0 | 32×32 | `enemy` |
| `turret` | 1, 1 | 0, 0 | 32×32 | `enemy` |
| `gem` | 1, 2 | 0, 0 | 16×16 | `gem` |
| `boss` | 1, 3 | 0, 0 | 32×32 | `boss` |

Hero faces right. `hero_p2` (optional) is player 2's palette; otherwise it is a regrade of `hero`. Optional extra palettes: `hero_p2`.

**`platformer_tiles`** (Platformer): grid 4×2 cells of 16×16 = **64×32**; every role required; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `floor` | 0, 0 | 0, 0 | 16×16 | `tiles` |
| `wall` | 0, 1 | 0, 0 | 16×16 | `tiles` |
| `ramp_up` | 0, 2 | 0, 0 | 16×16 | `tiles` |
| `bridge` | 0, 3 | 0, 0 | 16×16 | `tiles` |
| `spikes` | 1, 0 | 0, 0 | 16×16 | `tiles` |
| `flag_off` | 1, 1 | 0, 0 | 16×16 | `tiles` |
| `flag_on` | 1, 2 | 0, 0 | 16×16 | `tiles` |
| `gem` | 1, 3 | 0, 0 | 16×16 | `tiles` |

Ramp down is ramp up mirrored. Index 0 shows the sky through the tile.

**`sky`** (Platformer): grid 1×1 cells of 256×168 = **256×168**; every role required; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `base` | 0, 0 | 0, 0 | 256×168 | `sky` |

A 128x168 frame is mirrored to 256x168. At most 339 unique 8x8 tiles (H-flips shared).

**`topdown_sprites`** (Top-down): grid 4×3 cells of 32×32 = **128×96**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `hero_down` | 0, 0 | 0, 0 | 16×16 | `hero` |
| `hero_up` | 0, 1 | 0, 0 | 16×16 | `hero` |
| `hero_right` | 0, 2 | 0, 0 | 16×16 | `hero` |
| `slime` | 0, 3 | 0, 0 | 16×16 | `slime` |
| `knight` | 1, 0 | 0, 0 | 16×16 | `knight` |
| `archer` | 1, 1 | 0, 0 | 16×16 | `archer` |
| `boomerang` | 1, 2 | 0, 0 | 16×16 | `items` |
| `boomerang_icon` | 1, 2 | 16, 0 | 8×8 | `items` |
| `key` | 1, 3 | 0, 0 | 16×16 | `items` |
| `key_icon` | 1, 3 | 16, 0 | 8×8 | `items` |
| `boss` | 2, 0 | 0, 0 | 32×32 | `boss` |
| `relic` | 2, 1 | 0, 0 | 16×16 | `items` |
| `sword` | 2, 2 | 0, 0 | 16×16 | `items` |
| `sword_icon` | 2, 2 | 16, 0 | 8×8 | `items` |
| `heart` | 2, 3 | 0, 0 | 8×8 | `knight` |

Each role sits at its cell's top-left; an 8x8 icon sits right of its 16x16 sprite. Hero faces right (mirrored for left); the sword points up. Walk frames are the drawn frame with a 1 px bob. `hero_p2` (optional) defaults to a regrade of `hero`. Optional extra palettes: `hero_p2`.

**`topdown_tiles`** (Top-down): grid 4×4 cells of 16×16 = **64×64**; every role required except cracked, pedestal; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `floor` | 0, 0 | 0, 0 | 16×16 | `tiles` |
| `wall` | 0, 1 | 0, 0 | 16×16 | `tiles` |
| `water` | 0, 2 | 0, 0 | 16×16 | `tiles` |
| `bush` | 0, 3 | 0, 0 | 16×16 | `tiles` |
| `switch_off` | 1, 0 | 0, 0 | 16×16 | `tiles` |
| `switch_on` | 1, 1 | 0, 0 | 16×16 | `tiles` |
| `door` | 1, 2 | 0, 0 | 16×16 | `tiles` |
| `gate` | 1, 3 | 0, 0 | 16×16 | `tiles` |
| `chest` | 2, 0 | 0, 0 | 16×16 | `tiles` |
| `chest_open` | 2, 1 | 0, 0 | 16×16 | `tiles` |
| `brazier` | 2, 2 | 0, 0 | 16×16 | `tiles` |
| `carpet` | 2, 3 | 0, 0 | 16×16 | `tiles` |
| `cracked` | 3, 0 | 0, 0 | 16×16 | `tiles` |
| `pedestal` | 3, 1 | 0, 0 | 16×16 | `tiles` |

Tiles 0-13 in order. Without `cracked` the wall gets drawn cracks; without `pedestal` the floor gets a pedestal in indices 1, 14 and 15. `tiles` is the overworld palette; `dungeon` and `sanctum` (optional) default to regrades of it. Optional extra palettes: `dungeon`, `sanctum`.

**`kart_sprites`** (Kart): grid 4×2 cells of 32×32 = **128×64**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `kart` | 0, 0 | 0, 0 | 32×32 | `team` |
| `kart_left` | 0, 1 | 0, 0 | 32×32 | `team` |
| `kart_right` | 0, 2 | 0, 0 | 32×32 | `team` |
| `kart_spin` | 0, 3 | 0, 0 | 32×32 | `team` |
| `kart_mid` | 1, 0 | 0, 0 | 16×16 | `team` |
| `kart_turn` | 1, 0 | 16, 0 | 16×16 | `team` |
| `kart_far` | 1, 1 | 0, 0 | 16×16 | `team` |
| `cube` | 1, 2 | 0, 0 | 16×16 | `items` |
| `orb` | 1, 3 | 0, 0 | 16×16 | `items` |

One drawing serves all four teams; only the palette changes. `team` is team 0 (the player); `team1`..`team3` (optional) default to the built-in colourways, which assume the index layout 1-3 dark to bronze, 4-6 livery, 7-8 brass, 11-12 and 15 exhaust glow. Optional extra palettes: `team1`, `team2`, `team3`.

**`kart_pylons`** (Kart): grid 2×1 cells of 32×32 = **64×32**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `pylon` | 0, 0 | 0, 0 | 32×32 | `pylons` |
| `buoy` | 0, 1 | 0, 0 | 16×16 | `pylons` |

Replaces the trackside trees (both 32 px slots and the 16 px tree).

**`fighter_sprites`** (Fighter): grid 4×2 cells of 48×48 = **192×96**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `stance` | 0, 0 | 0, 0 | 48×48 | `fighter` |
| `walk` | 0, 1 | 0, 0 | 48×48 | `fighter` |
| `crouch` | 0, 2 | 0, 0 | 48×48 | `fighter` |
| `jump` | 0, 3 | 0, 0 | 48×48 | `fighter` |
| `jab` | 1, 0 | 0, 0 | 48×48 | `fighter` |
| `roundhouse` | 1, 1 | 0, 0 | 48×48 | `fighter` |
| `cast` | 1, 2 | 0, 0 | 48×48 | `fighter` |
| `uppercut` | 1, 3 | 0, 0 | 48×48 | `fighter` |

Fighter faces right. One pose set serves the player and every rival; only the palette changes. `fighter` is the player's palette; `rival1`..`rival3` (optional) default to the built-in colourways, which assume the index layout 1 outline, 2 hair, 3-5 skin, 6-9 cloth, 10-12 trim, 13-15 glow. Optional extra palettes: `rival1`, `rival2`, `rival3`.

**`rpg_tiles`** (RPG): grid 5×2 cells of 16×16 = **80×32**; every role required; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `grass` | 0, 0 | 0, 0 | 16×16 | `grass_water` |
| `wall` | 0, 1 | 0, 0 | 16×16 | `wall_plaza` |
| `water` | 0, 2 | 0, 0 | 16×16 | `grass_water` |
| `fountain` | 0, 3 | 0, 0 | 16×16 | `fountain_bridge` |
| `chest_open` | 0, 4 | 0, 0 | 16×16 | `chest_portal` |
| `plaza` | 1, 0 | 0, 0 | 16×16 | `wall_plaza` |
| `chest` | 1, 1 | 0, 0 | 16×16 | `chest_portal` |
| `bridge` | 1, 2 | 0, 0 | 16×16 | `fountain_bridge` |
| `portal` | 1, 3 | 0, 0 | 16×16 | `chest_portal` |

Metatiles 0-8 are grass, wall, water, fountain, plaza, chest, bridge, portal, chest_open. Index 0 shows the backdrop colour.

**`rpg_overworld`** (RPG): grid 4×3 cells of 16×16 = **64×48** (a whole-grid sheet may stop after row 1, **64×32**); every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `hero_down` | 0, 0 | 0, 0 | 16×16 | `hero` |
| `hero_walk` | 0, 1 | 0, 0 | 16×16 | `hero` |
| `hero_up` | 0, 2 | 0, 0 | 16×16 | `hero` |
| `hero_side` | 0, 3 | 0, 0 | 16×16 | `hero` |
| `elder` | 1, 0 | 0, 0 | 16×16 | `ally` |
| `wisp` | 1, 1 | 0, 0 | 16×16 | `moth` |
| `sentinel` | 1, 2 | 0, 0 | 16×16 | `automaton` |
| `rune` | 1, 3 | 0, 0 | 16×16 | `rune` |
| `hero_side_walk` | 2, 0 | 0, 0 | 16×16 | `hero` |

hero_walk is the down walk. hero_side and hero_side_walk face right and are mirrored for left. Without hero_side_walk, the side walk uses hero_walk, as before 0.4.0.

**`rpg_battle_sprites`** (RPG): grid 4×2 cells of 64×64 = **256×128**; every role optional; indices 0-15.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `moth` | 0, 0 | 0, 0 | 32×32 | `moth` |
| `automaton` | 0, 1 | 0, 0 | 32×32 | `automaton` |
| `stalker` | 0, 2 | 0, 0 | 32×32 | `stalker` |
| `hero_battle` | 0, 3 | 0, 0 | 32×32 | `hero` |
| `boss_idle` | 1, 0 | 0, 0 | 64×64 | `boss` |
| `boss_attack` | 1, 1 | 0, 0 | 64×64 | `boss` |
| `hero2_battle` | 1, 2 | 0, 0 | 32×32 | `ally` |
| `boss_small` | 1, 2 | 32, 0 | 32×32 | `boss` |
| `slash` | 1, 3 | 0, 0 | 32×32 | `rune` |

32 px roles sit at their cell's top-left; boss_small (the overworld boss) sits right of hero2_battle. Grids here are written columns × rows (4×2 is four cells across, two down). Each sheet carries its own `palette`/`palettes`, but a group names one OBJ palette slot (hero 0, ally 1, rune 2, moth 4, automaton 5, stalker 6, boss 7) used by both sprite sheets: when both sheets draw roles of a group, its colours must be the same in both, or the build stops and asks you to name that palette once.

Enemy sprites are picked per enemy in `scene.rpg.rooms[].enemies[]` by `ow_tile`, `bt_tile` and `pal`, which take a sprite name or the raw number: `ow_tile` `"wisp"` (10) or `"sentinel"` (12); `bt_tile` `"moth"` (64), `"automaton"` (68) or `"stalker"` (72); `pal` `"moth"` (4), `"automaton"` (5) or `"stalker"` (6). The numbers are OBJ tile and palette indices. The boss always uses boss_small, boss_idle/boss_attack and palette 7.

#### Full-screen pictures

A picture sheet is one frame (any name, or `base`) of the size given, except
the title banner, which may be drawn in layers. Each 8×8 tile takes its palette
from its row band; a band's palette is named in `palettes`, or else is the
sheet's `palette`. Index 0 is transparent (the backdrop colour shows through).
Tiles are deduplicated as stated, and a picture over the kit's tile budget is
a build error that gives the count; the PNG route merges tiles instead.

| Key | Size | Palette bands (BG palette) | Tile budget |
| --- | --- | --- | --- |
| `art.title_banner` | 256×112 or 256×224 | per tile: the layer frame `banner1`..`banner7` it is drawn in (BG palettes 1-7); a one-frame sheet is all `banner1` | 256×112: 448 tiles, all stored. 256×224: 639 different tiles, mirrored ones counted once |
| `art.horizon`, `scene.kart.tracks[i].horizon` | 256×48, 128×48 (mirrored to 256) or 256×80 | `horizon` (4), all rows | 125 unique, H-flips shared |
| fighter `scene.fighter.stages[i].bg` | 256×224 | `top` rows 0-63 (2), `middle` 64-143 (3), `bottom` 144-223 (4) | 510 unique in all; each band stores its own, H-flips shared |
| `art.rpg_battle_bg` | 256×144 | `top` rows 0-47 (5), `middle` 48-95 (6), `bottom` 96-143 (7) | 254 unique; a tile repeated in the same band is stored once, no flips |
| shmup/rungun `art.sky`, `scene.rungun.stages[i].sky` | 256×96 | `sky_top` rows 0-55 (1), `sky_low` 56-95 (2) | none needed: 384 cells, deduplicated with flips |
| shmup/rungun `art.street`, `scene.rungun.stages[i].street` | 256×104 | `roof` rows 0-47 (3), `facade` 48-103 (4) | none needed: stored column by column |
| shmup/rungun `art.ground` | 256×40 | `ground` (5), all rows | none needed: stored with the street |

- **Banner layers.** Draw each 8×8 tile in exactly one of the frames
  `banner1`..`banner7`; every layer is 256×112 and holds index 0 wherever
  another layer owns the tile. A tile drawn in two layers is a build error
  naming its position. Palette 0 stays the HUD's when `scene.hud_frame` is on.
  `./cetras import-pixels banner.png --out art/<name>.pixels.json` on a
  256×112 indexed PNG with up to 15 colours gives a valid one-layer banner.
- **Horizon.** A 256×48 frame is the band below the HUD: its top 16 rows are
  doubled to fill the 32 rows behind the HUD, as on the PNG route. A 256×80
  frame is shown as drawn, HUD rows included. With only `art.horizon` set,
  tracks themed `canyon` and `starlight` show a regrade of `horizon`; a sheet
  palette named `canyon` or `starlight` replaces that regrade. With per-track
  horizons every track uses its own sheet's `horizon` palette.
- **Fighter stage** fills map rows 0-27. **RPG battle backdrop** fills map
  rows 4-21 under the top HUD.
- **Shmup and rungun backdrops** (`tools/street_art.py`). A sheet is exact
  only when it names the backdrop's palettes (`sky_top` and `sky_low`;
  `roof` and `facade`; `ground`); naming some but not all is an error. One
  that names none, like the starters' `grid`, `hall` and `deck`, is a
  picture, drawn and re-quantized as before (§1). The sky's last 8 rows
  repeat down to the street, and the kit mirrors it for the second screen.
  Index 0 in the street shows the sky; the ground is drawn below it on every
  screen. `art.street_repeat: mirror` flips every second page and a page's
  `shift` scrolls the street (not the ground), as on the PNG route.
  `facade_tint` and a stage's `tint` still tint the colours. Errors: the
  PNG-only fields `sky_crop`, `street_crop`, `street_bands`, `street_inset`
  and `street_repeat: panorama` beside an exact sheet, and page `scenery`,
  `setback` or `art.platform` over an exact street (scenery over an exact
  ground), which are blended in RGB.

**`hud_portrait`** (Every kit with `hud_frame`): grid 3×2 cells of 8×8 = **24×16**; every role optional; indices 0-3.

| Role | Cell (row, col) | Offset in cell | Size | Palette group |
| --- | --- | --- | --- | --- |
| `portrait` | 0, 0 | 0, 0 | 16×16 | `hud` |
| `badge` | 0, 2 | 0, 0 | 8×8 | `hud` |

2bpp: indices 1-3 take the HUD style's three tones (dark, mid, bright) and 0 is transparent; the sheet's own palette is only for previews. A role left out keeps the kit's emblem.


## 1. What every kit game needs

A kit game validates against its kit's schema, `./cetras schema scene --kit
<genre>` (`kit_schema` in `tools/contract.py`). That is the scene schema less
the fields the kit does not read, listed in `KIT_UNUSED` and `KIT_OPTIONAL`.
Naming one of them fails validation (code `schema.forbidden` for the fields no
kit reads) and says what to use instead. `./cetras migrate --project DIR --apply` removes them from an older
project. The generic scene runtime keeps the full scene schema.

| Input | What happens |
| --- | --- |
| `sky`, `street`, `ground` | Required. `compile_art` always loads all three and runs them through the shared backdrop pipeline (`tools/art.py:1516`, `:1542`, `:1575`). A missing file stops the build at `tools/art.py:1475`. Shmup and rungun show the result. Platformer reads `sky` again as a PNG (§4.6). Topdown, kart, fighter and rpg throw the result away (they replace the `sky`/`street` blobs). The showcase games for those kits point the three keys at the starter sheets `grid`, `hall` and `deck` (`.pixels.json`). |
| `objects` | Not allowed. Only the generic scene runtime reads it (`tools/art.py:2454`). |
| `animation` | Required. The `p1`/`p2` atlases are loaded (`tools/art.py:1818`, via `tools/motion.py:273`), so the files they name must exist. Their pose blobs are placed in every kit ROM, although no kit source reads them. `animation.win_ticks` sets `WIN_TICKS`: rungun, topdown, fighter, platformer and rpg hold the clear screen for `2 * win_ticks` updates. |
| `palettes.p1/p2` | Required with `animation`. Written into OBJ palettes 0 and 1, then overwritten by every kit's own sprite palettes. |
| `movement`, `scene.camera_lead`, `scene.camera`, `scene.hearts`, `scene.rules` | Not allowed. Kits run their own physics, camera, lives and damage. Use the kit settings under `scene.<genre>` (`jump`, `run_speed`, `walk_speed`, `hearts`) where the kit has them. |
| `district` | Optional. Shown on the HUD while `scene.hud_frame` is off, and under a one-word title on a title screen without `art.title_banner`. Not allowed otherwise. |
| `sections` | Required by shmup, which draws one backdrop panel per page. Optional for the other kits, which build their levels from `scene.<genre>` and show the first page's name only while `scene.hud_frame` is off. With the frame on it is not allowed. Without it, the build assumes one empty page per 256 pixels of `distance`. |
| `scene.entities` | Required. `scene.objective.collect` counts them, and `scene.objective.require` names them. |

### The shared backdrop pipeline (shown by shmup and rungun)

- **Sky:** resized to 256×104, ignoring the aspect ratio (`tools/art.py:1516`). Rows 0-55 become BG palette 1 and rows 56-95 become palette 2. Each palette has 15 colours, chosen by median cut (`indexed`, `tools/art.py:47`). Rows 96-103 are dropped. Pixels with alpha < 110 are transparent.
- **Street:** pixels with R>200, G<65 and B>200 become transparent (`tools/art.py:1542`). The image is then resized to 256×104.
- **Ground:** resized to 256×40 and placed under the street, giving one 256×144 panel per `sections.pages` entry.
- **Panel palettes:** rows 0-47 use palette 3, rows 48-103 palette 4 and rows 104-143 palette 5. Each palette has 15 colours shared across all pages.
- A band with no visible pixels stops the build ("art contains no visible pixels", `tools/art.py:52`).
- In shmup and rungun games a `.pixels.json` that names the backdrop's palettes is packed exactly (§0.1). Any other `.pixels.json` for these three keys (§2.4) is still resized and re-quantized.

## 2. Shared parts

### 2.1 `art.title_banner` (optional)

- Converter: `marquee.banner` (`tools/marquee.py`), called from `compile_art`. `<name>.pixels.json` is packed exactly (§0.1, full-screen pictures); otherwise the PNG route below.
- **PNG route.** A PNG of exactly **256×224** fills the title screen and keeps its size. Any other size is resized to **256×112**, the top half, with LANCZOS, ignoring the aspect ratio (`banner_indexed` in `tools/marquee.py`). There is no transparency.
- 256×112 is 448 tiles of 8×8, all stored. 256×224 is 896 cells, but video memory holds 639 different tiles: `share_tiles` merges the most alike ones first, mirrored or not, so leave flat, calm areas in the painting. Each tile is assigned to one of **7 palettes of 15 colours** by rounds of median-cut refinement, so the banner has at most 105 colours. Palette 0 is replaced by the HUD palette when `scene.hud_frame` is on (`tools/art.py:2964`).
- **Missing key:** the kit builds a plain title (every kit checks `#ifdef BANNER_SIZE`, e.g. `kits/platformer/platformer.c:1060`). **Key present but neither file there:** the build stops and names both files.
- **Exact pixels:** use `<name>.pixels.json` (§0.1). `./cetras art quantize --key title_banner` writes the PNG route's result as layers to start from.

### 2.2 `scene.hud_frame` and `scene.hud_style`

- There is no `hud_theme` key. The theme is set by **`scene.hud_style`**, whose allowed values are listed at `tools/contract.py:393`: `classic` (the default), `clockwork_duel`, `crystal_cavern`, `diesel_cockpit`, `desert_tablet`, `steel_tactical`, `brass_sonar` and `celestial_grimoire`.
- `hud_frame: true` builds the framed 2bpp BG3 HUD sheet (`_ornate_hud_sheet`, `tools/art.py:320`). The style sets two things. First, BG colours 0-15: 4 palettes of 4 colours (`tools/hud_themes.py:20`, applied at `tools/art.py:1463`). Second, the bezel, divider, gauge and font tiles (`tools/hud_themes.py:95`).
- The style's tiles and colours are built in (`tools/hud_themes.py`). A game draws its own frame pieces, font and HUD colours with `art.ui_frame` and `art.ui_font`, and lays out its title and clear screens with `scene.menu` (§2.6). The theme does not touch the portrait tiles (6-9 and 16).
- **Unconfirmed:** how a kit looks with `hud_frame: false`. No kit tests the flag, and every showcase game sets it. `AGENTS.md` requires it for showcase games.

### 2.3 `art.hud_portrait` (optional)

- Converter: `tools/art.py:614-639`. The path is looked up at `tools/art.py:697-701`. **PNG only.**
- The image is converted to **greyscale**, so its colours are discarded.
- Pixels with brightness ≤ 32 count as border. The image is cropped to the bounding box of the brighter pixels plus a pad of at least 4 px.
- It is then resized with LANCZOS twice: to **16×16** for HUD tiles 6-9, and to **8×8** for the dialogue badge, tile 16.
- Brightness is stretched between the 12th and 94th percentiles. The result is split into **3 tones** (BG3 indices 1, 2 and 3; index 0 is never used). The colours come from the HUD palette.
- **Missing key or file:** a built-in emblem is used without a warning. The shmup keeps its brass mini-submarine; every other kit now gets a neutral crest (a diamond with a star) and a diamond badge. Before, every kit passed `is_shmup=True` and showed the submarine. No showcase game shows the fallback: all non-shmup showcases have a portrait, and `sunken-crown` is the shmup.
- **Exact pixels:** use `<name>.pixels.json` (§0.1, `hud_portrait`): a 16×16 `portrait` and an 8×8 `badge` in indices 0-3, which land in tiles 6-9 and 16 as drawn. On the PNG route, draw it at 16×16 in exactly three greys (0, 128, 255) with at least about 12% black and 6% white, and keep some non-black pixel within 4 px of every edge; the badge is then always a downscale.

### 2.4 `./cetras import-pixels` and `.pixels.json`

- `./cetras import-pixels sheet.png --out art/<key>.pixels.json [--frame WxH] [--names ...]` (`tools/cli.py:498`, `tools/pixels.py:67`) keeps an indexed PNG's palette and pixels exactly.
- Palette index 0 is transparent and indices 1-15 become the ramp. An RGBA PNG with ≤ 15 opaque colours also works. Frames are at most 256×224 and are named `frame0`, `frame1` … unless you pass `--names`.

Which build paths read `.pixels.json`:

| Reader | Kits affected | Pixels exact? |
| --- | --- | --- |
| `image()` in `compile_art` (`tools/art.py:1468`): `sky`, `street`, `ground` and rungun stage `sky`/`street`, unless the sheet is an exact backdrop (next rows) | All (only shown by shmup and rungun) | No: resized and re-quantized. The sheet **must have a frame named `base`** (`Sheet.rgba("base")`), so pass `--names base`. If both `<key>.png` and `<key>.pixels.json` exist, the build fails as ambiguous. |
| `tools/motion.py:273` (`animation` atlases) | All, but kits don't draw them | n/a |
| `art.objects` (`tools/art.py:2441`) | None: generic scene runtime only | Yes |
| Kit sprite, tile and portrait keys, and the platformer `sky` (§0) | platformer, topdown, kart, fighter, rpg, all `hud_frame` kits | **Yes**: packed exactly |
| `title_banner`, `horizon`, fighter stage `bg`, `rpg_battle_bg` (§0.1) | every kit with a banner; kart; fighter; rpg | **Yes**: packed exactly |
| `sky`, `street`, `ground` and rungun stage `sky`/`street` sheets that name the backdrop's palettes (§0.1) | shmup, rungun | **Yes**: packed exactly |

The shmup and rungun sprite packs use their own exact JSON format (§4.1). The C kits read only compiled blobs.

To use pixel-editor art in a kit: draw an indexed PNG on the kit's grid (§0.1) and run `./cetras import-pixels` on it. For several palettes, add a `palettes` list to the written sheet.

### 2.5 How sprite sheets are cut (platformer, topdown, kart, fighter, rpg)

All five modules copy the same cell extractor (`platformer_art.py:46`, `topdown_art.py:801`, `kart_art.py:1183`, `fighter_art.py:46`, `rpg_art.py:38`):

1. The sheet is split into rows × cols by integer division of its size. Cell size is whatever the sheet size implies.
2. A margin of `max(2, cell_width // 40)` px is cut off every side of the cell (`// 44` in rpg).
3. The cell is cropped to the bounding box of its non-transparent pixels. An empty cell gives a blank sprite. (A palette group whose cells were all empty used to crash quantization; it now gets a placeholder palette.)
4. The box is scaled **up or down** to fit `target − 2·pad`, keeping its aspect ratio. LANCZOS runs on premultiplied alpha. Pixels with alpha ≥ 104 are kept (108 in kart).
5. The result is centred horizontally. It is either bottom-aligned (leaving `pad` px below) or centred vertically.

Each frame is re-centred on its own bounding box. Frames with different box widths will jitter.

**Colour keying.** `#FF00FF` is always safe. The modules key different colours:

| Module | Becomes transparent | Not transparent, but changed |
| --- | --- | --- |
| platformer, fighter (`platformer_art.py:30`, `fighter_art.py:30`) | (R>135, B>135, G<125, R−G>55, B−G>55) or (R>115, B>115, G<130, R+B−2G>95) | Where R−G>30, B−G>26 and B>72, the pixel is **replaced with near-black (16,16,24)** |
| topdown, kart (`topdown_art.py:784`, `kart_art.py:1166`) | (R>155, B>155, G<115, R−G>70, B−G>70) or (R>140, B>140, G<120, R+B−2G>125) | Where R−G>55, B−G>55, R>110 and B>110, each channel is capped at half the luminance |
| rpg (`rpg_art.py:22`) | (R>150, B>150, G<118, R−G>65, B−G>65) or (R>135, B>135, G<125, R+B−2G>120) | Where R−G>52, B−G>52, R>105 and B>105, each channel is capped at half the luminance |

So you cannot use magentas, purples, violets or many pinks in sprites on the PNG route. Through the platformer key, (128,64,160) becomes transparent, (100,40,140) and lavender (180,140,220) become near-black, and (90,60,110) survives. This stays on the PNG route because changing it would alter the showcase games' assets. **The exact route never keys or recolours**: a purple index stays purple.

**Quantization** (`_quantize_rgba_group`, e.g. `platformer_art.py:79`): all cells in a group share one 15-colour palette. It holds a fixed near-black outline colour, then `14 − extras` median-cut colours, then any fixed extra colours, all rounded to 5 bits per channel. Each pixel goes to the nearest colour by weighted distance (3R² + 6G² + 2B²). Index 0 is transparent.

**Getting exact pixels through a sprite cell.** All five rules below must hold:

1. The cell is at least `fit + 2·margin` px in both directions. For example, a 30×30 fit needs cells ≥ 34 px, because the margin is 2 px for cells under 80 px.
2. The art's bounding box has **one side exactly equal to the fit size** and the other side no larger. Then the scale is 1, and Pillow's same-size resize is a plain copy.
3. The art has no semi-transparent pixels.
4. Colours are multiples of 8, with no more of them than the group has free palette slots.
5. No colour falls in the key or "changed" ranges above.

I checked this with a synthetic platformer sheet. With 40×40 cells and art boxes of 30, 28, 14 and 32 px, `build_platformer_sprites` reproduced every pixel at 5-bit precision. The same art drawn in 32×32 cells matched only 9% of pixels: the 2 px margin shrinks the box, and the art is then scaled back up.

### 2.6 Menus: `art.ui_frame`, `art.ui_font` and `scene.menu`

With `scene.hud_frame: true`, the HUD, the title menu and the clear screen are drawn on **BG3** in Mode 1: one **2bpp** sheet of **128 tiles** (8×8) and four **4-colour palettes**, BG3 palettes 0-3 = CGRAM 0-15 (`tools/ui_art.py`). Colour 0 of each palette is transparent; colour 0 of palette 0 is also the screen's backdrop. CGRAM 16-31 belongs to BG1/BG2 palette 1, so a menu has these four palettes and no more. The title banner never uses palette 0 (§2.1), so changing these colours does not change the banner.

By default the tiles and colours come from `scene.hud_style` (§2.2). Two exact sheets replace them, piece by piece; any piece a sheet leaves out keeps the style's tile. Without either key, the build is byte-for-byte what it was.

**`art.ui_frame`** (`ui_frame` layout, **64×16**: 8×2 cells of 8×8, indices **0-3**; index 0 is transparent and 1-3 are the three colours of the palette the map cell uses):

| Row | Cells, left to right |
| --- | --- |
| 0 | `corner` · `beam` · `pillar` · `joint` · `ribbon` · `jewel` · `dash` · `bullet` |
| 1 | `plaque_corner` · `plaque_edge` · `plaque_side` · `fill` · `cell_empty` · `cell_lit` · `socket` · `pip_socket` |

| Piece | Tile | Palette it is drawn in | Where |
| --- | --- | --- | --- |
| `corner` | 1 | accent | corners of the HUD bars, header plaque and PRESS START bar; draw it as the top-left corner, the map flips it for the others |
| `beam` | 2 | accent | top edge of a HUD bar or header (V-flipped for the bottom edge) |
| `pillar` | 3 | accent | left side of a bar (H-flipped on the right) and the dividers between HUD cells |
| `joint` | 4 | accent | where a divider meets the top edge (V-flipped at the bottom) |
| `ribbon` | 5 | text | top edge of the PRESS START bar and of the minimal clear strip (V-flipped for the bottom) |
| `socket` | 10 | recess | empty heart socket behind the sprite hearts |
| `pip_socket` | 14 | recess | goal pip socket |
| `jewel` | 15 | highlight | corner jewels in menu boxes; right end of the PRESS START bar |
| `dash` | 17 | text | `-` on a panel line (left out: built from the font's `-` on `fill`) |
| `cell_empty`, `cell_lit` | 18, 19 | recess, highlight | gauge cells |
| `plaque_corner` | 41 | accent | menu box corner (top-left; flipped for the others) |
| `plaque_edge` | 42 | accent | menu box top edge (V-flipped for the bottom) |
| `plaque_side` | 43 | accent | menu box left side (H-flipped for the right) |
| `bullet` | 44 | accent | `.` on a panel line |
| `fill` | 127 | text | the background of every panel line and box |

Palettes: `text` (BG3 palette 0), `accent` (1), `highlight` (2), `recess` (3) and the optional `backdrop`. In `.pixels.json` each palette lists 15 colours; **only the first three are used** (indices 1-3). A palette the sheet names replaces that BG3 palette for the whole HUD; one it leaves out (the sheet's default `palette` included) keeps the style's. `backdrop` sets the screen's backdrop colour from its first colour. Panel letters are the font's tones 2 and 3 drawn over `fill`, so keep colour 1 the same in every palette, or a gold (accent) line shows a different background from a text line.

Tiles 6-9 and 16 stay the portrait (§2.3). Tiles 11-13 (gear icons), 20-30 (each style's genre pieces: item slots, fighter and kart gauges, platformer towers) and 47 (`/`) stay the style's; pick the `hud_style` whose genre pieces you want.

**`art.ui_font`** (`ui_font` layout, **104×24**: 13×3 cells of 8×8, indices **0-3**): `a` … `z`, `d0` … `d9`, `dash`, `dot`, 13 to a row in that order. Index 1 is the shadow or outline, 2 and 3 the letter's tones; the map's palette picks the colours, so the sheet's own palette only colours previews. Glyphs land at their ASCII codes (tile 65 is `A`, 48 is `0`, 45 `-`, 46 `.`), because kits and the art tool write ASCII codes into BG3; the opaque panel letters (tiles 91-126, `A-Z 0-9 space`) are rebuilt from them on `fill`. Characters the font does not hold (`/`, punctuation) keep the style's glyph.

Both sheets may be one whole-grid frame (empty cells are left out) or one frame per piece, named as above (§0). A transparent cell in a whole-grid frame counts as left out; to blank a piece, give it as its own frame. On the **PNG route** the image is the layout's size or a whole multiple of it (scaled down by sampling); transparent or magenta pixels become 0, dark 1, mid 2, bright 3; the colours stay the style's. `./cetras art quantize --key ui_frame` (or `ui_font`) writes the sheet to edit. Errors name the sheet: index above 3, a wrong frame size, an unknown palette name, a pixel outside every cell, or either key without `scene.hud_frame`.

**Generated explorations (optional).** `./cetras art ui_menu --project P --direction "…"` asks the image model for a full-screen title-menu mock-up; `ui_clear` does the same for the clear screen, and `ui_frame` and `ui_font` ask for frame-piece and font study sheets. Each request sends the game's title banner as a reference image and states the BG3 limits in the prompt. The result is saved beside its `.prompt.json` (prompt, model, references) and changes nothing in `game.json`: it is something to redraw from, not an art input. Draw the exact `ui_frame`/`ui_font` sheets from it (or run `art quantize` on a cleaned-up copy), and record the exploration's prompt, model and date in the game's ART.md.

**`scene.menu`** (needs `scene.hud_frame`; left out, every kit keeps its layout). Screen positions are in tiles: 32 columns × 28 rows.

`scene.menu.title` lays out the title menu. Use `items`: a title should get the player where they want to go, not explain the buttons.

```json
"menu": {"title": {"items": [{"action": "start"}, {"action": "coop"}, {"action": "continue"}]}}
```

| Field | Values | Default |
| --- | --- | --- |
| `items` | 1 to 3 choices, top to bottom, each `{"action", "label"}`. `start`: a new game. `coop`: a new game with player 2 in (the rival in a fighter). `continue`: the save; it needs `scene.saves` | labels `1 PLAYER`, `2 PLAYERS`, `CONTINUE` |
| `layout` | `frameless` (letters straight over the picture) or `panel` (a framed box, for a busy background) | `frameless` |
| `cursor` | the `ui_frame` piece beside the choice, `jewel` or `bullet` (frameless menus cut away the `fill` colour around it), or one of the game's own sprites: `{"tiles", "size", "palette", "flip", "dx", "dy"}`. `tiles` are the first tiles of 1 to 4 animation frames in the sprite sheet, `size` one of the kit's two sprite sizes. It bobs and moves with the choice | `jewel` |
| `letters` | `small` (the 8×8 `ui_font`) or bold letters 16 pixels high, shaded and outlined: `block`, `stencil`, `serif`, `italic`, `round`. Frameless only | `small` |
| `colors` | the title's own menu colours, over a banner: `idle` and `lit` (outline, lower tone, upper tone) and `glow`, which `lit` pulses toward | the HUD's palettes |
| `selected` | the palette of the choice under the cursor, `accent` or `text`; the others use the other one. Pick the brighter | `accent` |
| `position`, `x`, `y`, `width`, `height` | as below | sized to the words, centred in rows 14-27 |

Up, Down and Select move the cursor; Start, A or B chooses. Without a save CONTINUE is hidden (greyed in a `panel`); with one the cursor starts on it. The menu works without a title banner too: the build then writes the game's `title` on row 5. Games that use it: all seven showcase games and the starters. To drive it from your own C, see `core/README.md`, "Title menu".

**Give it the game's personality.** Few words should not mean an empty screen. Paint the title over the whole screen (a 256×224 `title_banner`, §2.1), leave a calm spot in the painting for the choices (`x`, `y`), and pick letters, colours and a sprite cursor that belong to that game. The seven showcase games do this; `tools/title_screens.py` makes their pictures from larger paintings.

Without `items` the title is a list of text lines and a PRESS START prompt over `art.title_banner` (it needs a banner; the banner fills rows 0-13):

| Field | Values | Default |
| --- | --- | --- |
| `layout` | `panel` (a framed box) or `frameless` (shadowed letters straight over the picture) | `panel` |
| `position` | `bottom`, `top`, `centre`, `left`, `right` (left and right are centred vertically) | `bottom` |
| `x`, `y` | box column and row, overriding `position` | |
| `width`, `height` | box size, frame included | 28 × 12 |
| `align` | `centre` or `left` | `centre` |
| `start_bar` | `true` moves the prompt into a bar on rows 25-27; the box then ends by row 24 | `false` |
| `lines` | up to 8 lines replacing the kit's (start, saves, controls, tagline); the first is drawn in `accent`, the rest in `text` | the kit's |
| `prompt` | the prompt line | `PRESS START TO BEGIN` |

Lines are spread with a blank row between them when the box is tall enough, otherwise packed. A panel holds `width - 2` characters per line and `height - 2` lines (frameless: `width` and `height`). The kit's own lines are long: `START  SOLO     P2  CO-OP` is 25 characters and `X START  RESUME SAVED GAME` 26, so a narrow box needs `lines`. Write lines that say what the kit does: START begins, X START resumes a save (`scene.saves`), P2 START joins co-op. The default layout is `bottom`, 28×12, at column 2, row 15.

`scene.menu.clear` lays out the clear (victory) screen:

| `layout` | What it draws |
| --- | --- |
| `panel` (default) | header plaque with the portrait (rows 0-3), the boxed results (rows 4-13) and the PRESS START TO REPLAY bar (rows 25-27) |
| `full` | full-width header: `clear_title` on row 1 and `clear_label - clear_subtitle` on row 2 (30 characters each); then, over the stage art, `clear_banner` letter-spaced on row 7 (plain if it would pass 30 cells), the result on row 9 and the grade on row 11; the bar (`start_bar`, default `true`) |
| `minimal` | one strip on rows 7-11 (ribbons on 7 and 11, `clear_banner` on 8, `result - GRADE` on 10, 32 characters); no bar unless `start_bar: true` |

Kits show the perfect (grade S) screen by copying rows **7-11** of it over the clear map, so everything that differs between grade A and S must stay on rows 7-11; the build checks this. The top-down room and the RPG map cover rows 4-23 only, so their non-panel clear screens seal rows 24-27 (and rows 0-3 in `minimal`) with `fill`. The kart kit shows the last view of the track below rows 7-11 when the layout is `minimal` or `full` (Mode 7 from line 96, down to the PRESS START bar when there is one); `panel` keeps the plain backdrop there, because Mode 7 has no BG3 to draw the box on.

There is no room for double-size letters: about fourteen BG3 tiles are free (31, 33-40, 59-64), not enough for a 2×2 alphabet. `full` letter-spaces its banner instead. HUD layouts are each kit's own (§4) and take the frame and font from these sheets.

**Worked example** (`tests/fixtures/ui-menu`, drawn by `make_sheets.py` there; `tests/test_ui_menu.py` builds it into the top-down starter):

```json
"art": {"title_banner": "title", "ui_frame": "ui_frame", "ui_font": "ui_font"},
"scene": {
  "hud_frame": true,
  "menu": {
    "title": {"width": 30, "height": 9, "align": "left", "start_bar": true},
    "clear": {"layout": "full"}
  }
}
```

`ui_frame.pixels.json` names all four palettes with colour 1 a shared plum (`281040`), so text, gold and highlight lines sit on one background; its `dash` is left out and built from the font. `ui_font.pixels.json` is bold, two-tone letters with an outline in index 1, which also reads over the banner in a `frameless` title.

## 3. Missing-file behaviour at a glance

| Key | Missing key | Key set but file missing |
| --- | --- | --- |
| `sky`, `street`, `ground` | Schema error | Build error |
| `title_banner` | Plain title | Build error |
| `hud_portrait` | Emblem: submarine (shmup) or crest (other kits) | Same emblem (silent) |
| `ui_frame`, `ui_font` | The `hud_style`'s tiles and colours | Build error |
| `shmup_pack`, `rungun_pack` | `KeyError` | Build error. A pack palette that is not 15 `rrggbb` colours is a build error naming it. |
| Every other kit key in §4, and per-stage `bg`/`horizon` | Procedural art (silent) | Procedural art (silent). Looked for as `<name>.pixels.json`, then `<name>.png`. |

I found no warning printed for any silent fallback.

## 4. Per genre

This section describes the high-colour PNG route and what each kit builds around your art. For the exact `.pixels.json` formats see §0.1; the "Exact pixels" notes below are about getting exact results through the PNG route.

### 4.1 Shmup (`scene.shmup`, `art.shmup_pack`, required)

- **Format:** a JSON file `<shmup_pack>.json` (`tools/art.py:1880-2048`) with:
  - `palettes`: name → 15 `"rrggbb"` strings
  - `sprites`: name → rows of hex digits. Each character is one pixel and a palette index. `.` and `0` are transparent.
- **No resizing or quantizing:** pixels are exact; colours are truncated to 5 bits.
- **Backgrounds:** `sky`, `street` and `ground` (§1), from PNGs or exact sheets (§0.1). Per-stage `tint` is applied on top.

**Palettes** (names are alternatives): `p1`→OBJ 0, `p2`→1, `weapon`→2, `enemy0`|`bio`→3, `enemy1`|`mech`→6, `fx`→7 (`tools/art.py:1892-1897`). OBJ palettes 4 and 5 hold the engine's icon colours: palette 4 draws the HUD hearts (§0). The kit picks the palette for each sprite (e.g. `kits/shmup/shmup.c:1314`, `:1329`).

**Sprites:**

| Slot | Key (alternatives) | Size |
| --- | --- | --- |
| 0, 1 | `hero0`\|`sub0`, `hero1`\|`sub1` | 32×32 |
| 2 | `wave` | 32×32 |
| 3-5 | `exp0`, `exp1`, `exp2` | 32×32 |
| 6, 7 | `enemy0`\|`weaver`\|`jelly`, `enemy1`\|`striker`\|`nautilus` | 32×32 |
| 8, 9 | `powerup`\|`pod`, `relic`\|`crown` | 32×32 |
| 10-21 | `boss1`\|`boss_spread` (required); `boss2`\|`boss_swoop` and `boss3`\|`boss_barrage` (fall back to boss1) | 64×64 |
| 22 | `shot16`\|`torp16`, `twin16` (8 rows × 16); `orb16` (16×16); `orb8` and `spread8`\|`podshot` (8×8) | |
| 23-25 | `turret`\|`mine`, `diver`\|`dart`, `block`\|`reef` (optional) | 32×32 |

**Always procedural:** six 8×8 FX tiles in slot 22: bubble, depth charge, homing torpedo, warning badge, wake and muzzle flash (`tools/art.py:1928-1993`). Slots 23-25 are also procedural when their keys are absent.

There is no PNG-to-pack converter in the repo. `sunken-crown` uses `shmup_sprites.json`.

### 4.2 Run-and-gun (`scene.rungun`, `art.rungun_pack`, required)

**Pack:** same JSON format as the shmup pack, but every name is fixed and required (`tools/art.py:2101-2135`): palettes `p1`, `p2`, `weapon`, `enemy0`, `enemy1`, `fx`; 32×32 sprites `hero0`-`hero2`, `exp0`-`exp2`, `trooper`, `grenadier`, `sniper`, `tankette`, `crate`, `pickup`, `slash`; 64×64 `boss1` (`boss2`/`boss3` fall back to it); and `shot16`, `twin16`, `orb16`, `orb8`, `spread8`.

Nothing in the pack is procedural. `iron-front/art/units_nb3.png` and `bosses_nb3.png` are not read by any build code. Only `rungun_nb3.json` is used.

**Per-stage backgrounds:** `scene.rungun.stages[i].sky` and `.street` (optional; they default to `art.sky`/`art.street`). An exact sheet (§0.1) is drawn as it is; the PNG route:

- **Sky:** flat rows at the top (row standard deviation ≤ 6), up to half the height, are **cropped off** (`tools/art.py:2177`). The sky is then resized to 256×104. A deliberate flat band at the top of a hand-drawn sky gets stretched away.
- **Street:** resized to 256×104 with **no magenta key** (`tools/art.py:2194`), unlike `art.street`. Transparency must come from the alpha channel.
- Each stage gets a default tint of `182238` at 28% unless it sets `tint`.

### 4.3 Top-down (`scene.topdown`)

**Keys:** `art.topdown_tiles` and `art.topdown_sprites`. Both are optional PNGs; when missing, the procedural tiles and sprites are used silently (`tools/art.py:2233`, `:2244`).

**Layout depends on the aspect ratio** (`topdown_art.py:878`, `:1043`): width/height > 1.55 means a 4×2 grid, anything else a 4×3 grid (4 columns).

**Tiles (`build_bg_tiles_nb3`, `topdown_art.py:873`):**

- **Contrast is boosted ×1.16 first, so exact colours are impossible.**
- Tiles are opaque, with no key.
- Each cell loses a border, then is resized to 16×16. In the 4×3 grid the border is `max(1, w//64)` px (floor: w/6). In the 4×2 grid it is `max(1, w//48)` (floor `w//8`, alt floor `w//16`).
- All tiles share one palette: 12 median-cut colours plus 3 fixed ones. From it, three room themes are built: `overworld` (unchanged), `dungeon` and `sanctum` (regraded, `topdown_art.py:997`).

| 4×3 grid | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | 0 floor | 1 wall | 2 water | 3 bush/pot |
| row 1 | 4 switch off | 5 switch on | 6 locked door | 7 gate |
| row 2 | 8 chest closed | 9 chest open | 10 brazier | 11 carpet floor |

In the 4×3 grid, cells 3, 4, 5, 8, 9 and 10 get their 1 px edge replaced by the floor tile's edge.

The 4×2 grid is: row 0 floor, wall, water, urns; row 1 alt floor (11), chest, switch on (5), cracked wall (12). In that layout, switch off, door, gate, open chest and brazier are derived procedurally (`topdown_art.py:880-937`).

Always procedural tiles: 13, the elder pedestal (`:988`), and in the 4×3 grid 12, the cracked wall (drawn over the wall).

**Sprites (`topdown_art.py:1026`):** keyed with the topdown key, cells centred.

| 4×3 grid | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | hero down 16 | hero up 16 | hero right 16 | slime 16 (pad 1) |
| row 1 | knight 16 | archer 16 | boomerang 16 + 8×8 icon | key 16 + 8×8 icon |
| row 2 | boss 32 | relic 16 | sword, vertical, 16 + 8×8 icon | heart 8×8 |

In the 4×2 grid, row 0 is hero down, up and right (col 3 unused), and row 1 is slime, knight, archer and boss 32.

- **Facing:** draw the hero facing right. The kit mirrors that frame for left (`kits/topdown/topdown.c:989`). The sword cell points up. The kit rotates it 90° for horizontal swings and flips it for down.
- **Second frames:** generated, not drawn: a 1 px bob for walk frames (`_walk_bob`), a shift for the slime, a rotation for the boomerang.
- **Palettes:** 15 colours each. The hero has one, with P2 a regrade of P1. The knight's includes 2 fixed colours (4×3 grid) or 3 (4×2), and the slime's 3. Items (4×3 grid only), archer and boss each get their own.
- **Always procedural:** the 16×16 explosion, the 8×8 rupee, arrow, fireball and spark, and hit-flash palette 7. In the 4×2 grid, also every item (boomerang, key, relic, sword, icons, heart) and its palette. **Unconfirmed:** these sprites are drawn with fixed indices but displayed with your quantized palettes. Their colours may look wrong; I didn't view them.
- **Exact pixels:** shapes can be 1:1 under §2.5 (16 px fits, cells ≥ 36 px to also fit the 32 px boss). The 8×8 icons are always downscales of the same cells.

### 4.4 Kart (`scene.kart`)

**Keys** (all optional; each `.pixels.json` or `.png`): `art.kart_sprites`; `art.kart_pylons`, read **only if** `kart_sprites` is present; `art.horizon`; and per track `scene.kart.tracks[i].horizon`.

The Mode 7 track surface, its palettes and the minimaps are **always procedural** (`kart_art.py:268`, `THEMES`).

**Horizon (`horizon_indexed` and `pack_horizon` in `kart_art.py`):** `.pixels.json` is packed exactly (§0.1). The PNG route:

- Resized to **128×48** (aspect ignored), mirrored to 256×48, then reduced to 15 colours.
- Its top 16 rows are also stretched 2× to fill the 32 rows behind the HUD.
- At most 125 unique tiles. Extra tiles are silently replaced by their left neighbour (on the exact route, a build error).
- **Colours with only `art.horizon` set:** the colours are regraded for track themes `meadow`, `canyon` and `starlight`. For the other themes (`cloud_arch`, `rust_mesa`, `aether_peak`), see §5.
- **Colours when any track sets its own `horizon`:** every track uses its image's own colours (`scene_kart.py:34-57`).
- **Exact pixels:** use `<name>.pixels.json` (§0.1); `./cetras art quantize --key horizon` writes one per horizon.

**Kart sheet (2×4 grid, `kart_art.py:1285`):**

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | kart straight 32 | bank left 32 (also used as the 16 px turning kart) | bank right 32 | spin 32 |
| row 1 | mid-distance kart 16 | far kart 12 (16, pad 2) | item cube 16 | EMP orb 16 (replaces the shell icons) |

- Pose names come from the code comment at `kart_art.py:1291`. The karts are bottom-aligned; the cube and orb are centred.
- Draw `bank left` leaning into a left turn (left wing down, nose left) and `bank right` into a right turn. The kit mirrors its lean sprites in OAM for left turns, so the build stores `bank left` (and the 16 px turning kart taken from it) mirrored: steering left shows the drawing as painted, steering right its mirror, and drifting right shows `bank right`.
- **Kart colours are thrown away.** Each pixel is classified into a fixed team-palette index (`kart_art.py:1216`):

  | Pixel | Index |
  | --- | --- |
  | Cyan (B>R+24, G>R+18, B>110) | exhaust: 11, 12 or 15 |
  | Red (R−G>30, R−B>30, R>70) | livery: 4, 5 or 6 |
  | Anything else | by luminance: <34→1, <72→2, <122→3, <178→8, <224→7, else 15 |

  The same art is drawn in four fixed team colourways: crimson, cobalt, emerald and gold.
- The cube and orb share one quantized palette (14 colours plus near-black).

**Pylons (1×2 grid):** a 32 px pylon and a 16 px buoy. They replace both 32 px tree slots and the 16 px tree, with their own quantized palette.

**Always procedural:** flame, trophy, nitro, dust and star (and the trees, when there are no pylons).

### 4.5 Fighter (`scene.fighter`)

**Keys** (both optional; each `.pixels.json` or `.png`): `art.fighter_sprites`, and per stage `scene.fighter.stages[i].bg` (a missing one gives a procedural dojo, `compile_stage_bg`).

**Sprites: 2×4 grid, pose p at row p//4, column p%4** (`fighter_art.py:263`):

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | 0 stance | 1 walk | 2 crouch/block | 3 jump (centred vertically) |
| row 1 | 4 jab | 5 roundhouse | 6 fireball cast | 7 uppercut/super |

- Pose meanings come from `kits/fighter/fighter.c:35` and `:363-368`. Walking alternates poses 0 and 1.
- Draw facing right; the kit flips it.
- Every cell is fit into **46×46** inside a 48×48 frame, bottom-aligned 1 px above the edge.
- **One pose set is used for the player and every rival.** Only the palette changes.
- **Your colours are discarded.** Each pixel is classified (`_map_fighter_semantic`, `fighter_art.py:164`):

  | Pixel | Index |
  | --- | --- |
  | Luminance < 38 | 1 (outline) |
  | Very bright warm (R>228, G>175, R−B>55) | 13-15 (glow) |
  | Red | 10-12 (accent) |
  | Warm/brass | 2-5 |
  | Everything else | 6-9 (cloth) |

  The indices map onto fixed palettes (`:295-347`): 2 is hair, 3-5 skin, 6-9 the gi, 10-12 the trim, 13-15 flame/gold/white. So brass and warm tones end up as skin and hair.
- **Exact pixels:** you can get exact shapes (box side 46, cells ≥ 50 px). Colours come from the classification above.

**Always procedural:** the fireball, hit spark and guard ring (`fighter_art.py:290-293`), and palettes 4-7.

**Stage background (`stage_bg_indexed` and `pack_stage_bg` in `fighter_art.py`):** `.pixels.json` is packed exactly (§0.1). The PNG route:

- Resized to **256×224** (aspect ignored).
- Split into three bands: rows 0-63 (palette 2), 64-143 (palette 3) and 144-223 (palette 4). Each band gets 15 colours.
- Unique tiles (H-flip shared) are capped per band at 165, 185 and 160. Over budget, the flattest tiles are swapped for the nearest kept tile.
- Both routes store the tiles band by band in reading order (from 0.4.0; before, the PNG route stored them in order of detail, which gave the same picture with different tile numbers).
- **Exact pixels:** use `<name>.pixels.json` (§0.1); `./cetras art quantize --key bg` writes one per stage.

### 4.6 Platformer (`scene.platformer`)

**Keys:** `art.sky` (read as a PNG here), plus the optional PNGs `art.platformer_tiles` and `art.platformer_sprites`. Missing files give a procedural gradient sky, procedural tiles and procedural sprites, silently (`tools/art.py:2383`, `:2387`, `:2413`).

**Sky (`platformer_art.py:109`):**

- Resized to **128×168** (aspect ignored), mirrored to 256×168, then reduced to 15 colours (BG palette 1).
- At most 340 unique tiles. Extra tiles silently copy their left neighbour (`:154`).
- Map rows 0-3 are a vertical mirror of rows 4-7, and rows 25-27 repeat row 24.
- If `sky` names a `.pixels.json` sized 256×168 or 128×168, it is packed exactly (§0.1); a sheet of another size keeps the gradient.
- **Exact pixels:** draw it at 128×168 with ≤ 15 colours.

**Tiles: 2×4 grid** (`platformer_art.py:172`):

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | 1 floor (made opaque) | 2 wall (made opaque) | 3 ramp up (45° alpha mask) | 4 bridge (stretched to 16×9 at the top) |
| row 1 | 5 spikes | 6 flag off | 7 flag on | 8 gem |

- Tile 0 is empty. Tile 9, the ramp down, is ramp up mirrored.
- **Background key:** if sheet pixel (4,4) is near-black (< 24 per channel), pure black (< 16) is keyed. Otherwise the platformer magenta key applies (`:213-219`).
- **Cropping:** floor, wall, ramp and bridge are cropped to their bounding box **without** the margin. The rest use §2.5 with no padding (spikes and flags bottom-aligned, gem centred).
- **Palette:** all 8 tiles share BG palette 2: near-black, 11 median-cut colours and 3 fixed ones.
- **Exact pixels:** use 20×20 cells (an 80×40 sheet) with art in the centre 16×16. Floor and wall must fill the full 16×16, and the bridge must be 16×9.

**Sprites: 2×4 grid** (`platformer_art.py:265`):

| Cell | Use | Target, fit | Align | OBJ palette |
| --- | --- | --- | --- | --- |
| row 0, cols 0-3 | hero: idle, walk, airborne, dash (`kits/platformer/platformer.c:690-693`) | 32, **30×30** | bottom | 0 (P2 = pal 1, regraded) |
| row 1 col 0 | drone | 32, 28×28 | centre | 2 (shared with turret) |
| row 1 col 1 | turret | 32, 30×30 | bottom | 2 |
| row 1 col 2 | gem | 16, 14×14 | centre | 4 (11 + 3 fixed) |
| row 1 col 3 | boss | 32, 32×32 | bottom | 3 |

- Draw the hero facing right; the kit flips for left.
- The hero, drone/turret and boss palettes each have 15 colours: near-black plus 14 median-cut.
- The gem sprite (tile 128) is converted but **appears unused**: no `PL_OAM` call in the kit draws tile 128. Gems in levels are BG tile 8.

**Always procedural** (`platformer_art.py:316-356`), all on fixed palette 5: the explosion, the hover platform, the buster shot, the enemy orb and an unused heart. Palettes 5-7 are fixed too.

Checking the reported claims:

| Claim | Verdict |
| --- | --- |
| Sprite PNG is a 2×4 grid on magenta: hero frames on top; drone, turret, gem and boss below | Correct |
| Each cell is auto-cropped, LANCZOS-resized to fit 30×30 and re-quantized | Partly. 30×30 is the hero and turret fit only: the drone fits 28×28, the gem 14×14 and the boss 32×32. A 2 px margin is cut first. Small art is scaled **up**. |
| Magenta and purple-ish colours are keyed out | Partly. Some purples become transparent; others become near-black (16,16,24) (§2.5). |
| The sky is a 128×168 half that is mirrored | Correct. It is PNG-only, with a 340-tile cap. |
| The title banner is 256×112 | Correct. It uses 7 palettes of 15 colours, and any aspect ratio is stretched. |
| The HUD portrait is reduced to 16×16 at 2bpp | Partly. It becomes greyscale with 3 tones, plus an 8×8 badge. Colours come from the HUD palette. |
| A missing PNG silently gives procedural art | True for the platformer keys, portrait and horizons. **False** for `sky`/`street`/`ground`, a named but missing `title_banner`, and the packs: those stop the build. |
| Some sprites are always procedural | Correct: hover platform, shot and explosion, plus the enemy orb, heart and palettes 5-7. |

### 4.7 RPG (`scene.rpg`)

**Keys:** `art.rpg_tiles`, `art.rpg_battle_bg`, `art.rpg_overworld` and `art.rpg_battle_sprites`. All are optional, each `.pixels.json` or `.png` (`compile_rpg_assets` in `tools/scene_rpg.py`).

The fallbacks are **flat placeholder boxes**, not drawn art (`rpg_art.py:155`, `:185`, `:315`, `:331`).

The tables below describe the **PNG route**. For `.pixels.json` sheets use the §0.1 formats instead: tiles are a 5×2 grid (80×32) with `chest_open` drawn in its own cell; sprite sheets are as in §0.1.

**Tiles (PNG): 4 columns × 2 rows, opaque, no key** (`rpg_art.py:119`):

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | 0 grass | 1 temple wall | 2 water | 3 heal fountain |
| row 1 | 4 plaza | 5 chest closed | 6 bridge | 7 portal |

- Each cell is centre-cropped to a square, trimmed by `max(1, s//36)` px and resized to 16×16.
- Tile 8, the open chest, is derived from the **plaza** cell on this route (§5); the exact route draws it.
- **Palettes:** tiles share palettes in groups, 15 colours each: {0, 2}, {1, 4}, {3, 6}, {5, 7, 8}.
- **Pixel-faithful PNG:** use 18×18 cells (a 72×36 sheet) with the art in the inner 16×16, and ≤ 15 colours per group. For truly exact tiles, use a `.pixels.json` sheet (§0.1).

**Battle background (`battle_bg_indexed` and `pack_rpg_battle_bg` in `rpg_art.py`):** `.pixels.json` is packed exactly (§0.1). The PNG route:

- Resized to **256×144**. Three 48 px bands get 15 colours each, in palettes 5, 6 and 7.
- At most 254 unique tiles (84, 85 and 85 per band; exact matches only, no flip sharing). Over budget, tiles are merged.
- Both routes store the tiles in reading order (from 0.4.0; before, a band that needed merging stored its kept tiles in the order the merge picked them).
- **More than one backdrop:** a room's `battle_bg`, or an encounter's own `battle_bg` (which wins), names another picture in the same format. Fights with neither use `art.rpg_battle_bg`. A game holds at most **4** backdrops (`art.rpg_battle_bg` and three more); a fifth name stops `validate`. Each extra backdrop costs its tiles (up to 254 × 32 bytes), a 2 KB map and 96 bytes of palettes in ROM. They share the one 12 KB VRAM area, so a battle whose backdrop differs from the one loaded spends 3 frames with the screen off loading it (two tile halves, then the map and palettes); a battle on the loaded backdrop loads only its palettes. `./cetras art quantize` converts every named backdrop.

**Overworld sprites (PNG): 4 columns × 2 rows, 16×16, no padding:**

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | hero down | hero walk (down walk; also the side walk on this route) | hero up | hero side (facing right; flipped for left) |
| row 1 | elder NPC | wisp | sentinel | star rune |

The frame use is from `kits/rpg/rpg.c:957-960`. The wisp and rune are centred; the others are bottom-aligned. The PNG route has no side-walk cell: for a distinct side walk frame, use a `.pixels.json` sheet with the `hero_side_walk` role (row 2, col 0; drawn facing right, mirrored for left).

**Battle sprites (PNG): 4 columns × 2 rows:**

| | col 0 | col 1 | col 2 | col 3 |
| --- | --- | --- | --- | --- |
| row 0 | moth 32 | automaton 32 | stalker 32 | hero 32 |
| row 1 | boss idle 64 (also downscaled to the 32 px overworld boss) | boss attack 64 | second hero 32 | slash FX 32 |

**Palettes** (`rpg_art.py:338-390`): each group shares 14 median-cut colours plus near-black. The groups are 0 hero (overworld + battle), 1 elder + second hero, 2 rune + slash, 4 wisp + moth, 5 sentinel + automaton, 6 stalker, and 7 the boss (idle, attack, overworld).

**Pixel-faithful PNG:** for the 64 px boss to come through 1:1, every cell must be ≥ 68 px. A `.pixels.json` sheet (§0.1) needs no margin.

**Always procedural:** the floating damage digits, `+ ! * o` (`rpg_art.py:392-433`), and hit-flash palette 3.

## 5. Surprises and likely bugs

- **Fixed: empty cell crashed the build.** `_quantize_rgba_group` called `np.vstack([])` when no cell in a group had visible pixels (platformer, topdown, kart). An all-empty group now gets a placeholder palette and blank sprites, as `rpg_art.py` already did.
- **Purples turn black (PNG route only, kept).** In platformer and fighter sprites, unkeyed purple and pink colours are replaced with near-black (`_chroma_key_magenta` in `platformer_art.py`, `fighter_art.py`). Changing it would alter showcase assets. The exact route does not do it.
- **Kart horizon palette mismatch.** With only `art.horizon` set, tracks themed `cloud_arch`, `rust_mesa` or `aether_peak` show the horizon tiles with the procedural theme palettes. `nb3_sky_pals` only has `meadow`, `canyon` and `starlight` keys (`kart_art.py:1341`), so the indices meet the wrong colours. `apex-circuit` avoids this with per-track horizons.
- **Fixed: pack palettes could corrupt CGRAM.** A shmup or rungun pack palette that wasn't 15 entries long changed the length of the `colors` list. It is now a build error (`pack_ramp` in `tools/art.py`).
- **Open chest built from the wrong tile.** The RPG open chest is built from the plaza tile, not the closed chest (`rpg_art.py:148`).
- **Rungun sky top trimmed.** A rungun stage sky loses any flat top rows (`tools/art.py:2177`).
- **Rungun stage street not keyed.** A stage `street` is not magenta-keyed (`tools/art.py:2194`).
- **Fixed: portrait fallback was a submarine in every kit.** Only the shmup keeps it; other kits get a neutral crest.
- **Fixed: platformer sky ignored `.pixels.json`.** A 256×168 or 128×168 sheet is now packed exactly; other sizes keep the old fallback.
- **Fixed: fighter stage docstring** said 256×168; the code resizes to 256×224 (now documented in `compile_stage_bg`).
- **Fixed (0.4.0): OBJ palettes 4 and 5, colours 1-4, were overwritten** with the engine's icon colours after every kit's palettes. Only games that draw the icons (scene runtime, shmup, rungun) get them now (§0). This changed the compiled `colors` and `actors` of the platformer, top-down, kart, fighter and RPG showcases.
- **Unused required input.** The `animation` atlases are required and placed in every kit ROM, but no kit draws them; only `animation.win_ticks` is read (§1). `objects` is no longer allowed in kit games.
- **Unused converted art.** The platformer gem sprite and heart are converted or drawn but never shown.
- **Banner file named but missing.** A missing title banner file is a hard error (naming the `.pixels.json` and `.png` it looked for), while a missing key is fine.
