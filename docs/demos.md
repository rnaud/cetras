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

## Aurora Run · 0.1

![Polygon flight](screens/aurora-run.png)

Destroy five drones before three escape. Press **B** to launch, steer with the **D-pad** and press **Y** when the reticle turns green. **Start** pauses. The ship renderer draws triangles on the 65816 without a cartridge accelerator. Flight averaged about 23 game updates per second on the recorded emulator route.

## Ten graphics studies

Press **B** to start or retry. Earn three stars before time runs out. Press **Select** to hide the overlay or **Start** to pause.

| Cartridge | SNES mode | How to play |
|---|---:|---|
| Ember Pass | 0 | Tap **B** for short hops or hold for a long leap across rocks. |
| Neon Velocity | 1 | Steer into crystals and hold **B** to drift. |
| Moon Tide | 2 | Hold **B** to cast, then release on the first or second chime. |
| Crown of Io | 3 | Hold **B** to focus and release when the moon enters the brackets. |
| Magma Vault | 4 | Steer through gates. Hold **B** to hover over a fire jet. |
| Glass City | 5 | Release **B** to accelerate. Hold it to brake at the marker. |
| Sonic Garden | 6 | Press **Left**, **B** or **Right** as the crystal reaches its lane. |
| Coral Flight | 7 | Steer through the light rings. A centered pass boosts speed. |
| Eclipse | 1 | Track the star and tap **B** when it leaves shadow. **R** speeds up the chase. |
| Twin Comets | 1 | Move vertically. Hold **B** as the ships line up and release on the link prompt. A second player can steer the other ship. |

| Coral Flight | Glass City | Moon Tide |
|:---:|:---:|:---:|
| <img src="screens/coral-flight.png" alt="Flying over the sea" width="256"> | <img src="screens/glass-city.png" alt="Train at dusk" width="256"> | <img src="screens/moon-tide.png" alt="Fishing by moonlight" width="256"> |

Each archive includes a list of cartridge hashes and the runtime license notices. The games, screenshots and soundtracks are separate from the engine's MIT license.
