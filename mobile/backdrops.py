"""Generate four small, original pixel landscapes at build time, packed as BC1."""
from functools import lru_cache
from math import sin, cos, hypot
import random
import struct

WIDTH, HEIGHT = 320, 128
# Zenith, horizon, sun, atmosphere, ridges and foreground.
PALETTES = {
    'Aurora': '161645 5290CA FFF3C4 58FAD2 535B9D 263774 101F4D 060E2E',
    'Ocean': '061F57 42D6E9 E2FFFA 91F4FF 257DAF 134876 0C2B57 071636',
    'Graphite': '0F1225 A3A4BA FFFADC E2DEFF 6B6987 474962 25263F 111221',
    'Ember': '391134 FF854F FFF9A9 FF4672 A04860 762C4D 461939 1B102C',
}


def mix(a, b, t):
    return tuple(round(x + (y-x)*t) for x, y in zip(a, b))


def landscape(theme):
    sky, edge, sun, glow, *layers = [tuple(bytes.fromhex(c)) for c in PALETTES[theme].split()]
    rng = random.Random(theme)
    cx, cy = {'Aurora': (226, 48), 'Ocean': (206, 51),
              'Ember': (232, 60), 'Graphite': (222, 42)}[theme]
    radius = {'Aurora': 21, 'Ocean': 27, 'Ember': 36, 'Graphite': 22}[theme]
    water = 94
    pixels = []
    for y in range(HEIGHT):
        row = []
        for x in range(WIDTH):
            distance = hypot(x-cx, y-cy)
            color = mix(sky, edge, min(1, y / 90))
            if theme == 'Aurora':
                ribbon = 41 + 14*sin(x/36) - 12*cos(x/21)
                curtain = max(0, 1-abs(y-ribbon)/27) ** 2
                color = mix(color, glow, curtain * (0.63 + 0.09*sin(x*0.86)))
            color = mix(color, glow, 0.68 * max(0, 1-distance/(radius*2.4)) ** 1.5)
            if distance <= radius:
                color = mix(sun, glow, 0.35*(1+(y-cy)/radius))
                if theme == 'Graphite' and hypot(x-cx+9, y-cy+6) < radius:
                    color = mix(sky, edge, y/90)
                if theme == 'Ember' and y > cy and y % 5 == 0:
                    color = edge
            elif y < 63 and rng.randrange(220) == 0:
                color = mix(color, sun, rng.uniform(0.35, 1))
            if theme == 'Ocean':
                ring = hypot((x-cx)*0.97 - (y-cy)*0.24, ((y-cy)*0.97 + (x-cx)*0.24)*5)
                if (44 < ring < 52 or 56 < ring < 58) and (distance > radius or y-cy > -0.25*(x-cx)):
                    color = mix(color, sun, 0.78)
            row.append(color)
        pixels.append(row)

    for _ in range(23):
        x, y = rng.randrange(WIDTH), rng.randrange(44, 80)
        for j in range(3):
            start = max(0, x-rng.randrange(20))
            for i in range(start, min(WIDTH, x+rng.randrange(26))):
                pixels[y+j][i] = mix(pixels[y+j][i], glow, 0.34)
    for i, layer in enumerate(layers[:3]):
        phase = rng.random()*10
        for x in range(WIDTH):
            ridge = 68 + i*12 + 9*sin(phase+x/22) + 5*cos(phase+x/10) + 2*sin(x/3)
            ridge += max(0, 14-abs(x-cx)/3)
            for y in range(int(ridge) + rng.randrange(2), water):
                pixels[y][x] = layer
    for y in range(water, HEIGHT):
        depth = (y-water)/(HEIGHT-water)
        for x in range(WIDTH):
            if x % 4 == 0:
                offset = rng.randrange(-4, 5)
            color = pixels[water-1-(y-water)][min(WIDTH-1, max(0, x+offset))]
            color = mix(color, layers[1], 0.3+depth*0.55)
            if abs(x-cx+offset) < (1-depth)*12+1 and y % 3 == 0:
                color = mix(color, sun, rng.uniform(0.48, 0.94))
            pixels[y][x] = color
    for x in range(WIDTH):
        top = round(115 + 5*sin(x/23) + 3*cos(x/15) + max(0, 32-abs(x-cx)/2))
        for y in range(top, HEIGHT):
            pixels[y][x] = layers[3]
        if x < 153 or x > 271:
            height = int(9 + (abs(x-211)/5)*rng.random() + max(0, x-295))
            if x % 5 == 0:
                for dy in range(height):
                    width = int(dy * 0.09 + dy % 6 * 0.28)
                    for xx in range(max(0, x-width), min(WIDTH, x+width+1)):
                        pixels[top-height+dy][xx] = layers[3]
    return pixels


def rgb565(color):
    r, g, b = color
    return (r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)


@lru_cache(maxsize=4)
def texture(theme):
    image = landscape(theme)
    data = bytearray()
    for y in range(0, HEIGHT, 4):
        for x in range(0, WIDTH, 4):
            block = [p for row in image[y:y+4] for p in row[x:x+4]]
            lo, hi = min(block, key=sum), max(block, key=sum)
            a, b = rgb565(hi), rgb565(lo)
            if b > a:
                a, b, lo, hi = b, a, hi, lo
            colors = [hi, lo, mix(hi, lo, 1/3), mix(hi, lo, 2/3)]
            levels = list(map(sum, colors))
            selectors = 0
            if a != b:
                for i, pixel in enumerate(block):
                    intensity = sum(pixel)
                    index = min(range(4), key=lambda j: abs(intensity-levels[j]))
                    selectors |= index << (i*2)
            data.extend(struct.pack('<HHI', a, b, selectors))
    return bytes(data)
