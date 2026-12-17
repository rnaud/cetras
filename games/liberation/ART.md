The starter artwork and atlas metadata come from the user's Libération — Paris 1944.
Source https://github.com/rnaud/liberation-1944/tree/776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a/assets

The standalone patrol extension uses the same source revision. The smoke-break
idle uses city frames gags4 through gags7. The approach uses pedestrians
frames march0, march4, march8 and march12. The unchanged pedestrians.png
and pedestrians.json have SHA-256 digests
4e0f7f8a81cba520a2aa5ffcdf2aca0c41ff8284ff0aff42152d9ed0b0190014
and fcaa3617904d94c3f57f59f6fb99c61d40615a8d9de7f4712d7ab8b41176a1a7.
The lookout stands on destr frame 3. No new artwork was generated for this pass.

The officer group uses frames 0 and 1 from officer, frame 0 from enemy_b
and frames 2 and 0 from items. All six files below are byte copies from
the same Git revision. The compiler fits these into the street palette.
This work used no generated or redrawn assets.

    officer.png   461028cd68cd9b003cc26df957ead7193f7344744efcd39aac1fe7b8fffbc72f
    officer.json  93eb1c3216ff617cd4281de6e6cd08926c46b8277c2fc4d32abf3c20f319fde5
    enemy_b.png   b7217d49274232446493a0944fa48127d6124e264c6d7205378b9e68299aa166
    enemy_b.json  40a517ba64b0c1d431cb6a014ce4c319c75c3b3c06c7af4aafff1a560d47e410
    items.png     4957b1d2aa3caed682b31d85a4c6ecd5a7d9daf3275129319ac8201ace38734f
    items.json    64ee59d54269d4b087d052d789c7ecb5cfedd5cb1376d2aad56f1aa781bb29f5

The patrol action manifest uses source frames shoot0..2 and up0..1 from
each hero, and the even fire frames from cast. The pickup adds the original
lucien_heavy, josette_heavy and stride PNG and JSON pairs. All six atlas
pairs matched the pinned web revision byte for byte. The action references
in districts/patrol/patch.json pin each pair with motion.pin. Stride frames
0..14 and 16..30 use even indices. Each heavy14 has a single row below its
declared foot line, cropped with crop_below_anchor set to 1. For level poses
the compiler reuses the first 14 rows of the corresponding approved idle or
running pose. Upward, airborne and landing frames retain their own artwork.
No new layers or generated files were added to produce these clips.

Original packed files: bg_far, bg_street, ground2, cast, josette, lucien, hostage,
traction, soldier, city, destr and props. Each atlas uses its matching JSON.
The 0.3 route samples city facade0 and facade2, destr 3 and 5, and props 0 through 5 and 7.
The 0.4 room uses room0.png and the postcards0 frame of encore.png with
encore.json. The entry and exit are doors1 and doors2 from city. The compiler
converts the originals into native graphics without a network request.
The 0.5 player manifests use the base, idle1, idle2, jump0 through jump2,
land, win0 and win1 cels in lucien and josette, plus each hero's even-numbered
run cels from cast. Source palettes come from the starter artwork. In-game
palettes are authored separately. No generated character art is in this release.
Version 0.6 recompiles those same poses from the original atlases into 32×40
cells for a 4:3 preview. The arcade references informed scale only.
Version 0.7 adds original indexed details in lucien_features.json and
josette_features.json, pinned by SHA-256 in game.json. These new parts include
faces, expressions, hats and a scarf. The civilian celebration uses hostage
frame 1. The larger guard and car use soldier base and aim0 and traction drive1.
Version 0.8 converts the Traction into an open car in the native compiler.
The door sill, seat backs and windscreen use the existing indexed car palette.
Both occupants use the upper 21 rows of their own idle poses at full scale.
Version 0.9 extends the street using the same source atlases. A configurable
setback places a second row of buildings behind the near houses. The skyline
travels 192 pixels across the district to keep one tower in view at a time.
Version 0.10 uses mill0, mill1, mill2 and mill3 from the same web revision.
The original pageant.png and pageant.json are unchanged. Their SHA-256 hashes
are 8c68816f4a01f1fb0bda9e102f81f96202950375c1c96b55f4a15e1fed61a102
and 4fb9a62660c52e611b7bf45a9066c2ead3d18486d9804ed55c0188c466a31343.
CETRAS fits them into six 32 by 32 cells with one shared 15-color palette.
The separate Métro candidate uses the original metro_bg.png for both the
arched ceiling and platform, metro_ground.png for rails and room1.png for
Poste Central. It also uses the tram0 and tram1 cels from pageant, the
postcards1 cel from encore and an original 32-note pattern. All three new
files were verified against the source Git blobs. Their SHA-256 values are

    metro_bg.png      6ec906ad81bfa9d1a93b2e55b51d959f54d647e1f94fccf160b3042daa28878a
    metro_ground.png  be6c0d6acc69c537f1db4ca9fc5ca7b30145609f80d9c275378b7f9fbee55d31
    room1.png         754b567e7403edbc90f17ff6e5f038fbd838077a95c37fd2a94713a3bcbbd73e

