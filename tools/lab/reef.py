"""Compile Coral Flight from a single approved composition and two referenced sheets."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

import ai
from art import palette, words, tiles
from contract import digest
from .harbor import original, sha
from .paint import prepare

SIZES = {"sea.idx":32768, "sky.idx":256*80, "fleet.idx":128*256,
         "day.pal":256, "objects.pal":64}
BRIEF = Path(__file__).with_name("reef.json")


def tileset(image):
    """Budget a 512-square island group as 256 shared tiles.

    Split the highest-error cluster at its strongest axis, then refine in RGB
    tile space. Each tile index costs one byte even at the edge of a beach.
    """
    rgb = np.asarray(image.resize((512,512),Image.Resampling.LANCZOS))
    rows = rgb.reshape(64,8,64,8,3).transpose(0,2,1,3,4).reshape(4096,192).astype("float32")

    def partition(indices):
        samples = rows[indices]
        mean = samples.mean(axis=0)
        variance = ((samples-mean)**2).sum(axis=0)
        return variance.sum(),indices,mean,variance.argmax()

    groups = [partition(np.arange(len(rows)))]
    while len(groups)<248:
        score,ids,_,axis = groups.pop(max(range(len(groups)),key=lambda i:groups[i][0]))
        if score==0:
            raise ValueError("too few distinct terrain tiles")
        order = ids[rows[ids,axis].argsort(kind="stable")]
        mid = len(order)//2
        groups.extend([partition(order[:mid]),partition(order[mid:])])
    centers = np.stack([g[2] for g in groups])
    for _ in range(6):
        # 192 * 255^2 * 2 fits int32. Avoid vendor BLAS rounding at ties.
        codebook = centers.round().astype("int32")
        costs = (codebook**2).sum(axis=1) - 2*np.einsum("ik,jk->ij",rows.astype("int32"),codebook)
        ids = costs.argmin(axis=1)
        sums = np.zeros_like(centers)
        np.add.at(sums,ids,rows)
        counts = np.bincount(ids,minlength=len(centers))
        live = counts>0
        centers[live] = sums[live]/counts[live,None]
    sheet = Image.fromarray(centers.round().astype("uint8").reshape(124,128,3)).quantize(59)
    colors = [0]+palette(np.array(sheet.getpalette()[:177]).reshape(59,3))
    # Place each coast on its own longitude. Break the repeating grid by
    # staggering entire island chains and letting the outer sea stay open.
    group = ids.reshape(64,64)
    mapping = np.full((128,128),group[0,0])
    for left,side,top in ((32,0,64),(66,1,55),(20,1,0),(58,0,119),(103,1,27)):
        rect = np.ix_((np.arange(64)+top)%128,(np.arange(32)+left)%128)
        mapping[rect] = group[:,side*32:(side+1)*32]
    # Preserve fine wave crests from the middle of the original channel that
    # the tile clustering would average away. Reserve the last eight tiles.
    wave = np.asarray(image.crop((444,338,484,370)).resize((32,16),Image.Resampling.LANCZOS))
    field = wave[:,:,1].astype(int)
    water = (60+np.digitize(field,[98,108,125])).astype("uint8")
    colors.extend(palette([(40,88,128),(48,96,136),(56,120,156),(92,150,176)]))
    idx = np.asarray(sheet).reshape(248,8,8)+1
    surface = water.reshape(2,8,4,8).transpose(0,2,1,3).reshape(8,8,8)
    deep = np.array([all(colors[i]==colors[60] for i in block.ravel()) for block in idx])
    y,x = np.indices(mapping.shape)
    # Keep wave fragments adjacent. Leave quiet gaps of deep blue between them.
    patches = np.random.default_rng(7).random((64,32)) < .24
    mapping = np.where(deep[mapping] & patches[y//2,x//4],248+(x%4)+(y%2)*4,mapping)
    data = np.empty(32768,dtype="uint8")
    data[::2] = mapping.ravel()
    data[1::2] = np.vstack([idx,surface]).ravel()
    return data.tobytes(),colors


def sky(image):
    # Keep the horizon of the concept, ending just above the aqueduct.
    source = image.crop((0,0,1152,306)).resize((256,80),Image.Resampling.LANCZOS)
    rgb = np.asarray(source).astype(int)
    errors,inks,colors = [],[],[]
    for box in ((0,0,111,72),(110,0,256,64),(0,60,256,80),(152,45,256,80)):
        pal = np.array(source.crop(box).quantize(15).getpalette()[:45]).reshape(15,3)
        colors.extend([0]+palette(pal))
        diff = ((rgb[:,:,None,:]-pal)**2).sum(axis=3)
        errors.append(diff.min(axis=2).reshape(10,8,32,8).sum(axis=(1,3)))
        inks.append(diff.argmin(axis=2)+1)
    bank = np.argmin(errors,axis=0).repeat(8,0).repeat(8,1)
    pix = np.take_along_axis(np.stack(inks),bank[None,:,:],axis=0)[0]
    return (pix+16*(4+bank)).astype("uint8").tobytes(),colors


def fleet(image):
    rgb = np.asarray(image).astype(int)
    r,g,b = rgb.transpose(2,0,1)
    key = (r-g>70)&(b-g>68)&(b>135)
    cut = Image.fromarray(np.dstack([rgb,(~key)*255]).astype("uint8"))
    bank = np.zeros((256,128,4),dtype="uint8")

    def put(x,y,rect,w,h):
        bank[y:y+h,x:x+w] = np.asarray(cut.crop(rect).resize((w,h),Image.Resampling.LANCZOS))

    # Preserve the hub pivot. Frame 0 shares the nose with both banked poses.
    for i,(x,y) in enumerate(((0,64),(64,64),(0,96))):
        box = (279,35+i*256,745,256+i*256)
        put(x,y,box,64,32)
        if i==0:
            put(64,101,box,32,16)
    # One repeat spans the midpoints of neighbouring pillars.
    arch = (166,790,511,1024)
    put(0,128,arch,64,32)
    put(0,160,arch,96,32)
    put(0,192,arch,128,64)
    for x,y,w in ((64,128,12),(96,128,18),(96,160,26)):
        put(x+(32-w)//2,y,(136,923,198,1024),w,32)
    indexed = np.zeros((256,128),dtype="uint8")
    colors = []
    for start,end in ((64,128),(128,256)):
        rgba = bank[start:end]
        visible = rgba[:,:,3]>127
        q = Image.fromarray(rgba[:,:,:3][visible][:,None,:]).quantize(15)
        colors.extend([0]+palette(np.array(q.getpalette()[:45]).reshape(15,3)))
        indexed[start:end][visible] = np.asarray(q).ravel()+1
    # Piers are centered at 32, 80 and 64 pixels in the three poses.
    for y,w,h,offset in ((128,64,32,32),(160,96,32,80),(192,128,64,64)):
        indexed[y:y+h,:w] = np.roll(indexed[y:y+h,:w],offset,axis=1)
    return indexed.tobytes(),colors


def stage(root, dest):
    brief = prepare(root,scene="orbit")
    if dest.exists():
        raise ValueError("choose a new staging directory")
    manifest = dict(version=1,scene="orbit",sources={},files={},target=brief["target"])
    sources = {}
    for name,job in brief["jobs"].items():
        if not job.get("cached"):
            raise ValueError(f"missing cached {name}")
        image,info = original(Path(job["folder"]),name,job)
        if image.size != ((1152,864) if name=="vista" else (1024,1024)):
            raise ValueError("review crop layout before staging new flight artwork")
        manifest["sources"][name] = info
        sources[name] = image
    sea,water = tileset(sources["channel"])
    horizon,sunset = sky(sources["vista"])
    planes,inks = fleet(sources["fleet"])
    data = {"sea.idx":sea,"sky.idx":horizon,"fleet.idx":planes,
            "day.pal":words(water+sunset),"objects.pal":words(inks)}
    dest.mkdir(parents=True)
    for name,blob in data.items():
        ai._keep(dest/name,blob)
        manifest["files"][name] = sha(blob)
    ai._keep(dest/"pack.json",(json.dumps(manifest,indent=2)+"\n").encode())
    read(dest)
    return dict(folder=str(dest),manifest=manifest)


def read(root):
    doc = json.loads((root/"pack.json").read_text())
    brief = json.loads(BRIEF.read_text())
    if doc.get("version")!=1 or doc.get("scene")!="orbit" or doc.get("target")!=brief["target"]:
        raise ValueError("unexpected Coral Flight pack or dimensions")
    refs = set()
    for name,job in brief["jobs"].items():
        source = doc["sources"][name]
        req = dict(source["request"])
        if (source["model"]!=ai.MODEL or digest(req)!=source["request_sha256"]
                or len(source["source_sha256"])!=64):
            raise ValueError("changed flight art provenance")
        if "reference" in job:
            refs.add(req.pop("reference_sha256",""))
        if req!=dict(version=1,model=ai.MODEL,**job):
            raise ValueError("different flight art request")
    if len(refs)!=1 or len(refs.pop())!=64:
        raise ValueError("flight sheets need one common reference")
    data = {}
    for name,size in SIZES.items():
        blob = (root/name).read_bytes()
        if len(blob)!=size or sha(blob)!=doc["files"][name]:
            raise ValueError(f"changed art pack file {name}")
        data[name] = blob
    sky = np.frombuffer(data["sky.idx"],dtype="uint8").reshape(80,256)
    banks = sky>>4
    if (banks.min()<4 or banks.max()>7 or not (sky&15).all()
            or not np.array_equal(banks,banks[::8,::8].repeat(8,0).repeat(8,1))):
        raise ValueError("invalid sky tile palettes")
    sea = data["sea.idx"][1::2]
    if set(sea[-512:])!=set(range(60,64)):
        raise ValueError("wave highlights lost in conversion")
    if min(sea)<1 or max(sea)>63 or max(data["fleet.idx"])>15:
        raise ValueError("flight palette overflow")
    for name in ("day.pal","objects.pal"):
        if max(np.frombuffer(data[name],dtype="<u2"))>32767:
            raise ValueError("invalid BGR555 palette")
    atlas = np.frombuffer(data["fleet.idx"],dtype="uint8").reshape(256,128)
    poses = [atlas[y:y+32,x:x+64] for y,x in ((64,0),(64,64),(96,0))]
    if any(np.count_nonzero(a)<450 for a in poses) or len({a.tobytes() for a in poses})!=3:
        raise ValueError("missing or repeated pilot pose")
    for row,width,cx in ((128,64,32),(160,96,80),(192,128,64)):
        base = atlas[row+(63 if width==128 else 31),:width]
        if not base[cx-3:cx+3].all() or base[0]:
            raise ValueError("arch does not meet its support")
    return doc,data


def compile_flight(track,pack,blobs,uploads):
    from . import direction
    from .graphics import field
    # Mode 7 uses both halves of each word below $4000. Mode 1 BG2 uses
    # $4000 for the sky and $5800 for its map. Keep both OBJ pages intact.
    for i in (0,1):
        blobs[f"affine_{i}"] = pack["sea.idx"][i*16384:(i+1)*16384]
    sky = np.frombuffer(pack["sky.idx"],dtype="uint8").reshape(80,256)
    gfx,grid = field(sky&15,4,False)
    table = np.frombuffer(grid,dtype="<u2").copy().reshape(32,32)
    table[:10] |= (sky[::8,::8].astype("uint16")>>4)<<10
    blobs.update(sky=gfx, horizon=words(table))
    uploads.extend([("sky",0x4000),("horizon",0x5800),("viaduct",0x7000)])
    atlas = np.frombuffer(pack["fleet.idx"],dtype="uint8").reshape(256,128).copy()
    blobs["viaduct"] = tiles(atlas[128:])
    # Two sizes of broken reflections, sampled from the original pier tiles.
    y,x = np.indices((32,32))
    offset = np.rint((1+y/8)*np.sin(y*1.8)).astype(int)
    for row,col,top,left in ((0,0,128,64),(96,96,160,96)):
        pier = atlas[top:top+32,left:left+32]
        mirror = pier[31-y,(x+offset).clip(0,31)]
        mirror[np.cos(.31*x+2.6*y)<y/14-1.15] = 0
        atlas[row:row+32,col:col+32] = mirror
    sprite = bytearray(blobs["spark_0"][:4096]+tiles(atlas[64:128]))
    reflection = tiles(atlas[:32,:32])
    for j in range(4):
        sprite[j*512:j*512+128] = reflection[j*128:j*128+128]
    blobs["spark_0"] = bytes(sprite)
    c = bytearray(blobs["colors"])
    c[:256] = pack["day.pal"]
    c[320:352] = pack["objects.pal"][:32]
    c[288:320] = pack["objects.pal"][32:]
    c[416:448] = words([0]+[0x2ca2]*15)
    c[448:480] = words([0]+[0x3145+32*(i//2) for i in range(15)])
    blobs["colors"] = bytes(c)
    # A higher, cooler sea during the climb. Keep the shore lit.
    day = np.frombuffer(pack["day.pal"],dtype="<u2").astype(int)
    series = []
    for wash in range(32):
        r,g,b = [(day>>n)&31 for n in (0,5,10)]
        deep = np.clip(r-2,0,31)+32*np.minimum(31,g+2)+1024*np.minimum(31,b+4)
        channels = [((31-wash)*((day>>n)&31)+wash*((deep>>n)&31)+15)//31 for n in (0,5,10)]
        series.append(words(channels[0]+32*channels[1]+1024*channels[2]))
    blobs["grades"] = b"".join(series)
    return direction.flight(track)
