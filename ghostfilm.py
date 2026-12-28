"""Wrong Floor | set construction, practical lighting, facial performance and VFX."""

from math import sin, cos, pi, radians, atan2, degrees
import numpy as np
from functools import lru_cache
from animations import plain, turn, skeleton, smooth, track

V = np.array
I = np.eye(3)


def tone(c, n):
    return V(c) * n


def mix(a, b, u):
    return (1 - u) * V(a) + u * V(b)


def s(f, a, b):
    return smooth((f - a) / (b - a))


oak = (0.29, 0.135, 0.047)
cocoa = (0.079, 0.027, 0.018)
steel = (0.24, 0.26, 0.31)
black = (0.008, 0.008, 0.011)
ivory = (0.84, 0.79, 0.69)
red = (0.84, 0.019, 0.012)
ice = (0.016, 0.68, 1)
indigo = (0.057, 0.076, 0.69)
bronze = (0.64, 0.298, 0.05)


class Stage:
    def __init__(self):
        self.rows = []
        self.grp = 800

    def group(self):
        self.grp += 1

    def box(self, p, d, c, M=I, e=0, g=0, r=0.045):
        self.rows.append(plain(V(p), V(d) * 0.5, M, c, e, g, self.grp, r))

    def beam(self, a, b, w, c, e=0):
        a, b = V(a), V(b)
        v = b - a
        l = np.linalg.norm(v)
        z = v / l
        x = np.cross([0, 1, 0] if abs(z[1]) < 0.97 else [1, 0, 0], z)
        x /= np.linalg.norm(x)
        self.box(
            (a + b) * 0.5,
            (w, w, l + w * 0.3),
            c,
            np.column_stack([x, np.cross(z, x), z]),
            e,
        )

    def sofa(self, n):
        B = self.box
        w = n * 0.92
        self.group()
        B([0, 0.21, -0.14], [w + 0.42, 0.25, 0.852], (0.109, 0.025, 0.018))
        B([0, 0.72, -0.47], [w, 0.91, 0.25], (0.087, 0.021, 0.012))
        for sign in (-1, 1):
            x = sign * (w / 2 + 0.155)
            B([x, 0.51, 0], [0.32, 0.56, 1.23], (0.135, 0.026, 0.014))
            B([x, 0.809, 0], [0.34, 0.075, 1.24], (0.228, 0.049, 0.023))
            for z in (-0.41, 0.44):
                B([x, 0.11, z], [0.19, 0.22, 0.18], cocoa)
        for i in range(n):
            self.group()
            x = (i - (n - 1) / 2) * 0.92
            for y, z, h, d, ang in [
                (0.39, -0.025, 0.16, 0.669, 0),
                (0.825, -0.291, 0.73, 0.226, -9),
            ]:
                M = turn([ang, 0, 0])
                p = V([x, y, z])
                clr = tone(
                    (0.285, 0.063, 0.033) if n == 3 else (0.217, 0.062, 0.027),
                    1 + 0.092 * cos(i * 4.7),
                )
                B(p, [0.907, h, d], clr, M)
                for k in (-1, 1):
                    B(
                        p + M @ [0, k * (h * 0.5 - 0.021), d * 0.5],
                        [0.894, 0.012, 0.008],
                        tone(clr, 1.4),
                        M,
                    )
                if ang:
                    for dx in (-0.22, 0.22):
                        B(
                            p + M @ [dx, 0, d * 0.5],
                            [0.037, 0.035, 0.012],
                            tone(clr, 0.54),
                            M,
                        )

    def tree(self, x, z, h=1):
        self.group()
        B = self.box
        B([x, 0.25, z], [0.59, 0.5, 0.59], (0.072, 0.099, 0.121), g=0.09)
        B([x, 0.5, z], [0.66, 0.12, 0.66], (0.15, 0.18, 0.19))
        B([x, 0.564, z], [0.57, 0.03, 0.57], cocoa)
        B([x, 0.52 + 0.42 * h, z], [0.085, 0.81 * h, 0.085], oak)
        rng = np.random.default_rng(21)
        for i in range(37):
            a = i * 2.4
            u = i / 37
            d = 0.39 * (1 - u**3)
            p = V([x + cos(a) * d, 0.75 + h * u, z + sin(a) * d])
            M = turn([rng.uniform(-50, 50), a * 57, 24 * cos(i)])
            B(
                p,
                [0.235, 0.27, 0.22],
                tone((0.138, 0.267, 0.036), rng.uniform(0.52, 1.48)),
                M,
            )

    def desk(self):
        self.group()
        B = self.box
        B([0.93, 0.94, -1.56], [2.57, 0.13, 0.65], cocoa)
        for x in (0.18, 1.67):
            for t in (-1, 1):
                self.beam(
                    [x + 0.35 * t, 0.02, -1.39],
                    [x - 0.35 * t, 0.9, -1.39],
                    0.105,
                    cocoa,
                )
        for i, c in enumerate([cocoa, ivory, red, bronze, black, (0.032, 0.23, 0.21)]):
            h = 0.46 + 0.058 * sin(2 * i)
            B([0.55 + 0.118 * i, 1 + h / 2, -1.48], [0.108, h, 0.32], c)
            for y in (1.06, 1 + h - 0.045):
                B([0.55 + 0.118 * i, y, -1.312], [0.106, 0.012, 0.015], bronze)
        B([0.56, 2.21, -1.953], [0.27, 0.119, 0.068], ivory, e=0.42)
        self.tree(-0.33, -1.37, 1.07)

    def fan(self, f):
        B = self.box
        self.group()
        B([0, 3.713, 0.51], [0.078, 0.56, 0.078], ivory)
        B([0, 3.48, 0.51], [0.32, 0.15, 0.32], steel)
        for i in range(4):
            M = turn([0, 90 * i + f * 5.6, 0])
            B(
                V([0, 3.44, 0.51]) + M @ [0.71, 0, 0],
                [1.21, 0.038, 0.23],
                ivory,
                M @ turn([9, 0, 0]),
            )
        B([0, 3.37, 0.51], [0.18, 0.08, 0.18], ivory, e=0.44)

    def painting(self):
        self.group()
        B = self.box
        B([0, 2.31, -1.905], [1.36, 1.36, 0.13], cocoa)
        B([0, 2.31, -1.831], [1.23, 1.23, 0.024], (0.43, 0.62, 0.56))
        for i, w in enumerate([4, 7, 9, 9, 9, 9, 7, 5]):
            B(
                [0, 2.63 - i * 0.096, -1.81],
                [w * 0.094, 0.097, 0.03],
                tone((1, 0.285, 0.025), 1 - i * 0.057),
            )
        B([0.032, 2.7, -1.785], [0.08, 0.14, 0.032], cocoa)
        B(
            [0.123, 2.742, -1.789],
            [0.18, 0.082, 0.036],
            (0.11, 0.29, 0.029),
            turn([0, 0, 19]),
        )
        B([-0.195, 2.47, -1.787], [0.09, 0.165, 0.02], (1, 0.67, 0.15))

    def fridge(self, x):
        B = self.box
        self.group()
        B([x, 1.05, -1.46], [1.03, 2.1, 0.88], steel)
        for y, h in [(0.68, 1.28), (1.71, 0.74)]:
            B([x, y, -0.965], [1.02, h, 0.15], (0.8, 0.81, 0.77), g=0.055)
            B([x - 0.36, y, -0.848], [0.055, 0.31, 0.065], (0.046, 0.045, 0.05))

    def tv(self, f):
        B = self.box
        self.group()
        B([0, 0.416, -1.32], [3.54, 0.78, 1.23], (0.041, 0.017, 0.013))
        for i in (-1, 0, 1):
            B([i * 1.151, 0.42, -0.685], [1.12, 0.61, 0.069], cocoa)
            B([i * 1.151, 0.58, -0.627], [0.36, 0.034, 0.04], steel)
        B([0, 0.859, -1.289], [3.69, 0.108, 1.46], (0.37, 0.217, 0.131))
        B([0, 1.78, -1.67], [3.24, 1.736, 0.21], black)
        B([0, 1.78, -1.555], [3.105, 1.608, 0.024], (0.0016, 0.001, 0.002), g=0.013)
        B([1.48, 0.946, -1.55], [0.032, 0.018, 0.013], red, e=4)
        self.group()
        M = turn([0, -22, 0])
        p = V([1.16, 0.937, -0.917])
        B(p, [0.172, 0.052, 0.43], black, M)
        for j in range(6):
            for i in (-1, 0, 1):
                B(
                    p + M @ [0.046 * i, 0.032, 0.06 * j - 0.16],
                    [0.031, 0.014, 0.034],
                    red if j == 0 and i == -1 else steel,
                    M,
                )
        self.fridge(-3.56)
        self.group()
        B([-2.308, 1.943, -1.966], [1.209, 1.997, 0.035], (0.012, 0.023, 0.055), e=0.38)
        for i in (-1, 0, 1):
            B([-2.308 + i * 0.618, 1.943, -1.917], [0.067, 2.022, 0.059], cocoa)
            B([-2.308, 1.943 + i * 0.965, -1.912], [1.278, 0.073, 0.061], cocoa)
        for i in (0, 1):
            x = 2.79 + 0.897 * i
            B([x, 1.192, -1.895], [0.879, 2.39, 0.13], oak)
            for j in (-1, 1):
                for k in (1.539, 1.992):
                    B(
                        [x + 0.196 * j, k, -1.815],
                        [0.32, 0.39, 0.038],
                        (0.035, 0.025, 0.02),
                    )
                B([x + 0.192 * j, 0.625, -1.809], [0.303, 0.92, 0.038], tone(oak, 0.69))
            B([x + 0.32 * (1 - 2 * i), 1.13, -1.751], [0.08, 0.08, 0.093], bronze)
        self.group()
        B([-4.52, 0.393, 0.94], [0.832, 0.756, 1.52], oak)
        for h in (0.08, 0.52, 0.75):
            B([-4.52, h, 0.94], [0.86, 0.069, 1.57], cocoa)
        B([-4.069, 0.514, 0.95], [0.06, 0.23, 0.146], steel)
        if 322 <= f < 361:
            self.group()
            for j in range(6):
                B([1.48, 1.95 - j * 0.29, 4.37 - j * 0.41], [1.52, 0.297, 0.419], oak)
        if 222 < f < 288 or 322 <= f < 361:
            # Five articulated digits on each hand, curling down onto the shelf.
            for sign in (-1, 1):
                self.group()
                v = s(f, 222, 245)
                u = s(f, 219, 250)
                h = s(f, 202, 233)
                ox = (
                    0.071 * sin(f * 0.12)
                    + sign * 0.418
                    + (0.026 if sign > 0 else -0.012)
                )
                oz = -2.15 - 0.103 + 0.088 + 0.9 * h + 0.22 * u + 0.146 * h
                for i in range(-2, 3):
                    x = ox + sign * i * 0.037
                    a = [x, 0.974, oz]
                    b = [x + 0.034 * i, 0.998 + 0.041 * v, oz + 0.081 * v]
                    c = [x + 0.058 * i, 0.932, oz + (0.281 - abs(i) * 0.04) * v]
                    self.beam(a, b, 0.031, (0.36, 0.235, 0.192))
                    self.beam(b, c, 0.023, (0.31, 0.184, 0.13))
                    self.beam(
                        c,
                        [c[0] + i * 0.009, 0.921, c[2] + 0.059],
                        0.016,
                        (0.095, 0.032, 0.027),
                    )

    def can(self, a, f, pov=False):
        self.group()
        B = self.box
        if not pov:
            b, _, _ = skeleton(a, f)
            contact = b["head"][0] + b["head"][1] @ [0, 0.078, 0.28]
            u = s(f, 46, 81) * (1 - s(f, 159, 175))
            p = mix(
                b["handR"][0] + [0.076, 0.027, 0.155],
                contact + [-0.058, -0.105, 0.176],
                u,
            )
            M = turn([-10 - 42 * u, 9, -7 - 6 * u])
        else:
            p = V([0.462, 0.856, 2.57])
            M = turn([-21, 9, -19])

        def at(q):
            return p + M @ q

        for j in range(8):
            N = M @ turn([0, 22.5 * j, 0])
            B(p, [0.046, 0.326, 0.224], red, N, e=0.128, g=0.038)
            for t in (-1, 1):
                B(
                    at([0, t * 0.169, 0]),
                    [0.042, 0.02, 0.202],
                    (0.76, 0.78, 0.81),
                    N,
                    g=0.19,
                )
        for y in [-0.113, 0.108]:
            B(at([0, y, 0.113]), [0.092, 0.009, 0.006], ivory, M, e=0.44)
        B(at([0, 0.184, 0.023]), [0.058, 0.009, 0.061], black, M)
        B(at([0, 0.188, -0.036]), [0.039, 0.01, 0.071], steel, M)
        # Curved white pixel lettering running along the can.
        for j, row in enumerate(
            [
                "01110111010000110",
                "10000101010001001",
                "10000101010001111",
                "10000101010001001",
                "01110111011101001",
            ]
        ):
            for i, c in enumerate(row):
                if c == "1":
                    B(
                        at([0.013 * (j - 2), 0.011 * (i - 8), 0.114]),
                        [0.014, 0.012, 0.006],
                        ivory,
                        M,
                        e=0.5,
                    )

    def face(self, a, f):
        self.group()
        B = self.box
        name = a["name"]
        b, scale, _ = skeleton(a, f)
        p, M = b["head"]

        def pix(x, y, z, w, h, d, c, e=0):
            B(p + M @ (V([x, y, z]) * scale), V([w, h, d]) * scale, c, M, e, r=0.65)

        if name == "GamerGG19":
            for t in (-1, 1):
                blink = sum(
                    max(0, 1 - abs(f - k) / 2.4) for k in [23, 65, 114, 163, 298]
                )
                if blink > 0.02:
                    pix(t * 2, 3 - blink, 4.06, 2, 2 * blink, 0.08, (0.67, 0.39, 0.25))
                pix(
                    t * 2,
                    3.16 + 0.29 * s(f, 155, 165),
                    4.56,
                    2.09,
                    0.29,
                    0.08,
                    (0.061, 0.021, 0.004),
                )
            h = 0.17 + 0.61 * s(f, 159, 174)
            pix(0, 0.5, 4.105, 1.47, h, 0.12, (0.05, 0.009, 0.008))
        elif name == "BaizG":
            # The blue hood covers the crown layer on this version of his skin.
            for side in (-1, 1):
                pix(0, 6.83, side * 4.59, 9.21, 3.19, 0.255, (0.011, 0.013, 0.02))
                pix(side * 4.58, 6.83, 0, 0.251, 3.19, 9.21, (0.011, 0.013, 0.02))
            pix(0, 8.46, 0, 9.42, 0.28, 9.42, (0.013, 0.013, 0.02))
            pix(2.04, 2.07, 4.22, 2.08, 2.17, 0.11, ivory)
            pix(1.54, 2.08, 4.35, 0.99, 2.03, 0.1, indigo, 0.4)
            pix(-2, 2.08, 4.54, 3.24, 2.27, 0.26, black)
            u = s(f, 481, 493)
            pix(-2, 2.03, 4.704, 2.4, 1.48, 0.082, ice, 0.39 + 2.1 * u)
            pix(-1.16, 2.43, 4.76, 0.43, 0.38, 0.05, ivory, 1.22)
            for t in (-1, 1):
                pix(t * 3.8, 7.6, 4.65, 0.52, 0.55, 0.25, black)
            o, T = b["torso"]
            B(
                o + T @ [0, 0.366, 0.014],
                [0.528, 0.716, 0.319],
                (0.014, 0.067, 0.645),
                T,
                r=0.56,
            )
            for t in (-1, 1):
                B(
                    o + T @ [t * 0.066, 0.509, 0.189],
                    [0.023, 0.232, 0.018],
                    (0.011, 0.016, 0.044),
                    T,
                    r=0.48,
                )
                for k in ("armR", "armL"):
                    if t == 1:
                        q, A = b[k]
                        B(
                            q + A @ [0, -0.06, 0],
                            [0.289, 0.39, 0.29],
                            (0.024, 0.094, 0.78),
                            A,
                            r=0.48,
                        )
                        q, A = b["fore" + k[-1]]
                        B(
                            q + A @ [0, -0.182, 0],
                            [0.286, 0.371, 0.286],
                            (0.02, 0.074, 0.63),
                            A,
                            r=0.54,
                        )
                        q, A = b["shin" + k[-1]]
                        B(
                            q + A @ [0, -0.31, 0.02],
                            [0.273, 0.135, 0.32],
                            ivory,
                            A,
                            r=0.58,
                        )
        elif name in ("AaizG", "MaizG", "Lexion"):
            if name == "MaizG":
                u = s(f, 733, 743)
                color = indigo
            elif name == "AaizG":
                u = s(f, 663, 676)
                color = red
            else:
                u = s(f, 576, 586)
                color = red
            for t in (-1, 1):
                z = 4.09
                if u < 1:
                    pix(t * 2, 3 - u, z, 2, 2 * (1 - u), 0.08, (0.79, 0.53, 0.355))
                    pix(
                        t * 2, 2.83 - 1.69 * (1 - u), z + 0.07, 2.14, 0.23, 0.123, black
                    )
                if u > 0.02 and (t > 0 or name != "Lexion"):
                    pix(
                        t * 1.54,
                        1 + u,
                        z + 0.045,
                        0.98,
                        1.96 * u,
                        0.085,
                        color,
                        0.23 + 1.1 * u,
                    )
                    pix(
                        t * 1.54 - 0.22,
                        1 + 1.59 * u,
                        z + 0.1,
                        0.23,
                        0.27 * u,
                        0.051,
                        ivory,
                        1.36,
                    )
            if name == "MaizG":
                for t in (-1, 1):
                    for x in (1, 3.5):
                        pix(
                            t * x,
                            8.12,
                            4.135,
                            0.82,
                            0.92,
                            0.7,
                            (0.98, 0.63, 0.115),
                            0.27,
                        )

    def stair(self, f):
        B = self.box
        self.group()
        for j in range(6):
            B([0, 0.13 + 0.132 * j, -0.52 + 0.349 * j], [9.96, 0.16, 0.353], oak)
        B([0, 0.336, 1.237], [9.96, 0.674, 0.319], tone(oak, 0.61))
        # Extend the climbing hands with jointed fingers that fold over the stair lip.
        if 365 <= f < 384:
            u = s(f, 362, 380)
            lift = s(f, 366, 375) * s(f, 385, 377)
            for sign in (-1, 1):
                x = 0.54 + 0.04 * sin(0.13 * f) + sign * (0.386 + 0.23 + 0.06 * lift)
                y = (
                    0.32 * 1.13
                    - 1.72
                    + 1.29 * u
                    + 1.14 * 1.35 * lift * (0.87 + 0.19 * sign)
                )
                z = -0.8 + 0.5 * u + 0.09 + 0.47 + 0.47 * lift
                for k in range(-2, 3):
                    a = V([x, y, z])
                    b = a + [k * 0.056, 0.107 * lift, 0.062]
                    c = b + [k * 0.035, 0.083 * lift - 0.016 * abs(k), 0.071]
                    self.beam(a, b, 0.021, (0.25, 0.128, 0.06))
                    self.beam(b, c, 0.016, (0.206, 0.084, 0.045))
        # Stairwell soffit, side wall and handrail.
        B([0, 2.85, -0.37], [9.9, 0.201, 3.18], oak)
        for j in range(18):
            B(
                [0, 2.734, -1.79 + 0.173 * j],
                [9.88, 0.055, 0.167],
                tone(oak, 1 + 0.12 * sin(j * 48)),
            )
        for j in range(14):
            B(
                [1.74, 0.095 + 0.2 * j, -0.189],
                [0.17, 0.193, 3.571],
                tone(oak, 1 + 0.12 * sin(j * 64)),
            )
        for j in range(5):
            B([-1.1, 0.408 + 0.137 * j, -0.57 + j * 0.35], [0.066, 0.71, 0.066], cocoa)
        self.beam([-1.1, 0.76, -0.57], [-1.1, 1.32, 0.83], 0.09, cocoa)
        for z in (-1.04, 0.42):
            B([0.92, 2.672, z], [0.423, 0.1, 0.423], cocoa)
            B([0.92, 2.604, z], [0.286, 0.053, 0.286], ivory, e=3)