The Seine proposal uses the original seine.png for both the distant
skyline and near water, wharf.png for decking and room2.png for the cabin.
The postcard uses encore postcards2. Boat and mooring frames come from
pageant. The 32-note pattern is original. The three source PNGs matched
their Git blobs at the revision above. Their SHA-256 values are

    seine.png   396575793b33589e0bc9b9cb2b809b3353692dc2318477d1e51da2b2197fa562
    wharf.png   31d71bf716c32dc937d091341e45ce997dd3ebd2e079a79fe675bc811f5c5e2e
    room2.png   60c5d6df551d182d521ba9793513a6697f42f603b66bb1f4c5a50d47401bdfef

The optional stride patch uses new native indexed details in lucien_stride.json
and josette_stride.json. These derive from the 0.7 parts and add original art.

## Sidecar and third rescue

The optional patrol profile uses the following unmodified PNG and JSON pairs
from [the web game](https://github.com/rnaud/liberation-1944/tree/776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a/assets).
All eight files matched the pinned Git blobs. The offline conversion uses
the supplied sidecar poses, the first icon in items2 and the two characters'
equipment atlases. It reuses the accepted face rows on upright poses. No new
art was generated for this pass. SHA-256 values follow.

    sidecar.png             000c0aa40c20a44533da77670888fa62f43288867aaf29635b0cb17bfd45cc35
    sidecar.json            b6a98ec22305307c6c4d9733fe1b9b941aef9fd06b984da1e4db5f35541bef11
    items2.png              8a5ab300e2a4ae679c1939b6a501066d616352882e7987885141d0b903c524a4
    items2.json             281f0066016b3a0db8407c3c34529c908791452f50a66151eb1008048ca08ddd
    lucien_shotgun.png      587638a94f6c3a4e5fa35ba29dcc0d5c0e7de685193401bf7e3cfa8f0c418c10
    lucien_shotgun.json     c9d3713f8157bf5be60c97302ee32790701c2f445b6a641ab43878078b6c20f0
    josette_shotgun.png     7862344d23342dad0576ccdde20ce0b4253440dc57057a3f8d4bbe91d379fd1d
    josette_shotgun.json    287ad88d9e61794023fdbe8743834f8c79a6850523831b267991f9022b7b5c28

All PNG atlases use the pinned web source revision. Reuse in a new project is a starting
point for local development. Replace or clear rights to these assets before
redistributing a separate game. No license for the artwork is granted here.

## Barrier and low poses

The patrol reuses frame 7 of props, aim0 and aim1 from soldier, and crouch0
and crouch1 from lucien, josette and their heavy and shotgun variants.
All eight PNG and JSON pairs matched the web game's Git blobs at
776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a. The converter scales, maps colors
and packs overlapping parts into tiles. The street awning change mixes
four background colors after the postcard room palette is compiled.
No new illustration, AI generation or paid request was used in this pass.
Use Nano Banana 3 for future redraws under the separate generation workflow.

## Argument and Traction

The four gesture poses use city.gags0 through city.gags3. The drum and cart
use frames 1 and 5 of destr. All four files below matched their Git blobs at
776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a. The vehicle uses the existing
cab. Its earlier redraw backlog is unchanged. Tile 255 packs five overlapping
copies of the existing effect in OAM priority order. This pass used offline
conversion and packing only. It generated no new artwork.

    city.png    106846cf6e4c59d523b8867db8674b8cd7007e49170dccfc8e05702345d704cd
    city.json   d68e5d7833cfec919f34e3c5a168b666c5fb45c67ad46a47c5d4d8f8432538ea
    destr.png   9608d80771c3b6919f078ddffdfe7224e8bd4b32c679c440b1c8960362610aed
    destr.json  25ce5fecd1468081045d4afa48a2e9a00e57b7aba9b4fd88b887d1f0a44bc721

## Street benchmark and reinforcement truck

The patrol uses crops of the same bg_street image and resizes the standing
action cels in the original player atlases. No new drawing was generated.
The following unmodified files from web revision
`776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a` contain the base, drive1 and
wreck cels for Montmartre events 19 and 32. These are source inputs only.
The benchmark ROM does not include the truck encounter.

    truck.png   075a022852a43757cec937faecb523a0e8313672dc2dc2a472dc6a36af6ca429
    truck.json  fc1c3c3d461666b2fe90827e9fd8079c82b2de5488a3d5aae003285fa0b723c1

The seven-district preview imports original backgrounds, room art, vehicle and
boss atlases, scenery and their metadata from the same pinned web revision.
The file list, Git object IDs and SHA-256 hashes are in reference/paris-art.json.
These are original source files. The ROM compiler crops, scales, indexes and
packs them offline. This pass used no new generated art or paid requests.

Paris 0.9 packs the existing setpieces.machines6 (fan) and machines7 (pressure gauge)
crops from that same atlas into alternate upper-left boss cells. The offline
compiler scales each crop, maps it to the boss palette and packs it into the
three active poses. The original sheet and its hash remain unchanged.

The gallery border uses [plan.png](https://github.com/rnaud/liberation-1944/blob/776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a/assets/plan.png)
from the same web revision. The original 480×270 image has SHA-256
`9b88fa149263e404fa790d98b663cb52dc0e32bdb9e0d45c79875c185fca202a`.
The compiler resizes the map, removes the covered center tiles and reuses
the cast, stride, traction, pageant and encore atlases for the exhibits.

The optional arcade title uses a Nano Banana 3 illustration of Lucien and
Josette drawn from this project's cast.png. The [request and SHA-256
values](reference/masthead.json) identify both inputs. The original response
is [masthead.png](art/masthead.png). The offline compiler samples the artwork
at 256×112 and chooses one of seven 15-color palettes per 8×8 tile. The
custom headline type in the illustration is separate from the [7×7 bitmap
alphabet](../../tools/marquee.py) used for live text, meters and menus.

## Playable crew · Paris 0.19

Marcel and Camille use the original stride.png and stride.json in this
project, from the same web revision above. The roster pins their combined
digest to 08a5e35ef51a20b6492d9e7d4ac161425c598e91eebf97ba5d19a10338b54981.
The compiler crops the marcel and camille weapon frames, anchors them at
the feet and pairs them with lucienextra and josetteextra movement frames.
The 32 × 40 poses share the regular street pose layout. Each extra actor
has a 15-color ramp in patches/paris-crew.json. A second player using the
same character gets a cooler uniform. No new artwork was generated.
