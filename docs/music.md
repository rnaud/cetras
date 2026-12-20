# Music

A CETRAS score is the `score` block in `game.json`. The schema is in [contract.py](../tools/contract.py), the compiler in [score.py](../tools/score.py) and the sequencer in [core/src/ct_music.c](../core/src/ct_music.c).

- **Lanes.** There are three: `reed` (lead), `bass` and `brush` (percussion). Their instruments are fixed and built into the ROM.
- **Cues.** There are five: `street`, `room`, `drive`, `boss` and `clear`. `clear` is the jingle that plays once; the others loop.
- **Bars and order.** A cue has up to 32 distinct `bars` and plays them by `order` (up to 64 entries).
- **Beats.** `beats` is 3 or 4. A bar holds `2 * beats` straight eighth notes per lane.
- **Tempo.** `ticks` is 10..24 frames per eighth note, about 180 to 75 quarter notes per minute.
- **Reed and bass values.**
  - `-1` holds the previous note. It must follow a note in play order.
  - `0` is a rest.
  - Otherwise the value is a MIDI note, 36..88.
- **Brush values.** `0` is silence, `1` is the low (kick) sound, `2` the middle (snare) and `3` the high (hat).

Inspect a score with `./cetras score --project DIR [--cue NAME]`.

## Importing MIDI, MOD and XM

```sh
./cetras import-music song.mid --out score.json
./cetras import-music song.xm --out boss.json --project DIR --cue boss
./cetras apply --project DIR --expect REVISION --patch score.json
```

`import-music` reads these formats:

- Standard MIDI Files, types 0 and 1, with ticks-per-quarter timing.
- ProTracker MOD: `M.K.` and the 4-, 6-, 8- and `xxCH`-channel tags.
- FastTracker XM.

It writes a JSON merge patch and checks it against the schema, the tie rule and the score compiler.

- **Without `--project`.** The patch is a whole score. The imported music fills the four looping cues, and its first sounding bars become the `clear` jingle.
- **With `--project` and `--cue`.** The patch replaces only that cue, either by name or numbered 1..5. The merged project is validated.

Stdout is a report of what was kept, approximated and dropped.

### Channels

By default:

- the busiest melodic channel becomes `reed`;
- the lowest remaining melodic channel becomes `bass`;
- every percussion channel merges into `brush`.

A percussion channel is MIDI channel 10, or a tracker channel whose samples are named like drums or play at no more than two pitches each. A file with a single polyphonic part gives its top voice to reed and, where it plays a chord, its lowest note to bass.

`--channels REED,BASS,BRUSH` overrides this. Channels are numbered from 1. Use `+` to merge channels into one lane and `-` to leave a lane empty, for example `--channels 2,1,4+5`.

When several notes start on the same eighth in one lane:

- reed keeps the highest note and bass the lowest;
- in brush, kick beats snare and snare beats hat.

Drums map to brush sounds as follows:

- MIDI keys 35-36 → 1, 37-40 → 2, every other key → 3.
- Tracker samples named kick or bd → 1; snare, clap, rim or tom → 2; hat, cymbal or other percussion → 3. Unnamed samples are ranked by the note they play.

### Timing

One CETRAS eighth is one source eighth:

- In MIDI that is half the ticks per quarter note.
- In a tracker it is `--rows-per-eighth` rows (2 by default, so 4 rows to a beat).

Onsets round to the nearest eighth. Notes hold (`-1`) until their note-off, the next note on the channel, or the end of an unlooped sample. `ticks` comes from the first tempo:

- MIDI uses its tempo event (120 bpm if there is none).
- MOD and XM use speed and BPM from the first row, so an `Fxx` on row 0 counts.

If the tempo falls outside 10..24 ticks, the grid doubles or halves, for example one CETRAS eighth per source quarter. `--tempo-scale 1.5` plays the music 1.5 times faster. `--beats` overrides the bar length taken from a MIDI time signature: 3/4 and 6/8 give `beats: 3`.

Pitch:

- A MOD period of 428 (C-2) reads as MIDI 60.
- XM note C-4 plus the sample's relative note reads as MIDI 60.
- Notes outside 36..88 move by octaves into range. `--transpose N` shifts every note first.

### Report and limits

| Report field | Holds |
|---|---|
| `dropped_channels` | Channels that no lane uses. |
| `lanes.*.dropped` | Notes lost to a collision on the same eighth. |
| `lanes.*.pitch_folded` and `source_range` | Notes moved by octaves into 36..88. |
| `timing.max_offset_ms` and `mean_offset_ms` | How far quantization moved onsets. |
| `timing.speed_change_percent` | How much faster (positive) or slower the CETRAS tempo plays than the source. |
| `timing.ignored_tempo_changes` | Later tempos, which the cue does not follow. |
| `effects_dropped` | Counts of effects that were not imported: pitch bend, controllers, vibrato, portamento, volume columns, note cuts. |
| `loops_not_unrolled` | Backward jumps and pattern loops. The song ends at a backward jump. |
| `instruments_ignored` | MIDI programs and tracker samples. |
| `truncated` | Songs longer than 32 distinct bars or 64 bars of order. They are cut. |

Limits:

- **Fixed instruments.** CETRAS always plays its own reed, bass and brush, so samples, programs, volume, panning and envelopes are never imported.
- **One tempo and one meter per cue.**
- **No swing or triplets.** Timing is straight eighths, so these are approximated.
- **Unsupported files.** SMPTE-timed MIDI, MIDI type 2 and 15-sample Soundtracker MODs are rejected.

Listen to the result with `./cetras preview CASE --project DIR` before accepting it.