def apparition(result, item, f):
    if item.get("performance")=="vacuum":
        import cola_fx
        return cola_fx.warp(result,item,f)
    # Continuous skin weights on the Verity surface. Vertices at a seam get identical motion.
    q = result[:, :9].copy().reshape(-1, 3)
    x, y, z = q.T.copy()

    def weight(t):
        u = np.clip(t, 0, 1)
        return u * u * (3 - 2 * u)

    hand = weight(
        (abs(x) - 0.121 - 0.069 * weight((1.07 - y) / 0.52)) / 0.043
    ) * weight((1.46 - y) / 0.54)
    neck = weight((y - 1.54) / 0.22)
    if item["performance"] == "screen":
        h = s(f, 202, 233)
        u = s(f, 219, 250)
        v = s(f, 249, 283)
        pitch = 1.36 - 1.07 * v + 0.035 * sin(f * 0.38)
        q[:, 0] = (
            x * 1.8 + neck * (0.09 + 0.042 * sin(0.19 * f)) + 0.071 * sin(f * 0.12)
        )
        q[:, 1] = (
            0.94
            + (y - 1.43) * 1.38
            + 0.167 * u
            + 0.098 * v
            + neck * ((y - 1.68) * (cos(pitch) - 1) - z * sin(pitch))
            - 0.18 * (1 - h)
        )
        q[:, 1] = q[:, 1] * (1 - hand) + hand * (
            0.936 + 0.29 * (y - 0.28) + 0.044 * np.sin(0.34 * f + x * 7) * (1 - u)
        )
        q[:, 2] = (
            -2.15
            + 0.18 * (y - 1)
            + z
            + weight((y - 0.97) / 0.58) * (0.03 + 0.74 * u + 0.16 * v)
            + hand * (0.9 * h + 0.22 * u + 0.52 * (0.68 - y) * h)
            + neck * ((y - 1.68) * sin(pitch) - z * (1 - cos(pitch)))
        )
        q[:, 2] = np.minimum(
            q[:, 2], -1.63 + np.maximum(weight((y - 1.12) / 0.38), hand) * 1.39
        )
        q[:, 1] += hand * 0.029
        q[:, 0] -= np.sign(x) * 0.116 * hand
        q[:, 1] += weight((y - 1.10) / 0.28) * weight((1.66 - y) / 0.26) * 0.115
        q[:, 2] += weight((y - 1.09) / 0.34) * weight((1.67 - y) / 0.19) * 0.096
    else:
        u = s(f, 362, 380)
        side = np.sign(x)
        lift = s(f, 366, 375) * s(f, 385, 377)
        q[:, 0] = (
            0.54
            + x * 1.28
            - 0.15 * neck
            + 0.04 * sin(0.13 * f)
            + side * hand * (0.23 + 0.06 * lift)
        )
        q[:, 1] = (
            y * 1.13
            - 1.72
            + 1.29 * u
            + neck * x * 0.89
            + hand * (1.46 - y) * 1.35 * lift * (0.87 + 0.19 * side)
        )
        q[:, 2] = -0.8 + 0.5 * u + z + hand * (0.47 + 0.47 * lift)
    result[:, :9] = q.reshape(-1, 9)
    return result


