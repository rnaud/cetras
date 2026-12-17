"""Native low-poly flight on a plain FastROM cartridge."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import tempfile
import wave

import numpy as np
from PIL import Image

from art import tiles, words, palette
import native
from play import inputs
from review import peak_sprites
from . import paint, harbor, graphics, music, symbol

HERE = Path(__file__).parent
BRIEF = HERE/"vector.json"
PACK = HERE/"art/aurora-run"
SOURCES = {"sky":(1152,864),"hangar":(1024,1024),"belt":(1024,1024)}
SIZES = {"orbit.idx":256*224,"orbit.pal":256,"effects.idx":128*32,"flight.pal":192,"rocks.idx":128*64}


def convert(sources):
    bg,idx = harbor.background(sources["sky"])
    sheet = sources["hangar"]
    rgb = np.asarray(sheet,dtype=int)
    red,green,blue = rgb.transpose(2,0,1)
    key = (red-green>76)&(blue-green>70)&(blue>146)
    keyed = Image.fromarray(np.dstack([rgb,(~key)*255]).astype("u1"))
    # Sample the model sheet at marked facet interiors. Preserve the
    # cool underside, warm fins, blue glass and glowing core in BGR555.
    ramps = []
    for samples in (
        [(383,395),(185,393),(286,354),(270,316),(382,315),(445,300),
         (513,95),(550,129),(430,330),(291,292),(484,194),(517,213),
         (511,163),(413,419),(416,404)],
        [(467,684),(471,639),(496,706),(473,583),(501,600),(488,561),
         (528,548),(543,596),(453,600),(531,672),(503,642),(503,622),
         (512,628),(615,616),(629,619)]):
        ramp = [np.median(rgb[y-2:y+3,x-2:x+3],axis=(0,1)).astype(int) for x,y in samples]
        ramps += [0]+palette(ramp)
    effects = np.zeros((32,128),dtype="u1")
    for j,box in enumerate(((27,790,230,1000),(315,786,455,1013),(528,791,742,1000),(790,790,999,1002))):
        size = [(8,8),(8,8),(32,32),(32,32)][j]
        cell = np.asarray(keyed.crop(box).resize(size,Image.Resampling.LANCZOS))
        visible = cell[:,:,3]>90
        colors = Image.fromarray(cell[:,:,:3][visible][:,None,:])
        if j==1:
            q = colors.quantize(palette=star,dither=0)
        else:
            q = colors.quantize(15)
            inks = np.array((q.getpalette()+[0]*45)[:45]).reshape(15,3)
            ramps += [0]+palette(inks)
            if j==0:
                star = q
        effects[:size[1],j*32:j*32+size[0]][visible] = np.asarray(q).ravel()+1
    from .terminal import keyed
    rock = keyed(sources["belt"]).crop((104,100,924,932))
    sheet = np.zeros((64,128,4),dtype="u1")
    for i,n in enumerate((8,11,14,17,20,24,28,32)):
        x,y = i%4*32+(32-n)//2,i//4*32+(32-n)//2
        sheet[y:y+n,x:x+n] = np.asarray(rock.resize((n,n),Image.Resampling.LANCZOS))
    visible = sheet[:,:,3]>112
    q = Image.fromarray(sheet[:,:,:3][visible][:,None,:]).quantize(15)
    ramps += [0]+palette(np.array(q.getpalette()[:45]).reshape(15,3))
    ids = np.zeros((64,128),dtype="u1")
    ids[visible] = np.asarray(q).ravel()+1
    return {"rocks.idx":ids.tobytes(),"orbit.idx":idx,"orbit.pal":bg,"flight.pal":words(ramps),"effects.idx":effects.tobytes()}


def read(root):
    doc,data = paint.read_pack(root,"vector",json.loads(BRIEF.read_text()),SOURCES,SIZES)
    sky = np.frombuffer(data["orbit.idx"],dtype="u1").reshape(224,256)
    if sky.max()>127 or not (sky&15).all() or not np.array_equal(
            sky>>4,(sky[::8,::8]>>4).repeat(8,0).repeat(8,1)):
        raise ValueError("invalid 4bpp sky")
    fx = np.frombuffer(data["effects.idx"],dtype="u1").reshape(32,128)
    if fx.max()>15 or not all(part.any() for part in np.hsplit(fx,4)):
        raise ValueError("invalid effect sheet")
    rocks = np.frombuffer(data["rocks.idx"],dtype="u1").reshape(2,32,4,32)
    if rocks.max()>15 or not (np.diff(np.count_nonzero(rocks,axis=(1,3)).ravel())>0).all():
        raise ValueError("expected eight ascending asteroid sizes")
    return doc,data


def stage(root,dest):
    return paint.stage_pack(root,dest,"vector",SOURCES,convert,read)


def resources(data):
    sky = np.frombuffer(data["orbit.idx"],dtype="u1").reshape(224,256)
    gfx,grid = graphics.field(sky&15,4,False)
    grid = np.frombuffer(grid,dtype="<u2").reshape(32,32).copy()
    grid[:28] |= (sky[::8,::8].astype("u2")>>4)<<10
    grid[28:] = grid[27]
    fx = np.frombuffer(data["effects.idx"],dtype="u1").reshape(32,128)
    font = np.zeros((24,128),dtype="u1")
    for i,ch in enumerate(" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"):
        graphics.text(font,i%16*8+1,i//16*8,ch,15)
    ink = bytes(255 if i&(1<<bit) else 0 for i in range(16) for bit in range(4))
    masks = [257*(255>>x) for x in range(8)]+[257*(255&(255<<(7-x))) for x in range(8)]
    rocks = np.frombuffer(data["rocks.idx"],dtype="u1").reshape(64,128)
    from .raster import table,pair
    scroll = b"".join(table([pair((p-16)*(.5+1.6*max(0,y-145)/79)) for y in range(224)])
                      .ljust(512,b"\0") for p in range(32))
    grid = np.vstack((grid, grid[:,::-1]^0x4000))
    # Cold reticle outside firing range, source green on approach.
    colors = data["orbit.pal"]+data["flight.pal"]+data["flight.pal"][:32]
    return dict(rocks=tiles(rocks),parallax=scroll,sky0=gfx[:16384],sky1=gfx[16384:],grid=grid.tobytes(),
                effects=tiles(fx),glyphs=tiles(font),tone=music.instrument(2.005,2048),
                colors=colors.ljust(512,b"\0"),
                masks=words(masks), inks=ink, rows=words([y//8*512+(y%8)*2 for y in range(48)]),
                slopes=words([round(256*x/max(1,y)) for y in range(48) for x in range(64)]),
                zero=b"\0\0")


def compile_hull(doc):
    # Bound every pitch and roll combination in the controller envelope
    # before the assembler can index a row table. No clipping in the hot loop.
    vertices,faces = doc["vertices"],doc["faces"]
    if (doc.get("version")!=1 or len(vertices)!=31 or not 1<=len(faces)<=48 or
            any(len(v)!=3 or any(type(a)!=int or abs(a)>31 for a in v) for v in vertices)):
        raise ValueError("invalid hull coordinates")
    angles = [round(256*math.sin(i*math.tau/128)) for i in range(160)]
    zoom = [round(256*84/max(32,i)) for i in range(256)]
    for pitch in range(7,18):
        e,f = angles[pitch],angles[pitch+32]
        for bank in range(-9,10):
            s,c = angles[bank&127],angles[(bank&127)+32]
            for a,b,z in vertices:
                d = (b*f-z*e)>>8
                m = zoom[87+((z*f+b*e)>>8)]
                x = (((a*c-d*s)>>8)*m)>>8
                y = (((a*s+d*c)>>8)*m)>>8
                if not (-32<=x<32 and -24<=y<24):
                    raise ValueError(f"hull escapes polygon viewport at pitch {pitch} bank {bank}")
    paint = ["static void paint_hull(void) {"]
    for a,b,c,ink in faces:
        if not (0<=min(a,b,c)<=max(a,b,c)<len(vertices) and 1<=ink<=15):
            raise ValueError("invalid face")
        paint.append(f"facet(projected[{a}],projected[{b}],projected[{c}],{ink});")
    return dict(ship=bytes(a&255 for v in vertices for a in v),zoom=words(zoom),
                angles=words([a&65535 for a in angles])),paint+["}"]


def emit(d,pack):
    blobs = resources(pack)
    asm = []
    mesh,h = compile_hull(json.loads((HERE/"hull.json").read_text()))
    blobs.update(mesh)
    for name,blob in blobs.items():
        (d/(name+".bin")).write_bytes(blob)
        asm.extend([f'ASSET_SECTION "ct_{name}"',f'ct_{name}:',f'.incbin "{name}.bin"','.ends'])
        h.extend([f'extern u8 ct_{name}[];',f'#define {name.upper()}_SIZE {len(blob)}'])
    for label,values in (
        ("sine",[round(64*math.sin(i*math.tau/128)) for i in range(128)]),
        ("scale",[round(64*84/max(i,32)) for i in range(256)])):
        h.append("const s16 "+label+"[]={"+",".join(map(str,values))+"};")
    h.append(music.part(8))
    labels = ("B TO LAUNCH","Y FIRE","CLEAR B PLAY","LOST B RETRY","PAUSED")
    glyphs = [" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789".index(c) for l in labels for c in l.ljust(12)]
    h.append("const u16 captions[]={"+",".join(map(str,glyphs))+"};")
    (d/"scene.h").write_text("\n".join(h)+"\n")
    (d/"gfx.asm").write_text("\n".join(asm)+"\n")
    shutil.copyfile(HERE/"vector.c",d/"main.c")
    shutil.copyfile(HERE.parents[1]/"engine/facets.asm",d/"facets.asm")
    (d/"Makefile").write_text(f"""OPENSNES := {native.OPEN}
