"""Danger Animation v6.0 • Two Brand-New Built-In Shaders (CineGlow 6.0 & CelForge 6.0) + ACES Color Grading LUTs.

Both shaders run natively on HDR + depth buffers with zero external ZIP dependencies,
and include companion GLSL 330 reference implementations in shaders/.
"""

import numpy as np
from PIL import Image, ImageFilter

# ------------------------------------------------------------------ 8 Pro Cinematic Color Grading Presets
GRADES = {
    "blockbuster": dict(
        exposure=1.06, contrast=0.22, saturation=1.08, vibrance=0.14, halation=0.22,
        splitShadow=[-0.028, 0.014, 0.044], splitHigh=[0.048, 0.020, -0.024],
        vignette=0.48, grain=0.014, bloom=0.22,
    ),
    "kodak_2383": dict(
        exposure=1.04, contrast=0.26, saturation=1.02, vibrance=0.10, halation=0.38,
        splitShadow=[-0.018, 0.010, 0.032], splitHigh=[0.040, 0.028, -0.012],
        vignette=0.52, grain=0.022, bloom=0.18,
    ),
    "storm_slate": dict(
        exposure=1.02, contrast=0.20, saturation=0.88, vibrance=0.18, halation=0.18,
        splitShadow=[-0.026, 0.008, 0.042], splitHigh=[0.024, 0.016, 0.005],
        vignette=0.50, grain=0.014, bloom=0.20,
    ),
    "blade_cyber": dict(
        exposure=1.08, contrast=0.28, saturation=1.22, vibrance=0.24, halation=0.30,
        splitShadow=[-0.034, 0.022, 0.052], splitHigh=[0.058, -0.010, 0.036],
        vignette=0.55, grain=0.018, bloom=0.32, streak=0.35,
    ),
    "anime_sakuga": dict(
        exposure=1.12, contrast=0.24, saturation=1.24, vibrance=0.28, halation=0.16,
        splitShadow=[-0.012, 0.006, 0.028], splitHigh=[0.034, 0.022, 0.012],
        vignette=0.34, grain=0.006, bloom=0.28,
    ),
    "aftershock_noir": dict(
        exposure=0.98, contrast=0.34, saturation=0.35, vibrance=0.25, halation=0.26,
        splitShadow=[-0.015, -0.005, 0.018], splitHigh=[0.045, -0.012, -0.015],
        vignette=0.64, grain=0.026, bloom=0.24,
    ),
    "golden_sunset": dict(
        exposure=1.10, contrast=0.16, saturation=1.15, vibrance=0.18, halation=0.32,
        splitShadow=[-0.010, 0.006, 0.026], splitHigh=[0.062, 0.030, -0.022],
        vignette=0.40, grain=0.012, bloom=0.28,
    ),
    "bleach_bypass": dict(
        exposure=1.05, contrast=0.38, saturation=0.48, vibrance=-0.10, halation=0.15,
        splitShadow=[-0.010, 0.004, 0.012], splitHigh=[0.018, 0.018, 0.014],
        vignette=0.58, grain=0.028, bloom=0.16,
    ),
}


def _blur_rgb(arr, radius):
    """Fast separable Gaussian blur on float32 (H,W,3) using Pillow SIMD C backend."""
    if radius < 0.4:
        return arr
    hi = float(max(1.0, arr.max()))
    u8 = np.clip(arr / hi * 255.0, 0, 255).astype(np.uint8)
    out = Image.fromarray(u8).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(out, dtype=np.float32) * (hi / 255.0)