def lightset(f):
    if 118 <= f < 154 or 178 <= f < 288 or 322 <= f < 361:
        if 118 <= f < 126 or 132 <= f < 138 or 144 <= f < 150:
            return [[-2, 2.5, 0, 0.14, 0.21, 0.42, 4]]
        pulse = 0.97 + 0.051 * sin(f * 1.659)
        return [
            [-0.93, 3.04, -1.2, 14 * pulse, 0.27, 0.11, 7],
            [2.29, 2.8, 1.46, 22, 0.42, 0.21, 8],
            [-3.62, 1.77, 1.94, 30, 0.55, 0.23, 9],
            [0, 1.06, -1.45, 2, 0.012, 0.002, 2.1],
        ]
    if f < 322:
        warm = 1.0 if f < 118 else 0.49
        return [
            [0.76, 3.23, -0.72, 9 * warm, 6.31 * warm, 3.6 * warm, 6],
            (
                [-1.36, 2.08, 2.34, 2.25, 2.85, 3.45, 5.7]
                if f < 118
                else [-1.74, 2.51, 2.29, 10, 0.65, 0.16, 7]
            ),
            [-1.43, 1.8, -1.36, 4, 2.58, 1.2, 3.6],
        ]
    if f < 385:
        return [
            [0.76, 2.48, 0.26, 4.3, 3.3, 1.86, 6],
            [-2, 2.52, 2.12, 5.9, 4.3, 2.87, 6],
        ]
    power = s(f, 399, 401)
    return [
        [-0.36, 3.15, -0.99, 13 - 10 * power, 9 - 7 * power, 5.15 - 4 * power, 6],
        [
            1.3,
            3.24,
            2.12,
            1.6 + 5.46 * power,
            1.04 + 4.51 * power,
            0.86 + 3.46 * power,
            7,
        ],
        [-2.83, 2.29, 0.15, 2, 1.54, 0.88, 4.4],
        [-1.62, 1.68, 3.39, 3.3 * power, 3.35 * power, 4.1 * power, 6.8],
    ]


