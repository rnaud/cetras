# Sunstone Keep

A 12-room 60 fps SNES top-down action-adventure showcase built on the CETRAS top-down kit (`kits/topdown/topdown.c`, with `tools/scene_topdown.py` and `tools/topdown_art.py` compiling its rooms and art).

## Controls
- **D-Pad:** 4-way/8-way exploration with smooth *ALttP*-style corner-sliding 16×16 tile collision
- **Y / B:** Directional Sword Slash (cuts bushes/pots, knocks back enemies, deflects arrows, activates switches, opens chests)
- **X / A:** Returning Golden Boomerang (flies over water moats & pillars, flips distant crystal switches, stuns enemies, fetches remote drops)
- **L / R:** Raise Shield (blocks frontal enemy arrows with metallic clang)
- **Start:** Pause / Start ; on the title, **Up / Down** picks 1 PLAYER, 2 PLAYERS or CONTINUE (the saved quest)
- **2P Co-op:** Controller 2 joins directly as the azure-tunic companion!

## Quest flow (12 connected rooms)

The game starts in SUN COURT and clears when the SUNSTONE GUARDIAN in SANCTUM falls.

| # | Room | Theme | Chest | Enemies | Exits |
| --- | --- | --- | --- | --- | --- |
| 0 | SUN COURT | overworld | boomerang | 2 slimes | N 1, E 5 |
| 1 | COURTYARD | overworld | heart | archer, knight | S 0, E 2, N 3, W 6 |
| 2 | ARMORY | dungeon | sword (and the keep key) | 2 knights | W 1, E 7, N 8 |
| 3 | DARK HALL | dungeon | | knight, archer | S 1, N 4, W 9 |
| 4 | SANCTUM | sanctum | | Sunstone Guardian (boss) | S 3 |
| 5 | ELDER HUT | overworld | heart | | W 0, N 10 |
| 6 | OASIS | overworld | | archer, slime | E 1, N 9 |
| 7 | CISTERN | dungeon | | knight, archer | W 2, E 11 |
| 8 | CRYPT | dungeon | bombs | 2 slimes | S 2 |
| 9 | MIRRORS | dungeon | | 2 archers, knight | S 6, E 3 |
| 10 | DUNE WOOD | overworld | bombs | 2 slimes | S 5 |
| 11 | VAULTS | sanctum | heart | 2 knights | W 7 |

## Build & Verify
```sh
./tools/build-examples sunstone-keep --check
./cetras test --project games/sunstone-keep
```
