"""Bake collision coordinates from the same paths that feed the PPU."""
from math import sin, tau
from .raster import bend, coast, aperture

HINTS = [
    ("TAP TO HOP", "HOLD TO LEAP", "EARLY", "JUMP AGAIN"),
    ("B DRIFT", "BEND LEFT", "BEND RIGHT", "BEST GHOST"),
    ("HOLD FOR BITE", "RELEASE OR WAIT", "RELEASE BIG FISH", "TOO LATE"),
    ("FOCUS", "RELEASE ON MOON", "TOO SOON", "OUT OF FRAME"),
    ("STEER TO GAP", "HOLD B TO HOVER", "JET TOO HOT", "HOVER EMPTY"),
    ("HOLD B TO BRAKE", "RELEASE TO GO", "SHORT STOP", "OVERSHOT"),
    ("LEFT", "B", "RIGHT", "WRONG NOTE"),
    ("STEER TO GATE", "BOOST", "LEFT", "RIGHT"),
    ("FOLLOW THE STAR", "IN SHADOW", "B CATCH", "LOST STAR"),
    ("ALIGN AND HOLD B", "RELEASE TO LINK", "ALIGN BOTH", "KEEP HOLDING"),
]


def flight():
    # Integer projection in screen pixels. Freeze the world-space gate at
    # the route's upcoming crossing, slide it toward the plane as depth falls.
    xs, ys = [], []
    for phase in range(1024):
        k = phase & 127
        meet = phase + 104 - k
        row = ((-3*meet-106) & 1023) // 8
        wx = 8*coast(row)+4+(-4,-40,32,-28)[(phase >> 7) & 3]
        bank = round(16*sin((phase >> 1)*tau/128))
        depth = max(80,106+3*(104-k))
        y = max(47,min(191,round(19100/depth)-12))
        dx = wx - (512+3*bank) - (y-256)*2*bank/256
        x = round(128 + dx*(y+12)/132)
        xs.append(max(17,min(239,x)))
        ys.append(y)
    return xs,ys


def track():
    # Four approaches relative to the bent stripe. The target moves with the road.
    centers = []
    for t in range(384):
        k = t % 96
        row = 58 + k + k//2
        offset = (30, -32, 59, 28)[t//96]
        stripe = bend(row, (t >> 2)*tau/32) if row >= 127 else 0
        # Grow the lane separation as the marker leaves the horizon.
        centers.append(128 - stripe + round(offset*min(1, row/184)))
    return centers


def eclipse():
    # Sample the actual day/night interval along the player's collection line.
    return list(zip(*(aperture(110,t*tau/32) for t in range(32))))


def tables(number):
    if number == 1:
        return dict(racing=track())
    if number == 7:
        x,y = flight()
        # Q4 pixels per steering step. M7A scales X by 132/(y+12).
        shift = [round(16*(168-row)*(row+12)/(8*132)) if i<=104 else 0
                 for i,row in enumerate(y[:128])]
        return dict(gate_x=x,gate_y=y,gate_shift=shift)
    if number == 8:
        l,r = eclipse()
        return dict(sun_left=l,sun_right=r)
    return {}