def build(p, f):
    stage = Stage()
    if f < 118 or 154 <= f < 178 or 288 <= f < 322:
        stage.sofa(3)
        stage.fan(f)
        stage.desk()
    elif f < 361:
        stage.tv(f)
        if 142 <= f < 154:
            stage.can(None, f, True)
    elif f < 385:
        stage.stair(f)
    else:
        stage.sofa(6)
        stage.fan(f)
        stage.painting()
        stage.tree(-3.44, -0.38, 1.47)
        stage.tree(3.38, -0.24, 1.4)
        stage.fridge(-3.79)
    for a in p["actors"]:
        if a["from"] <= f < a["until"] and visible(a, f):
            if a["name"] == "GamerGG19" and "can" not in getattr(p.get("_v7"), "objects", {}):
                stage.can(a, f)
            if a["name"] != "Escape" and not a.get("_face7"):  # a v7 face has one owner
                stage.face(a, f)
    return stage.rows, lightset(f)


def scenery(p, f):
    """Set pieces only, for camera occlusion tests."""
    stage = Stage()
    if f < 118 or 154 <= f < 178 or 288 <= f < 322 or f >= 385:
        stage.sofa(3 if f < 385 else 6)
    return stage.rows


def visible(a, f):
    return a["name"] != "GamerGG19" or not (
        118 <= f < 154 or 178 <= f < 295 or 303 <= f < 310 or 318 <= f < 322
    )