def _horiz_streak(arr, strength, radius):
    """Anamorphic horizontal lens flare streak pass."""
    h, w, _ = arr.shape
    ds_h = max(4, h // 4)
    ds_w = max(8, w // 2)
    hi = float(max(1.0, arr.max()))
    small = Image.fromarray(np.clip(arr / hi * 255.0, 0, 255).astype(np.uint8)).resize(
        (ds_w, ds_h), Image.Resampling.BILINEAR
    )
    # Stretch horizontally by blurring wide in X
    strip = np.asarray(small, dtype=np.float32) * (hi / 255.0)
    k = max(3, int(ds_w * 0.06 * radius))
    kernel = np.exp(-0.5 * (np.linspace(-2.5, 2.5, 2 * k + 1) ** 2)).astype(np.float32)
    kernel /= kernel.sum()
    pad = np.pad(strip, ((0, 0), (k, k), (0, 0)), mode="edge")
    # Vectorized 1D horizontal convolution via cumulative / sliding sum
    out = np.zeros_like(strip)
    for idx, wt in enumerate(kernel):
        out += pad[:, idx : idx + ds_w, :] * wt
    up = Image.fromarray(np.clip(out / max(1e-4, out.max()) * 255.0, 0, 255).astype(np.uint8)).resize(
        (w, h), Image.Resampling.BILINEAR
    )
    scale = float(out.max()) / 255.0 * strength
    return np.asarray(up, dtype=np.float32) * scale


# ------------------------------------------------------------------ SHADER 1: CineGlow 6.0
CINEGLOW_MODES = {
    1: dict(name="Blockbuster Anamorphic", halation=0.45, flare=0.55, tint=(0.45, 0.85, 1.35), mist=0.22, mistColor=(0.06, 0.11, 0.19), shadow=(-0.025, 0.012, 0.040), high=(0.048, 0.022, -0.020), microContrast=0.14),
    2: dict(name="IMAX Cold Storm", halation=0.28, flare=0.48, tint=(0.35, 0.72, 1.45), mist=0.34, mistColor=(0.04, 0.08, 0.15), shadow=(-0.032, 0.008, 0.048), high=(0.020, 0.028, 0.042), microContrast=0.18),
    3: dict(name="Neon Crimson Anamorphic", halation=0.62, flare=0.72, tint=(1.45, 0.28, 0.45), mist=0.26, mistColor=(0.14, 0.03, 0.07), shadow=(-0.028, 0.010, 0.042), high=(0.065, 0.010, 0.020), microContrast=0.20),
    4: dict(name="Warm 35mm Kodak Halation", halation=0.78, flare=0.32, tint=(1.35, 0.82, 0.36), mist=0.18, mistColor=(0.14, 0.09, 0.05), shadow=(-0.018, 0.008, 0.028), high=(0.055, 0.034, -0.018), microContrast=0.12),
    5: dict(name="Anime Sakuga Bloom", halation=0.50, flare=0.64, tint=(0.95, 0.65, 1.35), mist=0.24, mistColor=(0.08, 0.06, 0.16), shadow=(-0.015, 0.008, 0.035), high=(0.045, 0.028, 0.032), microContrast=0.16),
    6: dict(name="Dark Storm Noir", halation=0.42, flare=0.58, tint=(1.35, 0.22, 0.18), mist=0.38, mistColor=(0.03, 0.05, 0.08), shadow=(-0.022, -0.005, 0.022), high=(0.052, 0.008, -0.010), microContrast=0.24),
}


def apply_cineglow(hdr, depth, settings, seconds=0.0):
    """Shader 1: CineGlow 6.0 — Anamorphic Film Halation, Volumetric Aerial Mist & Specular Pop (in-place on HDR)."""
    opts = {"mode": settings} if isinstance(settings, int) else {"mode": 1, **settings}
    mode = int(opts.get("mode", 1))
    if mode <= 0:
        return hdr
    cfg = dict(CINEGLOW_MODES.get(mode, CINEGLOW_MODES[1]))
    strength = float(opts.get("strength", 1.0))
    halation = float(opts.get("halation", cfg["halation"])) * strength
    flare = float(opts.get("flare", cfg["flare"])) * strength
    mist = float(opts.get("mist", cfg["mist"])) * strength
    h, w, _ = hdr.shape

    # 1. Depth-aware volumetric aerial perspective haze
    if mist > 0.001 and depth is not None:
        far = np.clip((depth - 4.0) / 36.0, 0.0, 1.0) ** 1.35
        # Soft vertical atmospheric gradient
        y_grad = np.linspace(0.75, 1.25, h, dtype=np.float32)[:, None]
        m_w = np.clip(far * y_grad * mist * 0.55, 0.0, 0.65)[:, :, None]
        m_col = np.array(opts.get("mistColor", cfg["mistColor"]), dtype=np.float32)
        hdr[:] = hdr * (1.0 - m_w) + m_col * m_w

    # 2. Extract physical bright highlight core
    luma = hdr[:, :, 0] * 0.2126 + hdr[:, :, 1] * 0.7152 + hdr[:, :, 2] * 0.0722
    thresh = float(opts.get("threshold", 1.05))
    bright = hdr * np.clip((luma - thresh) / np.maximum(luma, 1e-4), 0.0, 1.0)[:, :, None]

    # 3. Physical 35mm red-amber halation scatter
    if halation > 0.001 and bright.max() > 0.02:
        hal = _blur_rgb(bright, max(2.0, h * 0.018))
        hal_l = hal.max(axis=2, keepdims=True)
        hdr += hal_l * np.array([1.35, 0.30, 0.06], dtype=np.float32) * (halation * 0.42)

    # 4. Dual-tint anamorphic horizontal lens streaks
    if flare > 0.001 and bright.max() > 0.05:
        st = _horiz_streak(bright, flare * 0.55, float(opts.get("flareWidth", 1.0)))
        tint = np.array(opts.get("tint", cfg["tint"]), dtype=np.float32)
        hdr += st * tint

    # 5. Subtle micro-contrast clarity punch (unsharp mask in linear space)
    mc = float(opts.get("clarity", cfg["microContrast"])) * strength
    if mc > 0.001:
        soft = _blur_rgb(np.clip(hdr, 0.0, 4.0), max(1.0, h * 0.005))
        detail = np.clip(hdr, 0.0, 4.0) - soft
        hdr += detail * (mc * 0.45)
        np.maximum(hdr, 0.0, out=hdr)

    return hdr


# ------------------------------------------------------------------ SHADER 2: CelForge 6.0
CELFORGE_MODES = {
    1: dict(name="Sakuga Action Anime", bands=5, ink=0.88, depthEdge=1.1, hatch=0.22, rim=0.45, sat=1.22, inkColor=(0.02, 0.015, 0.03), warmLight=(1.08, 1.02, 0.94), coolShadow=(0.76, 0.84, 1.12)),
    2: dict(name="Arcane Painterly", bands=7, ink=0.58, depthEdge=0.85, hatch=0.32, rim=0.52, sat=1.18, inkColor=(0.04, 0.03, 0.05), warmLight=(1.12, 1.00, 0.88), coolShadow=(0.72, 0.82, 1.08)),
    3: dict(name="Noir Ink Manga", bands=3, ink=1.0, depthEdge=1.35, hatch=0.55, rim=0.30, sat=0.06, inkColor=(0.01, 0.01, 0.01), warmLight=(1.15, 1.15, 1.15), coolShadow=(0.68, 0.70, 0.76)),
    4: dict(name="Spider-Verse Halftone", bands=5, ink=0.92, depthEdge=1.2, hatch=0.65, rim=0.60, sat=1.35, inkColor=(0.02, 0.01, 0.04), warmLight=(1.12, 0.98, 1.02), coolShadow=(0.78, 0.74, 1.18)),
    5: dict(name="Ghibli Soft Pastel", bands=6, ink=0.42, depthEdge=0.65, hatch=0.0, rim=0.28, sat=1.14, inkColor=(0.10, 0.09, 0.12), warmLight=(1.10, 1.06, 0.96), coolShadow=(0.84, 0.92, 1.08)),
    6: dict(name="Crimson Manga Overdrive", bands=4, ink=0.95, depthEdge=1.3, hatch=0.48, rim=0.65, sat=0.55, inkColor=(0.02, 0.005, 0.008), warmLight=(1.32, 0.82, 0.78), coolShadow=(0.65, 0.72, 0.86)),
}


def _sobel_mag(a):
    p = np.pad(a, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    return np.hypot(gx, gy)


def apply_celforge(image, depth, settings, seconds=0.0):
    """Shader 2: CelForge 6.0 — Stylized Anime / Arcane Painterly Outline, Cel Banding & Hatch Shader (on sRGB PIL Image)."""
    opts = {"mode": settings} if isinstance(settings, int) else {"mode": 1, **settings}
    mode = int(opts.get("mode", 1))
    if mode <= 0:
        return image
    cfg = dict(CELFORGE_MODES.get(mode, CELFORGE_MODES[1]))
    strength = float(opts.get("strength", 1.0))
    bands = max(2, int(opts.get("bands", cfg["bands"])))
    ink_amt = float(opts.get("ink", cfg["ink"])) * strength
    hatch_amt = float(opts.get("hatch", cfg["hatch"])) * strength
    rim_amt = float(opts.get("rim", cfg["rim"])) * strength
    sat = float(opts.get("sat", cfg["sat"]))

    rgb = np.asarray(image, dtype=np.float32) / 255.0
    h, w, _ = rgb.shape
    luma = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114

    # 1. Edge-preserving smooth base + smooth cel luminance quantization
    smooth_im = np.asarray(image.filter(ImageFilter.MedianFilter(3)), dtype=np.float32) / 255.0
    sl = smooth_im[:, :, 0] * 0.299 + smooth_im[:, :, 1] * 0.587 + smooth_im[:, :, 2] * 0.114
    q_idx = sl * bands
    frac = q_idx - np.floor(q_idx)
    # Soft S-curve step between cel bands so transitions look crisp yet anti-aliased
    soft_step = np.clip((frac - 0.35) / 0.30, 0.0, 1.0)
    soft_step = soft_step * soft_step * (3.0 - 2.0 * soft_step)
    q_luma = (np.floor(q_idx) + soft_step) / bands
    ratio = np.clip((q_luma + 0.02) / (sl + 0.02), 0.35, 1.85)
    cel = np.clip(smooth_im * ratio[:, :, None], 0.0, 1.0)

    # 2. Warm-light / Cool-shadow painterly color temperature shift
    warm = np.array(cfg["warmLight"], dtype=np.float32)
    cool = np.array(cfg["coolShadow"], dtype=np.float32)
    t_w = np.clip(q_luma, 0.0, 1.0)[:, :, None]
    cel = np.clip(cel * (cool * (1.0 - t_w) + warm * t_w), 0.0, 1.0)

    # 3. Stylized saturation boost (or monochrome manga)
    cl = cel[:, :, 0] * 0.299 + cel[:, :, 1] * 0.587 + cel[:, :, 2] * 0.114
    cel = np.clip(cl[:, :, None] + (cel - cl[:, :, None]) * sat, 0.0, 1.0)
    if mode == 6:
        # Crimson Manga preserves vivid reds while desaturating midtones
        redness = np.clip((rgb[:, :, 0] - np.maximum(rgb[:, :, 1], rgb[:, :, 2])) * 3.2, 0.0, 1.0)[:, :, None]
        cel = cel * (1.0 - redness) + np.clip(rgb * np.array([1.25, 0.85, 0.85], dtype=np.float32), 0.0, 1.0) * redness

    # 4. Depth + Luminance Sobel ink outlines & painted rim accent
    edge = _sobel_mag(luma) * 1.4
    depth_edge = np.zeros_like(luma)
    if depth is not None and depth.shape == (h, w):
        inv_z = 1.0 / np.maximum(depth, 0.25)
        depth_edge = _sobel_mag(inv_z) * 4.5 * float(cfg["depthEdge"])
        edge = np.maximum(edge, depth_edge)
    outline = np.clip((edge - 0.18) * 3.2, 0.0, 1.0) * ink_amt

    # Bright rim highlight right next to depth discontinuities
    if rim_amt > 0.01 and depth is not None:
        rim = np.clip((depth_edge - 0.22) * 2.5, 0.0, 1.0) * np.clip(luma * 1.4, 0.15, 1.0)
        cel = np.clip(cel + rim[:, :, None] * np.array([0.85, 0.92, 1.0], dtype=np.float32) * (rim_amt * 0.35), 0.0, 1.0)

    # 5. Diagonal manga cross-hatching / halftone dots in deep shadows
    if hatch_amt > 0.01:
        y, x = np.ogrid[:h, :w]
        if mode == 4:
            # Spider-Verse comic halftone dots
            dot = (np.sin(x * 1.15) * np.sin(y * 1.15) > 0.25).astype(np.float32)
            shadow_mask = np.clip((0.36 - cl) * 3.8, 0.0, 1.0)
            cel *= 1.0 - dot[:, :, None] * shadow_mask[:, :, None] * (hatch_amt * 0.45)
        else:
            line1 = ((x + y) % 5 == 0).astype(np.float32)
            line2 = ((x - y) % 7 == 0).astype(np.float32)
            s1 = np.clip((0.30 - cl) * 4.0, 0.0, 1.0)
            s2 = np.clip((0.16 - cl) * 5.0, 0.0, 1.0)
            cel *= 1.0 - np.clip(line1 * s1 + line2 * s2 * 0.7, 0.0, 1.0)[:, :, None] * (hatch_amt * 0.48)

    ink_col = np.array(cfg["inkColor"], dtype=np.float32)
    out = cel * (1.0 - outline[:, :, None]) + ink_col * outline[:, :, None]
    out = rgb * (1.0 - min(1.0, strength)) + out * min(1.0, strength)
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8))


def apply_grade(post_dict, grade_name):
    """Merge a named v6.0 color grading LUT preset into a scene/shot look dict."""
    if not grade_name:
        return post_dict
    if grade_name not in GRADES:
        raise ValueError("Unknown v6.0 grade preset " + str(grade_name))
    out = dict(post_dict)
    for k, v in GRADES[grade_name].items():
        out[k] = v
    return out
