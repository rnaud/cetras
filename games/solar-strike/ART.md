# Solar Strike Art Provenance

## Menu frame and font (`art/ui_frame.pixels.json`, `art/ui_font.pixels.json`)

Hand-drawn as pixel art in code by `source/ui/make_ui.py`, redrawn from a Nano Banana 3 menu
exploration (below). The script places every pixel and does not read the exploration; image
generation never runs during builds. Rerun it to regenerate both sheets and their
`.preview.png` files byte for byte:

```sh
python3 games/solar-strike/source/ui/make_ui.py
```

**The exploration** is a reference only, not an art input. It stays outside the repository:

- **File:** `solar-strike_ui_menu_c.png` (1024×1024)
- **Model:** `gemini-nano-banana-3`
- **Generated:** 2026-12-21T16:16:23Z
- **Direction:** "Celestial stained-glass window with lead lines and a sun rose"
- **Reference image:** `art/title_banner_nb3.png`
- **SHA-256:** `6bc2c5a2c967330c4e1e9a2212f8057c7138d966bd41177ad3128ebe94835e7c`
- **Prompt:** "Original Super Nintendo menu art for SOLAR STRIKE, a one-on-one fighting game. Celestial stained-glass window with lead lines and a sun rose. A full-screen SNES title menu mock-up at 256x224: the title banner art fills the top half, and below it a menu box listing START, P2 START, X START RESUME and the controls, then a PRESS START bar along the bottom. Hardware limits: Super Nintendo BG3, 2 bits per pixel, so every 8x8 tile uses one of four palettes of three colours plus transparent; all menu text is an 8x8 capital font; no gradients, anti-aliasing or soft shadows inside the menu, only hard pixel steps. Crisp pixel art at 1:1 pixel scale, a limited palette taken from the reference banner, no logos of real companies, no photo realism."

It shows the banner as a cathedral stained-glass window with a gold sun rose above the logo. Below
it sits a narrow centred box: a dark bronze lead-line frame with a gold inner highlight, gold
square bosses at the corners and a near-black navy fill. The START line is gold and the other
lines are pale lavender. The PRESS START bar is a metal band with small gold ornaments at each
end. The sheets take their colours from that image.

- **Frame:** lead came for every edge: a dark lead rim, two rows of bronze, a dark seam and a
  one-pixel gold inner line. Gold square bosses with bronze centres sit at the corners, and the
  gold line turns the corner beneath them. The PRESS START bar and the victory strip edge is a
  lead came with a pewter-lavender sheen and small glints. The jewel is a 7×7 sun rose: a gold
  heart ringed with rose glass and eight gold rays. A gold rivet stands in for `.`. The gauge
  cells and sockets are small leaded glass panes: dark with a blue glint when empty, amber over
  rose when lit.
- **Font:** unchanged: a heavy arcade fighting face. Every stroke is two pixels wide, and the
  letters that would clog (M, W, N, K, X and others) are hand-cut. Each letter is banded light
  over mid, inside a full dark outline. The palettes give the colours.
- **Colours:** near-black navy `#171a26` (colour 1 in every palette: the fill, the dark lead and
  every outline); `text` dusk lavender and lavender white; `accent` bronze `#a8844e` and gold
  `#e8c878`; `highlight` rose glass `#c04870` and amber sun `#f0b848`; `recess` dark bronze lead
  `#5c4632` and deep blue glass `#2a3a8a`; backdrop night `#0e0f18`. In the fight HUD the lit
  life cells are gold over bronze (`accent`), the empty ones dark bronze lead (`recess`). The
  rival's name and round gems, the OC label and the lit super cells are amber over rose glass
  (`highlight`).

The menus are laid out in `scene.menu`:
- **Title:** a 22×11 lead-came `panel` right under the banner (columns 5-26, rows 14-24) with
  five left-aligned lines spaced by blank rows: the gold START line, P2 START and X START with
  their labels in a column, then two control lines. Parry and block are left to the stage
  dialogue. The PRESS START bar runs along rows 25-27, with a sun rose at its right end.
- **Clear screen:** a minimal strip on rows 7-11, so the stage and the fighters stay in view,
  with the PRESS START TO REPLAY bar.

## Other art

The title banner, HUD portrait, fighters and stages (`*_nb3.png`) are earlier Nano Banana 3
art. The project history records them.
