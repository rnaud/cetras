# Play the CETRAS cartridges

[Explore the source and build the games](examples.md) · [Libération](../games/liberation/) · [Demo lab](../tools/lab/)

[Download Libération](https://github.com/rnaud/cetras/releases/download/v0.3.1/liberation-paris-0.15.zip) · [Download the 11 demos](https://github.com/rnaud/cetras/releases/download/v0.3.1/cetras-demos-0.3.1.zip) · [Engine source](../README.md)

Extract the ZIP and open any `.sfc` file in an SNES emulator. Use NTSC and a 4:3 display. The pictures below are emulator captures. Original-console verification is pending.

## Libération – Paris 1944 · Preview 0.15

![Montmartre in co-op](screens/pigalle.png) ![Fighting an airship on the rooftops](screens/liberation.png)

Take one or two players through seven districts, rescue 39 civilians and find seven hidden postcards. Based on [Libération – Paris 1944](https://github.com/rnaud/liberation-1944). This preview adapts the original encounters and scoring for SNES.

* Press **Start** for Story. Press **Start** on the second controller to join. Hold **X + Start** on the first controller to continue a saved campaign.
* Press **Down** for Arcade, **Up** for Boss Rush or **Select** to cycle practice districts.
* Use the **D-pad** to move, **B** to jump and **Y** to shoot. Hold **Up + Y** to break boss attachments. Hold **Up** on a secret doorway ledge to enter.
* Press **Down** to board a vehicle, **R** to drift and **L** to get out. Press **X** to use a blast pickup or a shared guard in Boss Rush.
* Allow the emulator to keep the 8 KiB battery save. Story progress and both challenge records share it.

## Aurora Run · 0.3

![Polygon flight](screens/aurora-run.png)

Battle through escalating waves of hostile drones while dodging their return plasma fire, blasting or weaving through the 3D asteroid belt, catching **Shield/Turbo** pickups for rapid-fire bursts, and destroying the Wave 3 3D polygon **Dreadnought Boss** before losing three hull points. Press **B** to launch, steer freely in 2 axes with the **D-pad** and press **Y** to fire when aligned. **Start** pauses. The ship renderer draws triangles on the 65816 without a cartridge accelerator (~22 updates/sec on the recorded emulator route).

## Ten graphics studies

Press **B** to start or retry. Earn three stars before time runs out. Press **Select** to hide the overlay or **Start** to pause.

| Cartridge | SNES mode | How to play |
|---|---:|---|
| Ember Pass | 0 | Tap **B** for short hops or hold for a long leap with real continuous rock collision. |
| Neon Velocity | 1 | Steer into crystals and hold **B** to carve sharper drifts through the pickup window. |
| Moon Tide | 2 | Aim your cast with **Left/Right**, hold **B** for a bite, and release anytime after the chime (hold longer for a Trophy Big Fish, no dead zone). |
| Crown of Io | 3 | Hold **B** to focus the mosaic lens and release while aligned with the orbiting moon. |
| Magma Vault | 4 | Steer through gates and hold **B** to hover over fire jets (open gates never punish hovering). |
| Glass City | 5 | Release **B** to cruise (hold **Right** for express throttle) and hold **B** to brake smoothly at the station marker. |
| Sonic Garden | 6 | Press **Left**, **B** or **Right** on the 2× sequencer-synced multi-lane crystal stream. |
| Coral Flight | 7 | Steer with **Left/Right** and adjust altitude with **Up/Down**, avoid stone aqueduct piers, and fly through light rings (hold **B** or pass centered to boost). |
| Eclipse | 1 | Track the star and tap **B** anytime it is in sunlight (immediate emergence scores Perfect). **R** speeds up the chase. |
| Twin Comets | 1 | Track the moving vertical comet lane, hold **B** to charge the link, and release when synced. A second player can steer the other ship. |

| Coral Flight | Glass City | Moon Tide |
|:---:|:---:|:---:|
| <img src="screens/coral-flight.png" alt="Flying over the sea" width="256"> | <img src="screens/glass-city.png" alt="Train at dusk" width="256"> | <img src="screens/moon-tide.png" alt="Fishing by moonlight" width="256"> |

Each archive includes a list of cartridge hashes and the runtime license notices. The games, screenshots and soundtracks are separate from the engine's MIT license.
