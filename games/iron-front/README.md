# Iron Front (SNES Run-and-Gun Showcase)

Original MIT-licensed 3-stage 60 fps SNES horizontal run-and-gun action game built on the CETRAS run-and-gun kit (`kits/rungun/rungun.c`) (*Contra III* / *Metal Slug* arcade feel).

## Features
- **8-Way Aiming + `L`/`R` Aim-Lock:** Shoot horizontally, straight up, diagonally, or straight down while airborne; hold `L` or `R` to plant your boots and aim cleanly in all 8 directions.
- **Crisp Physics:** Variable-height jump (release `B` early for short hops), coyote time, jump buffering, crouch low-hitbox shooting (`Down`), and platform drop-through (`Down + B`).
- **Multi-Bullet Arsenal + Melee:** 12 simultaneous player shots across **Rapid Rifle**, **5-Way Spread Gun (`S`)**, **Heavy Machine Gun (`H`)**, **arcing bouncing Grenades (`X`)**, and **auto close-quarters Bayonet Slash** (`Y` within 26 px).
- **Simultaneous Squads & Destructible Crates:** Troopers, Grenadiers, Elevated Snipers, Heavy Tankettes, knockback tumble death animations, and destructible supply crates dropping weapons, grenades, and medkits.
- **3 Escalating Stages & 64×64 Multi-Phase Bosses:** *Dockyard* (**Iron Rail-Tank**), *Sky Bridge* (**Sky Gunship**), and *Citadel* (**Dread Mech**) with hardware screen shake, hitstop, 3-voice SPC700 action soundtrack, 4 stereo BRR arcade SFX samples, and dual-slot SRAM saves (`X + Start` to resume).

## Build & Verify
```sh
./tools/build-examples iron-front --check
./cetras test --project games/iron-front
```