USE_FASTROM := 1
TARGET := game.sfc
ROM_BANKS := 8
ROM_NAME := CETRAS AURORA RUN
USE_LIB := 1
LIB_MODULES := console dma sprite input background audio hdma
CSRC := main.c
ASMSRC := gfx.asm facets.asm
include $(OPENSNES)/make/common.mk
""")
    return blobs


SPEC = dict(id="vector",title="AURORA RUN",mode=1,
            features=["native 65816 triangles","two-axis steering","perspective projection",
                      "depth-scaled debris","HDMA parallax"],prompt="B LAUNCH Y FIRE")
STILL = 285
SAMPLES = [35,145,175,196,223,232,260,285,318,348,390,415,453,540,580,655,692,720]


def reference(hull,bank,pitch):
    """Independent host projection and scan conversion, in indexed pixels."""
    def trig(a):
        return round(256*math.sin(a*math.tau/128))
    e,f = trig(pitch+12),trig(pitch+44)
    s,c = trig(bank),trig(bank+32)
    points = []
    for a,b,z in hull["vertices"]:
        d = (b*f-z*e)//256
        depth = 87+(z*f+b*e)//256
        m = round(256*84/depth)
        points.append((24+((a*s+d*c)//256)*m//256,32+((a*c-d*s)//256)*m//256))
    pixels = np.zeros((48,64),dtype="u1")
    for a,b,c,ink in hull["faces"]:
        first,middle,end = sorted(points[i] for i in (a,b,c))
        def edge(y,start,finish):
            h = finish[0]-start[0]
            return start[1]+round(256*(finish[1]-start[1])/h)*(y-start[0])//256
        for y in range(first[0],end[0]):
            u = edge(y,first,end)
            v = edge(y,first,middle) if y<middle[0] else edge(y,middle,end)
            pixels[y,min(u,v):max(u,v)+1]=ink
    return tiles(pixels),[y*256+x for y,x in points]


def exercise(d,dest,case,main):
    rom,sym = d/"game.sfc",d/"game.sym"
    args = []
    if main:
        args = ["--audio-out",d/"audio.wav","--peek","7f:2000:c00",
                "--screenshot-dir",d]
        for n in SAMPLES:
            args += ["--screenshot-frames",f"{n}..{n}"]
    native.run([native.LUNA,"state",rom,"--until-frame",str(case["frames"]),
                "--peek-at",symbol(sym,"WaitForVBlank"),
                "--peek",symbol(sym,"probe")+":30","--peek","OAM:0:220",
                "--peek-at-out",d/"hits.csv","--out",d/"state.json",*args,*inputs(case)])
    state = json.loads((d/"state.json").read_text())
    hits = state["peek_hits"]
    ticks = [(h["frame"],struct.unpack("<24H",bytes.fromhex(h["peeks"][0]["bytes_hex"]))) for h in hits]
    sprites = peak_sprites(hits,{**{i:"pilot" for i in range(4)},**{i:"drone" for i in range(4,8)},
                                 **{i:"belt" for i in range(48,54)}})
    checks = dict(dma_safe=all(t[17]==0 for n,t in ticks),bounded=all(t[18]==0 for n,t in ticks),
                  sprites=not any(v["possible_overflow"] for v in sprites.values()),
                  mode=state["ppu"]["bgmode"]&7==1)
    if not main:
        frozen = [t[1] for n,t in ticks if t[16]]
        checks.update(pause=len(frozen)>4 and len(set(frozen))==1,
                      defeat=any(t[3]==3 and t[5]==3 for n,t in ticks),
                      retry=any(t[19]==2 and t[3]==1 and not t[5] for n,t in ticks),
                      extremes=min(t[9] for n,t in ticks)==7 and max(t[9] for n,t in ticks)==25
                               and min(t[10] for n,t in ticks)==11 and max(t[10] for n,t in ticks)==21)
        return dict(ok=all(checks.values()),checks=checks,replay=case,sprites=sprites)
    hull = json.loads((HERE/"hull.json").read_text())
    cache,errors,events = {},[],[]
    for (n,t),h in zip(ticks,hits):
        pose = t[9]-16,t[10]-16
        if pose not in cache:
            cache[pose] = reference(hull,*pose)
        expected,points = cache[pose]
        raw = bytes.fromhex(h["peeks"][2]["bytes_hex"])
        actual = b"".join(raw[i:i+256] for i in range(0,len(raw),512))
        if actual!=expected or t[21]!=points[0] or t[23]!=points[15]:
            errors.append([n,*pose,t[21],points[0],t[23],points[15],
                           sum(a!=b for a,b in zip(actual,expected))])
        if t[14]==11:
            events.append(dict(frame=n,score=t[4],depth=t[13],target=list(t[11:13]),
                               aim=[t[7],t[8]-86]))
    motion = [(n,t) for n,t in ticks if t[3]==1]
    frames = [n for n,t in motion]
    gaps = np.diff(frames)
    durations = {int(n):int(np.count_nonzero(gaps==n)) for n in np.unique(gaps)}
    count = len(gaps)
    perf = dict(first=frames[0],last=frames[-1],intervals=count,
                refresh_intervals=durations,mean_updates_per_second=round(count*60.0988/int(gaps.sum()),2),
                redraws=motion[-1][1][22]-motion[0][1][22],transfer_bytes=3072)
    for group,flag in (("changing_pose",True),("cached_pose",False)):
        costs = [m-n for (n,t),(m,u) in zip(motion,motion[1:]) if (u[22]!=t[22])==flag]
        if costs:
            perf[group] = dict(updates=len(costs),mean_refreshes=round(sum(costs)/len(costs),2),
                               worst_refreshes=max(costs))
    pixels = {}
    for n in SAMPLES:
        path = d/f"frame_{n:06d}.png"
        with Image.open(path) as image:
            if image.size!=(256,224):
                raise ValueError("unexpected display size")
            pixels[n]=hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
        shutil.copyfile(path,dest/f"{n}.png")
    with wave.open(str(d/"audio.wav"),"rb") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(int)
        peak = int(np.abs(pcm).max())
    from play import strict
    safety = strict(rom,case)
    checks.update(clear=ticks[-1][1][3:6]==(2,5,0) and [e["score"] for e in events]==list(range(1,6)),
                  projection=not errors and len(cache)>15, sound=0<peak<32767,
                  strict=safety["ok"], motion=len(set(pixels.values()))==len(SAMPLES),
                  cadence=perf["mean_updates_per_second"]>=18 and max(durations)<=6)
    return dict(ok=all(checks.values()),checks=checks,events=events,replay=case,sprites=sprites,
                timing=perf,mesh=dict(orientations=len(cache),verified_updates=len(hits)-len(errors),
                                      errors=errors[:5]),pixels=pixels,peak_pcm=peak,
                strict_faults=safety.get("faults",[])[:5],capture_size=[256,224])


def build(verify,art_pack=None):
    doc,data = read(art_pack or PACK)
    out = native.CACHE/"lab/vector"
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        d = Path(folder)
        blobs = emit(d,data)
        native.run(["make","all"],d)
        rom = d/"game.sfc"
        info = native.inspect_rom(rom)
        layout = native.asset_layout(rom.read_bytes(),(d/"game.sym").read_text(),blobs,False)
        dest = out/info["sha256"][:16]
        dest.mkdir(exist_ok=True)
        shutil.copyfile(rom,dest/"vector.sfc")
        shutil.copyfile(d/"game.sym",dest/"vector.sym")
        result = dict(**SPEC,ok=True,rom=str(dest/"vector.sfc"),cartridge=info,layout=layout,
                      art=doc,hull=json.loads((HERE/"hull.json").read_text()),physical_console_tested=False)
        if verify:
            native.run([native.LUNA,"cart-check",rom])
            result.update(exercise(d,dest,json.loads((HERE/"flight.json").read_text()),True))
            moves = [(50,["b"]),(61,["right","down"]),(147,["left","up"]),
                     (235,["start"]),(250,[]),(270,["start"]),(280,[]),(720,["b"]),(740,[])]
            trial = dict(frames=830,checks=[],p2=[],p1=[dict(frame=n,buttons=v) for n,v in moves])
            result["trial"] = exercise(d,dest,trial,False)
            result["ok"] &= result["trial"]["ok"]
        return result
