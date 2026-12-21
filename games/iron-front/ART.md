Relay uses CETRAS's original indexed Circuit starter artwork and melody unchanged. The scene kit copies all five source atlases into the new project.

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn in code by `source/ui/make_ui.py`; no AI generation and no tracing. The script places every pixel and rewrites both sheets (and their `.preview.png`) byte for byte: `python3 games/iron-front/source/ui/make_ui.py`.

- **Frame:** olive steel plates. The title plate has a screw in every tile, a yellow pinstripe on the inner edge and red warning lamps in its corners. HUD bars and the debrief header use yellow-black hazard tape between olive lips, with bolted corner blocks. The PRESS START bar is hazard tape under a bone-white lip. Gauge cells are rifle rounds, and the heart sockets are dog-tag plates.
- **Font:** a chunky 7×7 military stencil with bridges cut into its bars. Letters are flat paint with a gunmetal drop shadow, so they stay legible over the stage art.
- **Palettes:** gunmetal colour 1 in all four; bone text, stencil yellow accent, signal red highlight, dim olive recess; a black backdrop under the banner that continues the shadow under the bridge.
- **Layout (`scene.menu`):** the title menu is a riveted plate on the left, below the bridge, so the tanks and the soldier stay clear, with a hazard-tape PRESS START bar. The clear screen is the `full` mission debrief: a hazard-taped header, then the results over the stage art.
