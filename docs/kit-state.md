# Kit game state, clear conditions and music

What a kit game does that its `game.json` doesn't say: when it clears, what
the replay state fields mean in that kit, and which music cue plays when.
`./cetras capabilities --project DIR` lists the state fields a kit writes
(`project.state`); every other field stays 0 in that kit's games. `./cetras
validate` adds a `kit` section with the kit's source file, its levels and where
each piece of kit art comes from (`exact`, `png`, `pack` or `built-in`).

All kits share these fields: `x1 y1 x2 y2` (player positions), `camera`,
`clear` (1 on the clear screen), `ticks` (play updates, hit-stop excluded),
`players`, `paused`, `title` (1 on the title screen), `hearts`, `grade` (3 or 2
on the clear screen), `saved` (1 after a save is written, when `scene.saves` is
on), `shots_fired`, `audio_faults` and the score fields (`score_cue`,
`score_step`, `score_phase`, `score_mask`, `score_events`, `sfx_pitch`).
`level` and `upgrades` mean different things per kit:

| Kit | Clears when | `level` | `upgrades` | Other fields |
| --- | --- | --- | --- | --- |
| shmup | the last stage's boss is beaten and the crown it drops reaches player 1's sub | stage (0-based) | 15 once the pod power-up is collected | `boss` state, `boss_hp`, `boss_x`; `live` 1 while a boss is up; `last_actor` pod power; `lost` 1 at game over |
| rungun | the last stage's boss is destroyed | stage | bits: 1 spread gun, 2 heavy gun, 4 grenades | `boss`, `boss_hp`, `boss_x`; `live` 1 while a boss is up; `last_actor` current weapon; `lost` 1 at game over |
| topdown | a chest with `chest_item: relic` is opened, or the boss drops the relic | current room | bits: 1 boomerang, 2 sword, 4 key, 8 relic, 16 bombs | `boss` and `live` 1 while the room's boss lives; `boss_hp` holds the key count; `last_actor` rupees; `section` the room's area; `lost` 1 at game over |
| kart | the last track's final lap is crossed | track | item held, plus (3 - position) << 2 | `last_actor` race position (0 = first); `live` racers on track |
| fighter | the last opponent loses two rounds | opponent (match) | bit per beaten opponent | `live` opponent's HP; `last_actor` player round wins; `lost` 1 at game over |
| platformer | the last stage's boss is beaten | stage | bit per cleared stage | `live` 1 while the boss lives; `last_actor` gems; `lost` 1 at game over |
| rpg | a boss enemy is defeated in battle | current room | bit per room whose chest is opened | `live` 1 during a battle; `last_actor` hero level |

`events` and `taken` count objective events (rooms cleared, pickups, defeated
bosses) and only ever increase, which makes them good `never_decreases`
invariants.

## Timing that replays meet

- **Top-down rooms.** Entering a room loads it during a short blank, then each
  enemy takes 18 updates to spawn in before it moves or can be hit. A still
  taken right after a room change shows an empty room.

## Music cues

Cues are numbered as in [music](music.md): 1 `street`, 2 `room`, 3 `drive`,
4 `boss`, 5 `clear` (the jingle). The title screen is silent.

| Kit | Cue during play |
| --- | --- |
| shmup | `street` in stage 1, `room` in stage 2, `drive` in stage 3, `boss` while a boss fights |
| rungun, platformer, rpg, fighter | `street` |
| topdown | `street` in overworld rooms, `room` in dungeon and sanctum rooms, `boss` while a boss lives |
| kart | `street` on track 1, `drive` on track 2, `boss` from track 3 |

Every kit plays `clear` on its clear screen.

## HUD limits

The schema limits each name to what its HUD draws: top-down room names 9
characters, kart track names 11, fighter opponents 8. `stage_label` is only
drawn by the shmup, run-and-gun and RPG HUDs; `validate` rejects it in the
other kits' games (`./cetras migrate --apply` removes it).

The top-down HUD shows the X (boomerang) and A (bombs) slots only when the
game can give that item: a room's `chest_item`, `start_boomerang`, or an
elder (`N`) tile, which gives bombs.

## RPG data and saves

Everything the RPG kit writes on screen comes from `scene.rpg`, with Astral
Loom's words as defaults: `party` (two heroes: `name` up to 5 characters,
`hp`, `mp`, `atk`, and the gains per level `hp_per_level`, `mp_per_level`
and `atk_per_level`, by default +6, +3 and +2), `arts` (each hero's two menu
entries), `item_label`, `level_xp` (XP needed
for levels 2, 3 and 4), `npc_lines` (a room's `npc.msg` picks one; talking
also restores the party) and `text` (battle-log and overworld lines, up to
28 characters; `./cetras schema scene --kit rpg` lists every key). An empty
`text.opening` shows no message when play starts.

An `arts` entry is a name (up to 9 characters) or an object
`{name, cost, effect, power, per_level, weak}`; the keys it leaves out keep
that slot's default. The defaults are Astral Loom's: the first hero's are a
4 MP bolt (damage 14, +3 per level, ×1.5 on a `weak_magic` foe) and a 5 MP
heal (22 HP to both heroes), the second's a 4 MP strike (damage 18, +3 per
level) and a 5 MP armour shred (damage 13, +2 per level, then the foe's
defence no longer applies). `effect` is `damage`, `heal` or `shred`;
limits: `cost` 0-20 MP, `power` 1-60, `per_level` 0-9. A heal ignores
`per_level` and `weak`, so setting either is an error. Damage adds the
charm bonus. A hero's battle window shows two digits, so `hp` or `mp` plus
three level gains (level 4 is the cap) must stay at most 99; `validate`
says which hero goes over. The damage number that pops up is clamped to 99.
Continue rebuilds the saved level's maximum HP and MP from these gains and
starts with them full (before 0.4.0 it kept level 1's maximums).

Each fight can have its own backdrop: an encounter's `battle_bg`, else its
room's `battle_bg`, else `art.rpg_battle_bg`; at most 4 in a game
(`docs/kit-art.md` §4.7).

A room has up to two `encounters`. Each one beaten stays beaten for the rest
of the run and in the save (rooms 0-7). `chest.reward` 0 gives two items, 1
a charm (+3 attack). Losing a battle restores the party in `start_room`.

With `scene.saves` on, the save holds the room, level, XP, opened chests,
beaten encounters, the clear flag and the hero's position; Continue resumes
there. The format is version 6; saves written by older builds are ignored.