def edge_light(hdr, depth, f, focus):
    """Screen-space rim over foreground silhouettes, in scene linear light."""
    if 118 <= f < 154 or 178 <= f < 227 or 322 <= f < 361:
        return
    w = depth.shape[1]
    n = max(1, round(w * 0.0027))
    mask = np.zeros_like(depth)
    for ax, shift, v in [(1, n, 1), (0, n, 0.84), (1, -n, 0.44)]:
        delta = np.roll(depth, shift, axis=ax) - depth
        np.maximum(mask, np.clip((delta - 0.18) * 2.2, 0, 1) * v, out=mask)
    mask[:n] = mask[-n:] = 0
    mask[:, :n] = mask[:, -n:] = 0
    mask *= np.clip((focus + 0.68 - depth) * 2.3, 0, 1)
    if 227 <= f < 288:
        color = (2.1, 0.022, 0.009)
    elif 154 <= f < 322:
        color = (0.81, 0.245, 0.126)
    elif 361 <= f < 385:
        color = (0.15, 0.08, 0.035)
    elif 385 <= f < 401:
        color = (0.098, 0.061, 0.022)
    else:
        color = (0.66, 0.54, 0.39) if f < 118 else (0.43, 0.451, 0.57)
    for k, level in enumerate(color):
        hdr[..., k] += mask * level


