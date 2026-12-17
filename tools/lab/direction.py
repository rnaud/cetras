"""Compile versioned shot keys to bank-local camera and lighting tracks."""
from math import sin, tau
import numpy as np
from PIL import Image

from art import tiles, palette, words
from contract import array, number, obj, validate as validate_fields
from . import charts, worlds

PERIOD = 512
CONTACT = 168
LENS = 144


def shot_schema(pan):
    key = obj(phase=number(0,PERIOD), lift=number(0,31), wash=number(0,31),
              pan=pan, span=number(0,31))
    return obj(still=number(137,340), keys=array(key,2,PERIOD+1))


SCENES = obj(orbit=shot_schema(number(-80,80)), scope=shot_schema(number(-64,320)))
SCENES.update(required=[], minProperties=1)
SCHEMA = obj(version={"const":1}, scenes=SCENES)


def validate(document):
    validate_fields(document,SCHEMA)
    scenes = document["scenes"]
    if not scenes:
        raise ValueError("at least one direction scene is required")
    for name, shot in scenes.items():
        keys = shot["keys"]
        for i,key in enumerate(keys):
            if i and keys[i-1]["phase"] >= key["phase"]:
                raise ValueError("direction phases must increase")
        if keys[0]["phase"] or keys[-1] != dict(keys[0],phase=PERIOD):
            raise ValueError("direction loop needs matching keys at 0 and 512")
        if name == "orbit":
            data = sample(shot)
            if any(abs(a-b)>1 for a,b in zip(data["lift"],data["lift"][1:]+data["lift"][:1])):
                raise ValueError("flight lift exceeds one projection step per phase")
            if any(v and data["lift"][i] for i,v in enumerate(data["span"])):
                raise ValueError("bridge requires low flight")
    return scenes


def sample(shot):
    keys = shot["keys"]
    times = [key["phase"] for key in keys]
    return {part:np.rint(np.interp(range(PERIOD),times,[key[part] for key in keys])).astype(int).tolist()
            for part in ("lift","wash","pan","span")}


def geometry(lift):
    """Row of first ground, virtual horizon, camera depth on the contact row."""
    split = 79-2*lift
    return split, split-19, 76+5*lift


def coefficients(lift, y):
    split, vp, depth = geometry(lift)
    if y < split:
        return 0,0
    distance = depth*(CONTACT-vp)/(y-vp)
    return round(256*distance/LENS), round(256*distance/(256-y))


def camera_x(phase, track, row):
    wave = round(16*sin((phase>>1)*tau/128))
    return 512+track["pan"][phase%PERIOD]+wave*3+(row-256)*2*wave/256


def flight(track):
    # Lift changes sampling depth. Offset M7Y to pin the world under the plane
    # to -3*phase-106. Reproject a fixed world anchor for every approaching ring.
    old,_ = charts.flight()
    xs,ys,shifts,radii = [],[],[],[]
    for phase in range(1024):
        k = phase&127
        meet = phase + 104-k
        _,_,end = geometry(track["lift"][meet%PERIOD])
        world = camera_x(meet,track,CONTACT)+(old[meet]-128)*end/LENS
        split,vp,depth = geometry(track["lift"][phase%PERIOD])
        distance = depth + 3*max(0,104-k)
        y = max(split,round(vp+(CONTACT-vp)*depth/distance))
        x = round(128+(world-camera_x(phase,track,y))*LENS/distance)
        xs.append(old[meet] if k>104 else max(17,min(239,x)))
        ys.append(y)
        shifts.append(round(16*(CONTACT-y)*LENS/(8*distance)))
        radii.append(round(22*depth/distance))
    return dict(gate_x=xs,gate_y=ys,gate_shift=shifts,gate_radius=radii)


def compile_shot(number, shot, blobs, uploads, pack=None):
    """Compile a native camera, retaining the original crossings as the fallback."""
    track = sample(shot)
    if pack and number==5:
        from .terminal import compile_train
        tables = compile_train(pack,blobs,uploads)
        colors = blobs["colors"]
    elif pack:
        from .reef import compile_flight
        tables = compile_flight(track,pack,blobs,uploads)
        colors = blobs["colors"]
    else:
        pixels,rgb = worlds.skyline()[1]
        colors = bytearray(blobs["colors"])
        colors[450:456] = words(palette(rgb))
    if number == 7 and not pack:
        bank = np.zeros((128,128),dtype="uint8")
        pier = Image.fromarray(pixels[166:190,:32])
        for y,x,width in ((0,64,16),(0,96,24),(32,96,32)):
            bank[y:y+32,x:x+width] = np.asarray(pier.resize((width,32),Image.Resampling.NEAREST))
        for top,w,h in ((0,64,32),(32,96,32),(64,128,64)):
            start = 21 if w==96 else 64
            source = Image.fromarray(pixels[78:190,start:start+128])
            bank[top:top+h,:w] = np.asarray(source.resize((w,h),Image.Resampling.NEAREST))
        # A darkened copy of the pilot palette for its cast shadow.
        colors[416:448] = words([(int(c)>>2)&0x1ce7 for c in
                                  np.frombuffer(blobs["colors"][320:352],dtype="<u2")])
        blobs["viaduct"] = tiles(bank)
        uploads.append(("viaduct",0x7000))
        # Palette conversion from daylight to warmer evening light.
        original = np.frombuffer(blobs["colors"],dtype="<u2")[:19].astype(int)
        variants = []
        for wash in range(32):
            channels = [(original>>n)&31 for n in (0,5,10)]
            r,g,b = channels
            sunset = [np.minimum(31, r+5+g//5),g*3//4,np.minimum(31, b*4//5+3)]
            graded = [((31-wash)*day+wash*eve+15)//31 for day,eve in zip(channels,sunset)]
            variants.append((graded[0]+32*graded[1]+1024*graded[2]).astype("<u2").tobytes().ljust(64,b"\0"))
        blobs["grades"] = b"".join(variants)
        tables = flight(track)
    elif number==5 and not pack:
        # Use three empty 32px cells in the existing OBJ page. The high
        # page is occupied by the Mode 5 tilemaps.
        packed = tiles(np.hstack([pixels[y:y+32,:32] for y in (78,110,142)]))
        original = bytearray(blobs["spark_0"])
        for row in range(8,12):
            start = (16*row+4)*32
            original[start:start+384] = packed[(row-8)*384:(row-7)*384]
        blobs["spark_0"] = bytes(original)
        colors[384:416] = colors[256:288]
        colors[416:448] = colors[352:384]
        tables = {}
    blobs["colors"] = bytes(colors)
    tables.update(shot_camera=[(pan+128)*32+lift for pan,lift in zip(track["pan"],track["lift"])],
                  shot_light=[span*32+wash for span,wash in zip(track["span"],track["wash"])])
    return tables
