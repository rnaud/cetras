# Sunstone Keep

A 5-room 60 fps SNES top-down Zelda-style action-adventure showcase built on CETRAS's reusable `scene_topdown` runtime (`engine/scene_topdown.h`, `tools/scene_topdown.py`, `tools/topdown_art.py`).

## Controls
- **D-Pad:** 4-way/8-way exploration with smooth *ALttP*-style corner-sliding 16×16 tile collision
- **Y / B:** Directional Sword Slash (cuts bushes/pots, knocks back enemies, deflects arrows, activates switches, opens chests)
- **X / A:** Returning Golden Boomerang (flies over water moats & pillars, flips distant crystal switches, stuns enemies, fetches remote drops)
- **L / R:** Raise Shield (blocks frontal enemy arrows with metallic clang)
- **Start:** Pause / Start (hold **X + Start** on Title to resume saved SRAM progress)
- **2P Co-op:** Controller 2 joins directly as the azure-tunic companion!

## Quest Flow (5 Connected Rooms)
1. **Emerald Glade (Overworld):** Cut bushes for hearts/rupees, flip the floor switch, claim the **Golden Boomerang** chest, and head North.
2. **Moat Courtyard (Overworld):** Use the **Boomerang** across the water moat to flip the island Crystal Switch and unbar both the East Armory and North Keep gates.
3. **Sunken Armory (Dungeon East Wing):** Battle Darknut Knights and claim the **Sunblade (+1 Sword Power)** + **Keep Key**.
4. **Shadow Hall (Dungeon Main Hall):** Unlock the iron Keep Door, defeat the Archer/Knight ambush or flip the hall switch to open the Sanctum.
5. **Sunstone Sanctum (Boss Chamber):** Defeat the multi-phase 32×32 **Sunstone Guardian** and claim the **Sunstone Relic**!

## Build & Verify
```sh
./tools/build-examples sunstone-keep --check
./cetras test --project games/sunstone-keep
```
