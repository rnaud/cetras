"""Native camera checks, matching the previous CPU update to latched OAM."""
import json
import struct
from . import direction


def owners(number):
    groups = {"score":range(30,36), "hint":range(48,74), "award":range(74,82),
              "cue":range(40,45)}
    if number == 7:
        groups.update(plane=range(12), ring=range(12,28), shadow=[82], clouds=range(83,90),
                      wake=range(90,95), deck=range(96,112), piers=range(112,124), water=range(124,128))
    else:
        groups.update(tower=range(3), train=[40,45,46,47,108], airship=[82],
                      reflection=[83,84,85,86,109], gulls=range(90,96))
    return {slot:label for label, slots in groups.items() for slot in slots}


def xy(oam, slot):
    sign = (oam[512+slot//4] >> (2*(slot%4)))&1
    return oam[slot*4]-256*sign, oam[slot*4+1]


def inspect(number, shot, state, painted=False):
    rows = state["peek_hits"]
    track = direction.sample(shot)
    gates = direction.flight(track) if number == 7 else None
    count = contacts = 0
    errors, path = [], []
    for before, after in zip(rows,rows[1:]):
        t = struct.unpack("<30H",bytes.fromhex(before["peeks"][0]["bytes_hex"]))
        if t[13] != 1 or t[5]:
            continue
        count += 1
        index = t[3]&511
        frame = after["frame"]
        oam = bytes.fromhex(after["peeks"][1]["bytes_hex"])
        lift, wash, pan, span = (track[name][index] for name in ("lift","wash","pan","span"))
        if (t[9], t[10], t[23]) != (lift,wash,span):
            errors.append((frame,"direction"))
        if number == 7:
            phase = t[3]&1023
            k = phase&127
            lean = t[27]-4
            center = gates["gate_x"][phase]+((lean*gates["gate_shift"][phase])>>4)
            center = max(17,min(239,center))
            y = gates["gate_y"][phase]
            if abs(lean)>4 or (t[26],t[29]) != (center,y):
                errors.append((frame,"projection"))
            if painted:
                origin = t[25]-32
                tile = 136 if lean < -1 else (192 if lean>1 else 128)
                if (xy(oam,0)!=(origin,152) or xy(oam,1)!=(origin+32,152)
                        or oam[2]!=tile or oam[6]!=tile+4):
                    errors.append((frame,"banked pilot"))
                if span:
                    # Match the center of each support to the edge of its arch.
                    # At span 26 the deck has passed overhead and the piers exit.
                    bottom = xy(oam,104 if span>=18 else 96)[1]
                    if span<9:
                        supports = (32,96,160,224)
                    elif span<18:
                        supports = (80,176)
                    else:
                        supports = (64,192)
                    if span<26:
                        for i,cx in enumerate(supports):
                            slot = 112+i*(6 if span>=18 else 1)
                            if xy(oam,slot)!=(cx-16,(bottom+32)&255):
                                errors.append((frame,"pier attachment"))
                            depth = 1 if span<9 else (2 if span<18 else 3+((span-18)>>2))
                            rx,ry = xy(oam,124+i)
                            if abs(rx+16-cx)>1 or ry!=xy(oam,slot)[1]+32*depth:
                                errors.append((frame,"pier reflection"))
                if lift<15 and xy(oam,82)!=(origin+28+lift,173+lift):
                    errors.append((frame,"shadow"))
            elif xy(oam,0) != (t[25]-8,152) or xy(oam,10) != (t[25]+8,160-(lean>>1)):
                errors.append((frame,"pilot"))
            if k <= 104:
                radius = gates["gate_radius"][phase]
                if (xy(oam,12) != (center-4,y-4+radius) or
                    xy(oam,20) != (center-4,y-4-radius)):
                    errors.append((frame,"ring"))
            if k == 104:
                contacts += 1
                if y != direction.CONTACT or t[22] != (2 if abs(center-t[25])<=6 else
                                                        int(abs(center-t[25])<=19)):
                    errors.append((frame,"contact"))
        else:
            if t[29] != 128+pan or xy(oam,40) != ((t[25]-16)&255,133):
                errors.append((frame,"train"))
            if span and -31 <= pan <= 255 and xy(oam,0) != (pan,68-(lift>>1)):
                errors.append((frame,"tower"))
            if painted:
                if span and -31 <= pan <= 255 and xy(oam,2)!=(pan,132-(lift>>1)):
                    errors.append((frame,"lamp base"))
                wrapped = False
                for i,slot in enumerate((40,45,46,47)):
                    x = (t[25]-16-32*i)&255
                    y = xy(oam,83+i)[1]
                    gap = abs(x-pan)
                    gap = min(gap,256-gap)
                    ink = 1 if not span else 1+sum(gap<=edge for edge in (64,40,18))
                    car = oam[4*slot+2:4*slot+4]
                    mirror = oam[4*(83+i)+2:4*(83+i)+4]
                    if (xy(oam,slot)!=(x,133) or car[0]!=128+4*i or car[1]&15!=ink*2
                            or xy(oam,83+i)[0]!=x or not 205<=y<=209
                            or mirror[0]!=car[0] or mirror[1]&15!=11):
                        errors.append((frame,"coach or reflection",i))
                    if x>224:
                        wrapped = True
                        if (xy(oam,108)!=(x-256,133) or xy(oam,109)!=(x-256,y)
                                or oam[434:436]!=car or oam[438:440]!=mirror):
                            errors.append((frame,"coach wrap",i))
                if not wrapped and min(xy(oam,i)[1] for i in (108,109))<224:
                    errors.append((frame,"stray coach"))
        if not (index&31):
            path.append(dict(frame=frame, phase=t[3], lift=lift, wash=wash, pan=pan,
                             span=span, position=t[25], target=t[26]))
    return dict(ok=count>0 and not errors, checked_updates=count, contacts=contacts,
                errors=errors[:6], samples=path)


def stress(number, shot, folder, symbol, painted=False):
    import native
    from play import inputs
    from review import peak_sprites
    # The HUD stays visible. Cross the loop seam and hold a direction through
    # a pause during the climb. The launch frame itself has neutral steering.
    cases = [("left",["left"]), ("level",[]), ("right",["right"])] if number==7 else [
        ("full speed",[]),("stop",["b"])]
    results = []
    for name, buttons in cases:
        moves = [(40,["b"]),(41,[]),(44,buttons),(190,buttons+["start"]),
                 (191,buttons),(199,buttons+["start"]),(200,buttons)]
        case = dict(frames=600,p1=[dict(frame=f,buttons=b) for f,b in moves],p2=[],checks=[])
        sym = folder/"game.sym"
        native.run([native.LUNA,"state",folder/"game.sfc","--until-frame","600",
                    "--peek-at",symbol(sym,"WaitForVBlank"),
                    "--peek",symbol(sym,"probe")+":3c","--peek","OAM:0:220",
                    "--peek-at-out",folder/"hits.csv","--out",folder/"state.json",*inputs(case)])
        state = json.loads((folder/"state.json").read_text())
        motion = inspect(number,shot,state,painted)
        hits = [h for h in state["peek_hits"] if h["frame"]>=41]
        peaks = peak_sprites(hits,owners(number))
        last = struct.unpack("<30H",bytes.fromhex(hits[-1]["peeks"][0]["bytes_hex"]))
        ok = (motion["ok"] and last[3]>=512 and len(hits)==559 and not last[4] and
              not any(p["possible_overflow"] for p in peaks.values()))
        results.append(dict(name=name,replay=case,ok=ok,missed=last[4],phase=last[3],
                            sprites=peaks,view=motion))
    return results
