# Libération · SNES vs Original Web Campaign Differences

Comparison between the SNES cartridge (`games/liberation/patches/paris-timing.json`, 0.20) and the extracted web reference mission scripts ([reference/missions.json](reference/missions.json), upstream revision `776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a`, verified via `./cetras coverage`).

## Engine-wide structural differences

| Area | Original Web Game (`liberation-1944`) | SNES Cartridge (CETRAS 0.20) |
|---|---|---|
| Viewport width | 480 px (`camera_width: 480`) | 256 px NTSC LoROM (`256×224`); street entrances are projected inward (`entrance_projection`) so enemies enter cleanly within the narrower viewport |
| Stage length | Exact pixel endpoint (`3210..4700` px) | Rounded up to 256 px page multiples (`3584..4864` px) for tiled BG1 column streaming |
| Sprites & OAM budget | Unbounded canvas layers | Hard 32-object / 34-sliver-per-scanline SNES PPU budget; road traffic uses BG2 + HDMA channel 6 (`traffic_layer: "bg2"`) to eliminate crowded co-op sprite overflow |
| Audio | Web Audio / streamed assets | 3-voice S-DSP BRR tracker (`reed`, `bass`, `brush`) + 3-tier priority SFX on voices 3–5 within 64 KB SPC700 ARAM |
| Save format | Browser storage | Dual-slot atomic journaled 8 KB battery SRAM (lifetime album + Story checkpoint + Arcade & Boss Rush score records) |
| Crew selection | Web crew select | 4 playable characters at the illustrated Mode 1 title (Lucien, Josette, Marcel unlocked at 2 postcards with 45 px jump, Camille unlocked at 4 postcards with +7/17 run speed bonus) |

## District-by-district comparison

Every scripted enemy placement (`unmapped_enemy_ids: 0`, `fallback_posts: 0`), civilian rescue count (`39/39`), vehicle ride match, and hidden postcard room (`7/7`) is mapped across all seven districts. Remaining behavioral and presentation differences by district:

| # | District | Web Length → SNES | Scripted Enemies (Web Roles) | Rescues & Rides | Boss & SNES Attack Pattern | Projected Entrances & District Notes |
|---|---|---|---|---|---|---|
| 1 | **Montmartre** (`montmartre`) | 4,700 → 4,864 px | 30 (21 soldier, 3 officer, 2 MG, 2 sidecar, 2 truck) | 7/7 rescues, 2 rides | `mill` → `charge` + destructible component (105 HP) | 5 projected entrances; 27 web props adapted into tiled BG1 street scenery & elevated platforms; BG2 HDMA traffic handles busy co-op vehicle dismount (peak scanline 190 in 0.20) |
| 2 | **Le Métro** (`metro`) | 3,600 → 3,840 px | 21 (17 soldier, 2 officer, 2 MG) | 6/6 rescues, 1 ride | `draisine` → authored `sequence` ram/volley + component (190 HP) | 7 projected entrances; outpost reinforcements at `x=1765` (ages 46 / 18,46 / 18,46,104 by difficulty); 13 web props mapped to tunnel platforms & barricades |
| 3 | **La Seine** (`seine`) | 4,300 → 4,608 px | 22 (15 soldier, 3 officer, 2 MG, 1 sidecar, 1 truck) | 6/6 rescues, 2 rides | `tank` → authored `sequence` advance/shell + component (320 HP) | 5 projected entrances; 18 web props including river piers (`3880`, `3988`) & vehicle sections; convoy rides preserved |
| 4 | **Les Toits** (`roofs`) | 3,330 → 3,584 px | 18 (17 soldier, 1 officer) | 5/5 rescues, 1 ride | `dirigible` → `dive` trooper drop + component (108 HP) | 5 projected entrances; outpost at `x=1172`; rooftop walkways & scaffolds adapted to elevated platforms + animated hoist lift |
| 5 | **La Gare de Triage** (`rail`) | 3,690 → 3,840 px | 15 (10 soldier, 1 officer, 1 MG, 2 sidecar, 1 truck) | 5/5 rescues, 2 rides | `draisine` → `charge` + component (230 HP) | 2 projected entrances; 13 railyard props (crates, drums, carts, barricades); convoy & sidecar encounters preserved |
| 6 | **Sous Paris** (`sewers`) | 3,210 → 3,584 px | 15 (12 soldier, 2 officer, 1 MG) | 5/5 rescues, 1 ride | `pump` → `surge` rising HDMA tide + component (156 HP) | 3 projected entrances; outpost at `x=1940`; rising sewer water implemented via HDMA channel 5 `CGADSUB`/`COLDATA` color math |
| 7 | **Champ de Mars** (`champ`) | 3,540 → 3,840 px | 13 (9 soldier, 2 officer, 1 sidecar, 1 truck) | 5/5 rescues, 1 ride | `walker` → authored `sequence` ground wave + component (235 HP) | 2 projected entrances; 16 props leading to the final Eiffel Tower showdown and multi-page Story ending cards |

## Reproducing this audit

```sh
./cetras coverage --project games/liberation --patch games/liberation/patches/paris-timing.json
```