# Vector decal art for the five bass hits, supersampled and then reduced to
# output resolution. No emoji font or external image lookup is required.
from PIL import Image, ImageDraw, ImageFilter


@lru_cache(2)
def badge(cold):
    m = 8
    art = Image.new("RGBA", (128 * m, 128 * m))
    d = ImageDraw.Draw(art)

    def oval(x, y, w, h, c):
        d.ellipse(tuple(int(v * m) for v in (x - w, y - h, x + w, y + h)), fill=c)

    def rect(a, b, x, y, c, r=1):
        d.rounded_rectangle(tuple(int(v * m) for v in (a, b, x, y)), int(r * m), fill=c)

    def line(v, c, w):
        d.line(
            [(int(x * m), int(y * m)) for x, y in v],
            fill=c,
            width=int(w * m),
            joint="curve",
        )

    def ball(x, y, w, h, dark, pale):
        for j in range(100):
            k = j / 100
            col = tuple(round(a + (b - a) * k**0.66) for a, b in zip(dark, pale))
            oval(x - w * k * 0.19, y - h * k * 0.39, w * (1 - k), h * (1 - k), col)

    ink = (22, 20, 34)
    shadow = (121, 129, 148)
    porcelain = (255, 255, 255)
    if cold:
        ball(64, 62, 55, 54, (31, 72, 219), (160, 236, 255))
        for x in (46, 82):
            ball(x, 51, 7, 10, (25, 34, 79), (31, 31, 56))
            oval(x - 2, 48, 1.7, 2.2, porcelain)
        rect(22, 65, 106, 93, (11, 44, 98), 12)
        rect(26, 69, 102, 89, (209, 246, 255), 9)
        for x in range(36, 100, 10):
            line([(x, 69), (x, 90)], (76, 119, 179), 1.7)
        line([(26, 79), (102, 79)], (76, 119, 179), 2)
        for x, h, w in [
            (33, 14, 5),
            (46, 23, 4),
            (60, 11, 5),
            (78, 29, 6),
            (91, 18, 4),
        ]:
            d.polygon(
                [
                    (x * m, 91 * m),
                    ((x + w) * m, (91 + h) * m),
                    ((x + 2 * w) * m, 91 * m),
                ],
                fill=(133, 243, 255),
            )
            line([(x + 2, 93), (x + w, 88 + h)], porcelain, 1.3)
    else:
        for side in (-1, 1):

            def pt(x, y):
                return (64 + side * x, y)

            line([pt(-43, 18), pt(43, 108)], shadow, 14)
            line([pt(-43, 17), pt(43, 107)], (222, 226, 238), 10)
            for x, y in [(-43, 17), (43, 107)]:
                for dx in (-4, 4):
                    ball(*pt(x + dx, y - dx), 8.2, 8.2, shadow, porcelain)
        rect(40, 72, 88, 107, shadow, 8)
        ball(64, 54, 44, 42, (137, 142, 162), porcelain)
        rect(38, 68, 90, 94, (213, 217, 229), 8)
        for x in (46, 82):
            oval(x, 63, 15.4, 16.5, porcelain)
            ball(x, 61, 15, 15.4, (53, 50, 64), (3, 3, 10))
        for side in (-1, 1):
            oval(64 + side * 2.2, 79, 3.1, 5.5, ink)
        for x in range(44, 86, 8):
            rect(x, 91, x + 6.9, 104, (241, 243, 247), 2.4)
            rect(x + 0.7, 92, x + 5.1, 101, porcelain, 2)
    out = Image.new("RGBA", art.size)
    glow = (
        art.getchannel("A")
        .filter(ImageFilter.GaussianBlur(2.8 * m))
        .point(lambda v: v * 0.62)
    )
    out.putalpha(glow)
    out.alpha_composite(art)
    return out


