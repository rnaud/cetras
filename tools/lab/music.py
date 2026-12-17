"""Original BRR instruments and score fragments for the feature cartridges."""
import math


def instrument(partial, length=2240):
    # BRR range 10, filter 0. One-shot bell with decaying upper partials.
    data = bytearray()
    for block in range(0, length, 16):
        samples = []
        for i in range(block, block + 16):
            t = i / 12000
            a = math.tau * 330 * t
            signal = (math.sin(a) + .36*math.sin(partial*a)*math.exp(-16*t)
                      + .12*math.sin(a*3)*math.exp(-30*t))
            samples.append(round(4.5 * min(1,i/18) * math.exp(-18*t) * signal) & 15)
        data.append(0xa0 | int(block + 16 == length))
        data.extend((a << 4) + b for a,b in zip(samples[::2],samples[1::2]))
    return bytes(data)


def part(index):
    root, steps, progression = [
        (0, (0,7,12,16), (0,5,9,7)),
        (2, (0,12,7,15), (0,0,-2,3)),
        (5, (0,7,14,12), (0,-3,-5,2)),
        (3, (0,16,12,7), (0,7,5,0)),
        (-3,(0,3,7,12), (0,1,0,5)),
        (1, (0,4,9,14), (0,5,7,2)),
        (4, (0,7,12,19), (0,5,0,-2)),
        (-1,(0,12,7,10), (0,3,7,5)),
        (2, (0,7,12,14), (0,2,5,0)),
        (0, (0,4,7,16), (0,5,7,12)),
    ][index]
    hz = [round(1536 * 2**((root + shift + step)/12)) for shift in progression for step in steps]
    return "const u16 tune[]={" + ",".join(map(str, hz)) + "};"
