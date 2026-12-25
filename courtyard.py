"""Shared station layout for Aftershock and the native HDR dimension."""

import random


def layout():
    rng = random.Random(765)
    ops = []

    def block(a, b, m):
        ops.append(dict(op="fill", at=a, to=b, block=m))

    def put(x, y, z, m):
        block([x, y, z], [x, y, z], m)

    # a courtyard at a hillside railway station
    block([-29, -3, -16], [28, -1, 36], "concrete")
    block([-12, -1, -11], [11, -1, 4], "sod")
    block([-3, -1, -3], [2, -1, 2], "soil")
    block([-12, 0, -9], [11, 1, -5], "soil")
    for z in range(-9, 4):
        for x in [-9, -8, -7, -6, -5, -4, 3, 4, 5, 6, 7, 8]:
            height = rng.randint(0, 1) if abs(x + 0.5) > 4 else 0
            block([x, 0, z], [x, height, z], "soil")
            if abs(x + 0.5) > 4 and rng.random() < 0.76:
                put(x, height + 1, z, rng.choice(["leaf1", "leaf2"]))
    for x in range(-10, 10):
        if x in [-3, -2, -1, 0, 1, 2]:
            put(x, 0, -4, "soil")
        if rng.random() < 0.77:
            block([x, 2, -6], [x, rng.randint(2, 3), -6], "leaf1")
    for z in [4, 5, 13, 14, 22, 23]:
        block([-24, -1, z], [24, -1, z], "tile")
    block([-11, -1, 6], [10, -1, 12], "tar")
    for x in [-9, -4, 3, 8]:
        block([x, -1, 6], [x, -1, 12], "iron")
    for x in [-10, -6, 4, 8]:
        block([x, -1, 9], [x + 1, -1, 9], "yellow")
    for x in [-12, 11]:
        block([x, 0, -7], [x, 0, 19], "sandstone")
        for z in range(-7, 22, 5):
            block([x, 1, z], [x, 8, z], "trim")
            block([x - 1, 6, z], [x + 1, 7, z], "rust")
            put(x, 5, z + 1, "warm")
    for z in [-12, 21]:
        block([-27, 0, z], [26, 14, z + 1], "sandstone")
        for y in [1, 6, 11]:
            block([-25, y, z - 1], [25, y + 2, z + 2], "glass1")
            block([-25, y + 3, z - 2], [25, y + 3, z + 3], "rust")
            for x in range(-25, 26, 4):
                block([x, y, z - 1], [x, y + 2, z + 2], "trim")
                if rng.random() < 0.16:
                    put(x + 1, y + 2, z + (-1 if z > 0 else 2), "warm")
    for x in (-18, 17):
        block([x, 0, -12], [x, 16, 22], "sandstone")
        for y in (3, 8, 13):
            block([x - 1, y, -12], [x + 1, y + 1, 22], "glass1")
            block([x - 2, y + 2, -12], [x + 2, y + 2, 22], "ochre")
    for z in [-8]:
        for x in [-8, -5, 5, 8]:
            block([x, 0, z], [x, 5, z], "trim")
            for i in range(4):
                u, v = x + rng.choice([-1, 0, 1]), z + rng.choice([-1, 0, 1])
                h = rng.randint(4, 7)
                block(
                    [u - 1, h, v - 1],
                    [u + 1, h + 1, v + 1],
                    rng.choice(["leaf1", "leaf2"]),
                )
    return ops