hits = [
    (400, 445, 0.81, 0.22),
    (492, 537, 0.211, 0.186),
    (587, 631, 0.826, 0.216),
    (678, 724, 0.17, 0.228),
    (772, 809, 0.833, 0.218),
]


def finish(im, f, clean=False):
    """`f` is source time. Cue logic uses the source frame, so 60 fps repeats a cue instead of doubling or drifting."""
    f = int(f + 1e-6)
    w, h = im.size
    if f == 0:
        return Image.new("RGB", im.size)
    if 118 <= f < 154:
        src = np.asarray(im)
        a = src.copy()
        for j in range(h):
            offset = int(
                w
                * 0.011
                * (sin(j * 482 / h + f * 49) + sin(j * 1.8 + f * 77))
                * (0.26 + 0.74 * abs(sin(f * 0.36)))
            )
            a[j] = src[j][np.clip(np.arange(w) - offset, 0, w - 1)] if clean else np.roll(src[j], offset, axis=0)
        im = Image.fromarray(a)
    for peak, end, row, size in hits:
        t = f - peak
        if not -1 <= t < end - peak:
            continue
        if -1 <= t <= 4:
            strength = (0.16, 1, 0.63, 0.28, 0.14, 0.05)[t + 1]
            zoom = 1 + 0.087 * strength
            a = w * (1 - 1 / zoom) * 0.5
            im = im.resize((w, h), Image.Resampling.BICUBIC, box=(a, a, w - a, h - a))
            n = max(1, int(strength * h * 0.066))
            # Vertical shutter drag on the beat.
            pil = np.asarray(im)
            line = np.pad(pil, ((n + 1, n), (0, 0), (0, 0)), mode="edge").cumsum(
                0, dtype=np.uint32
            )
            smear = Image.fromarray(
                ((line[n * 2 + 1 :] - line[: -2 * n - 1]) // (2 * n + 1)).astype(
                    np.uint8
                )
            )
            im = Image.blend(im, smear, 0.81 * strength)
            im = Image.blend(
                im, Image.new("RGB", im.size, (249, 237, 221)), 0.115 * strength
            )
        if t >= 1:
            k = round(size * w * (1 + 0.174 * np.exp(-t * 0.32) * cos(t * 0.71)))
            decal = badge(peak == 492).resize((k, k), Image.Resampling.LANCZOS)
            im = im.copy()
            im.paste(decal, ((w - k) // 2, int(h * row - k / 2)), decal)
        break
    return im
