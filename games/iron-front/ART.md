Relay uses CETRAS's original indexed Circuit starter artwork and melody unchanged. The scene kit copies all five source atlases into the new project.

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn in code by `source/ui/make_ui.py` from a Nano Banana 3 exploration (below). The exploration was only looked at: no pixel of it is copied, traced or quantized, and it is not an art input. Generation never runs during builds. The script places every pixel and rewrites both sheets (and their `.preview.png`) byte for byte: `python3 games/iron-front/source/ui/make_ui.py`.

**Exploration (option A):**

- File: `iron-front_ui_menu_a.png` (1024×1024); it stays on the author's computer and is not in the repository.
- Model: `gemini-nano-banana-3`, generated 2026-12-21T16:15:43Z.
- Reference image: `art/title_banner_nb3.png`.
- SHA-256: `d244c1eaf8e550c13c3ff411ad42cf2ab3a8ceede089a1dd4780353c62526ccb`.
- Direction: "Riveted olive-drab armour plate with yellow and black hazard tape".
- Full prompt: "Original Super Nintendo menu art for IRON FRONT, a run-and-gun action game. Riveted olive-drab armour plate with yellow and black hazard tape. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

What was taken from it: a centred box of olive-drab armour plate under the banner, plate seams with round rivets down its sides, yellow-black 45° hazard tape framing the PRESS START bar, a yellow START line with a small arrow, cream lines with a dark outline, and a dashed divider before the controls.

- **Frame:** riveted olive-drab armour plate. The menu box's sides are plate seams (a dark line either side of a strip with a round rivet in every tile), its top and bottom edges are the plate's lip with a weld bead along the inside, and its corners are bolted plates. The panel `.` is a small arrow (yellow on the START line) and `-` is a short shadowed dash, so a run of them is a dashed divider. Steel hex bolt heads sit in the box corners where no line runs beside them and at the right end of the bar. The PRESS START bar and the minimal clear strip use yellow-black hazard tape between two black lines; the bar ends and the clear header use the riveted seam and bolted plates. Gauge cells are armour-plate segments; heart and goal sockets are empty rivet holes.
- **Font:** a chunky 7×7 military stencil with bridges cut into its bars (unchanged shapes). Letters are flat paint (tone 3) with a drop shadow in tone 2, each palette's dark, so they are outlined on the olive plate as well as over the stage art.
- **Palettes:** olive-drab colour 1 in all four (`585840`, a notch darker than the exploration's plate so the letters stand out); text: near-black and cream-yellow (letters, hazard tape); accent: near-black and hazard yellow (START line, prompt, plate outlines and rivet glints); highlight: dark and bright steel (bolt heads, lit gauge, debrief subtitle); recess: dark seam olive and plate light (empty slots); backdrop `090a09`, the hazard tape's black, under the banner.
- **Layout (`scene.menu`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save) stand on black under the bridge, with the amber arrow as the cursor. The exploration's plate, control lines and start bar are left out to keep the title simple. The clear screen is the `panel` debrief: a riveted header with the portrait, IRON FRONT / ALL SECTORS and DEBRIEFING / FRONT CLEAR, the results in a plate box like the title's, and the PRESS START TO REPLAY bar.

## Title screen (`art/title_screen.png`)

- **Picture:** `art/title_banner_nb3.png` (1152×864, `gemini-nano-banana-3`) cropped to 4:3 and reduced to 256×224 by `tools/title_screens.py`, with its lower edge faded dark behind the choices. Nothing was generated for it, and builds read only the result. It replaces the half-screen banner over black.
- **Menu (`scene.menu.title`):** 1 PLAYER, 2 PLAYERS and CONTINUE (once there is a save), in stencil letters in furnace orange, with the running commando from the game's own sprites as the cursor. This replaces the title layout described above; the clear screen and HUD are as described there.
