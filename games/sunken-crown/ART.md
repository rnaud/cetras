# Sunken Crown — Art Provenance

- **Ocean Sky (`art/sky_76b61516d141058f.png`):** Generated with `gemini-nano-banana-3` via `./cetras art sky --generate`, SHA-256 `92f1131ecada47fee75e3df0bb900a433ef9106553cb20d711cd89631fdbb0bc`.
- **Sunken Marble Reef (`art/street_2e78f801bcce4c1e.png`):** Generated with `gemini-nano-banana-3` via `./cetras art street --generate`, SHA-256 `6e20633ffad78121b35eb6ba721470d1c7189fce628a0008bf5690e4253f8803`.
- **Seabed Sand & Flagstones (`art/ground_71a1726ba90f46ae.png`):** Generated with `gemini-nano-banana-3` via `./cetras art ground --generate`, SHA-256 `a17cf17e926b2b0c986eab711bcb8b89041b5db4099d2beac33c0bad4c66e8a9`.
- **Deep-Sea Diver (`art/diver_nb3.png` + `art/diver_nb3.json`):** 17 poses generated with `gemini-nano-banana-3` via `./cetras redraw --generate diver` from the reference pose sheet (`art/diver.pixels.json`), then magenta-keyed, foot-anchored, and quantized offline to a 15-color 4bpp SNES palette.
- **Underwater Creatures & Relics (`art/relics.pixels.json`):** 7 indexed 32×32 SNES frames (`on` pearl, `upgrade`, animated `jelly0`/`jelly1`, horned `guardian`, brass `valve`, jeweled `crown`) with dedicated OBJ palette 2 (treasures) and OBJ palette 3 (enemies).

All accepted 4bpp sheets and Nano Banana 3 provenance hashes are tracked in `art-bible.json` and build 100% offline.
