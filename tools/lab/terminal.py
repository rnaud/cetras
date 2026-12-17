"""Glass City. Paired 8x8 tiles share one map word in the high-resolution modes."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

from art import palette, tiles, words
from . import paint

BRIEF = Path(__file__).with_name("terminal.json")
SOURCES = {"terminus":(1152,864),"plate":(1152,864),"express":(1024,1024),"airship":(1248,832)}
SIZES = {"city.idx":512*224,"city.pal":256,"train.idx":128*64,"train.pal":96}


def colors(pixels,count):
    swatches = Image.fromarray(pixels.reshape(-1,1,3).astype("uint8")).quantize(count)
    return np.asarray(swatches.getpalette()[:3*count]).reshape(count,3)


def assign(rgb,boxes,count,first=0):
    # Fit each palette to all 16x8 cells that choose it. Calculate errors in
    # the displayed BGR555 gamut and reserve index 0 of every bank.
    h,w = rgb.shape[:2]
    cells = rgb.reshape(h//8,8,w//16,16,3).transpose(0,2,1,3,4).reshape(-1,128,3).astype("int32")
    ramps = [colors(rgb[y:t,x:r],count) for x,y,r,t in boxes]
    for attempt in range(4):
        costs,indices = [],[]
        for ramp in ramps:
            ink = ramp.astype("int32")>>3
            err = ((cells[:,:,None,:]-((ink<<3)|(ink>>2)))**2).sum(axis=3)
            costs.append(err.min(axis=2).sum(axis=1))
            indices.append(err.argmin(axis=2))
        bank = np.argmin(costs,axis=0)
        if attempt<3:
            for i in range(len(ramps)):
                if (bank==i).any():
                    ramps[i] = colors(cells[bank==i],count)
    chosen = np.stack(indices)[bank,np.arange(len(bank))]
    idx = (chosen+1+(bank[:,None]+first)*(count+1)).astype("uint8")
    data = idx.reshape(h//8,w//16,8,16).transpose(0,2,1,3).reshape(h,w)
    return data,[value for ramp in ramps for value in [0]+palette(ramp)]


def station(image):
    # The detailed part gets all 1024 character indices of BG1. The top
    # strip and river share the eight three-ink palettes of BG2.
    sky = image.crop((0,0,1152,570)).resize((512,160),Image.Resampling.LANCZOS)
    deck = image.crop((0,570,1152,864)).resize((512,64),Image.Resampling.LANCZOS)
    a,b = np.asarray(sky),np.asarray(deck)
    center,rich = assign(a[32:],[(0,20,123,115),(121,0,181,95),(180,4,345,92),
                        (336,31,471,89),(187,76,480,128),(14,83,158,128)],15,2)
    # Reserve distinct banks for sky and river. Otherwise a water tile
    # can pick the finial's brass, which glows at full strength at night.
    upper,flat = assign(a[:32],[(0,0,140,32),(156,10,166,31),(240,0,512,32)],3)
    lower,water = assign(b,[(17,0,460,15),(72,15,167,29),(56,34,331,64),
                            (361,27,435,61),(392,39,474,64)],3,3)
    # Keep the narrow finial against the upper sky. Its metal and glint
    # would be lost if the entire tile were fitted to the blue background.
    swatch = np.array([[47,36,56],[76,92,140],[201,155,92]])
    flat[5:8] = palette(swatch)
    top = a[:32].astype(int)
    chosen = ((top[:,:,None,:]-swatch)**2).sum(axis=3).argmin(axis=2)+5
    upper[upper>>2==1] = chosen[upper>>2==1]
    upper[8:32,144:176] = chosen[8:,144:176]
    return np.vstack((upper,center,lower)).tobytes(),words(flat+water+rich)


def keyed(image):
    rgb = np.asarray(image,dtype=int)
    r,g,b = rgb.transpose(2,0,1)
    mask = (r-g>65)&(b-g>65)&(b>125)
    return Image.fromarray(np.dstack([rgb,(~mask)*255]).astype("uint8"))


def rolling_stock(image,airship):
    cut = keyed(image)
    sheet = np.zeros((64,128,4),dtype="uint8")
    for i,box in enumerate(((29,88,501,287),(532,127,1004,287),
                            (21,405,494,564),(525,405,1004,564))):
        height = 19 if i==0 else 15
        sheet[27-height:27,i*32:i*32+32] = np.asarray(
            cut.crop(box).resize((32,height),Image.Resampling.LANCZOS))
    lamp = cut.crop((420,618,604,1006)).resize((32,96),Image.Resampling.LANCZOS)
    for i in range(3):
        sheet[32:,32*i:32*i+32] = np.asarray(lamp)[i*32:i*32+32]
    idx = np.zeros((64,128),dtype="uint8")
    inks = []
    sheet[39:56,96:] = np.asarray(keyed(airship).crop((104,217,1141,651)).resize(
        (32,17),Image.Resampling.LANCZOS))
    for y,x,end in ((0,0,128),(32,0,96),(32,96,128)):
        group = sheet[y:y+32,x:end]
        visible = group[:,:,3]>=100
        q = Image.fromarray(group[:,:,:3][visible][:,None,:]).quantize(15)
        inks.extend([0]+palette(np.array(q.getpalette()[:45]).reshape(15,3)))
        idx[y:y+32,x:end][visible] = np.asarray(q).ravel()+1
    return idx.tobytes(),words(inks)


def convert(sources):
    city,painted = station(sources["plate"])
    stock,lights = rolling_stock(sources["express"],sources["airship"])
    return {"city.idx":city,"city.pal":painted,"train.idx":stock,"train.pal":lights}


def stage(root,dest):
    return paint.stage_pack(root,dest,"scope",SOURCES,convert,read)


def read(root):
    doc,data = paint.read_pack(root,"scope",json.loads(BRIEF.read_text()),SOURCES,SIZES)
    city = np.frombuffer(data["city.idx"],dtype="uint8").reshape(224,512)
    for rows,bits in ((city[32:160],4),(np.vstack((city[:32],city[160:])),2)):
        banks = rows>>bits
        if (banks.max()>7 or (bits==4 and banks.min()<2) or not (rows&((1<<bits)-1)).all()
                or not np.array_equal(banks,banks[::8,::16].repeat(8,0).repeat(16,1))):
            raise ValueError("invalid Mode 5 tile pair")
    if city[:32].max()>=12 or city[160:].min()<12:
        raise ValueError("sky and river palettes overlap")
    sheet = np.frombuffer(data["train.idx"],dtype="uint8").reshape(64,128)
    cars = np.hsplit(sheet[:32],4)
    if sheet.max()>15 or len({car.tobytes() for car in cars})!=4 or sheet[27:32].any():
        raise ValueError("invalid four-car train")
    if any(not car[26].any() for car in cars) or not sheet[32:,:96].reshape(32,3,32).any(axis=2).all():
        raise ValueError("wheel or lamp contact lost")
    if np.count_nonzero(sheet[32:,96:])<180:
        raise ValueError("missing airship")
    return doc,data


def layers(pack):
    """Pack two map layouts so every pair of 8x8 tiles shares one palette."""
    from .graphics import field
    city = np.frombuffer(pack["city.idx"],dtype="uint8").reshape(224,512)
    for bits,rows in ((4,list(range(4,20))),(2,[*range(4),*range(20,28)])):
        image = city.reshape(28,8,512)[rows].reshape(-1,512)
        gfx,grid = field(image&((1<<bits)-1),bits,True)
        data = np.frombuffer(grid,dtype="<u2").reshape(32,32)
        screen = np.zeros((32,32),dtype="<u2")
        screen[rows] = data[:len(rows)]|((image[::8,::16].astype("uint16")>>bits)<<10)
        yield gfx,screen.tobytes()


def grade(pal,tint,amount):
    raw = np.frombuffer(pal,dtype="<u2").astype(int)
    channels = np.stack([(raw>>s)&31 for s in (0,5,10)],axis=1)
    mixed = (channels*amount+tint).clip(0,31).round().astype(int)
    mixed[raw==0] = 0
    return words(mixed[:,0]+32*mixed[:,1]+1024*mixed[:,2])


def twilight(pal,level):
    raw = np.frombuffer(pal,dtype="<u2").astype(int)
    day = np.stack([(raw>>s)&31 for s in (0,5,10)],axis=1)
    r,g,b = day.T
    index = np.arange(128)
    # Neutral masonry falls into violet shadow. The brass station windows
    # and clock stay incandescent, while the western light cools over water.
    night = day*[.35,.49,.84]+[-1,-1,1]
    amber = (index>=112)&(r>17)&(g>=14)
    night[amber] = day[amber]*[1.25,1.19,.91]+[1,1,0]
    green = (index>=32)&(index<48)&(g>=r)
    night[green] = day[green]*[.23,.72,1.02]
    # The same clouds cross many tile palettes. Grade by colour instead
    # of bank so a change of palette cannot create a rectangular shadow.
    clouds = (b>=14)&(index<112)
    night[clouds] = day[clouds]*[.18,.69,1.15]+[0,-1,2]
    night[81] = [29,30,31]
    night[25:28] = [[15,24,29],[9,14,23],[5,6,15]]
    night[7] = [31,24,12]
    mixed = ((day*(31-level)+night*level)/31).clip(0,31).round().astype(int)
    mixed[raw==0] = 0
    return words(mixed[:,0]+32*mixed[:,1]+1024*mixed[:,2])


def compile_train(pack,blobs,uploads):
    """Light whole cars using OBJ palette selection on both display screens."""
    day = pack["city.pal"]
    c = bytearray(blobs["colors"])
    c[:256] = day
    stock = pack["train.pal"][:32]
    for i in range(4):
        # Green and amber in the station lamps. Cool the passing shade.
        c[288+32*i:320+32*i] = grade(stock,[i*2,i,2-i/2],.86+.05*i)
    c[416:448] = grade(stock,[4,3,7],.56)
    c[448:480] = pack["train.pal"][32:64]
    c[480:512] = pack["train.pal"][64:]
    blobs["colors"] = bytes(c)
    # Preserve both subpixels. Fixed-colour addition made every second
    # sample brighter in the old beam. Fade the palette itself instead.
    blobs["dusk"] = b"".join(twilight(day,j) for j in range(32))
    stock = np.frombuffer(pack["train.idx"],dtype="uint8").reshape(64,128)
    blobs["spark_0"] = blobs["spark_0"][:4096]+tiles(stock)
    # Sample the very same four coaches upside-down. Compress and break
    # their silhouette so the moving water remains visible through it.
    y,x = np.indices((32,128))
    src = np.clip(26-y*3//2,0,31)
    wave = np.rint((1+y/8)*np.sin(y*1.7+x*.025)).astype(int)
    mirror = stock[src,(x+wave).clip(0,127)]
    mirror[(y>12)|(np.cos(.39*x+2.6*y)<-.46+y*.06)] = 0
    blobs["reflected"] = tiles(mirror)
    uploads.append(("reflected",0x7800))
    return {}


def light_columns(rgb):
    """Longest run of high-contrast even/odd samples on the train deck."""
    if rgb.shape != (448,512,3):
        raise ValueError("expected native high-resolution capture")
    rail = rgb[280:322:2,:,:2].astype(int)
    stripes = np.abs((rail[:,::2]-rail[:,1::2]).mean(axis=2))>68
    return int(max(np.diff(np.flatnonzero(~np.r_[False,row,False])).max()-1
                   for row in stripes))
