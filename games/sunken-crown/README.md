# Sunken Crown · CETRAS 1.0 Independent Production

![Sunken Crown — Coral Shelf](../../docs/screens/sunken-crown.png)

**Sunken Crown** is a complete 3-level underwater treasure game for stock NTSC Super Nintendo built purely from versioned project data and original MIT-licensed 4bpp pixel art — with **zero engine fork**.

## Gameplay & Features

- **3 Linked Underwater Levels:**
  1. **Coral Shelf (`coral_shelf`):** Grab the **Flippers** speed upgrade (`grants: "speed"`), leap onto the coral shelf platform, drop onto the **Reef Jelly** (`stomp`), claim the first pearl, and swim to the exit.
  2. **Kelp Trench (`kelp_trench`):** Turn the **Trench Valve** (`trigger`) to disable the **Current Barrier** (`until: "valve"`), equip the **Harpoon Blaster** (`grants: "shot"`) and **Air Tank** (`grants: "heart"`, expanding max hearts to 4), shoot the **Trench Eel**, and grab the second pearl.
  3. **Crown Vault (`sunken_vault`):** Claim the **Dive Boost** (`grants: "jump"`), defeat the **Vault Guardian** (`objective.require`), and seize the **Sunken Crown** for a Grade S victory.
- **Shared Graphics & Audio Systems:** HDMA channel 5 underwater tint/shimmer (`line: 48/40/36`), rising bubble particles, fade-in transitions, synced diver headlamp attachment, 3-voice S-DSP soundtrack (`reed`, `bass`, `brush`, 54,680 bytes ARAM free), and dual-slot journaled battery SRAM saves (`X + Start` to resume).
- **Original MIT Art:** All five 4bpp `.pixels.json` sheets (`diver`, `ocean`, `reef`, `relics`, `seabed`) are validated offline and pinned in [art-bible.json](art-bible.json).

## Build & Verify

```sh
./tools/build-examples sunken-crown --check
./cetras art-bible --project games/sunken-crown --verify
./cetras test --project games/sunken-crown
./cetras release .cache/sunken-crown --project games/sunken-crown
./cetras audit .cache/sunken-crown --project games/sunken-crown
./cetras retest .cache/sunken-crown --rebuild-from games/sunken-crown
```

See [VERIFICATION.md](VERIFICATION.md) for separated Build, Emulator, and Physical NTSC Console evidence.
