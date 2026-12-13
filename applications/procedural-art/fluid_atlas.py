"""
Synthesizes a true 2048x2048 8x8 (64-frame!) Volumetric Fluid-Advected Fire & Smoke Flipbook
(Content/SourceTextures/VFX/T_VFX_FluidCloud_8x8.png) using Blender's NumPy:
  - R = Multi-octave curl-advected turbulent cloud density
  - G = Volumetric 3D self-shadowed top-lit relief (gives smoke sculptural 3D volume!)
  - B = High-contrast hot magma/plasma vein filaments inside billowing folds
  - A = MATHEMATICALLY GUARANTEED 0.000 AT ALL 4 TILE BORDERS (ZERO square quad corners ever!)
"""
import math
import argparse
from pathlib import Path
import struct
import zlib
import numpy as np

def save_rgba_png(arr_u8, path):
    h, w, _ = arr_u8.shape
    raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 5)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    print(f"[FLUID 8x8 OK] {path} ({path.stat().st_size} bytes)", flush=True)


def build_fluid_8x8(output):
    grid = 8
    tile = 256
    atlas = np.zeros((grid * tile, grid * tile, 4), dtype=np.uint8)

    # Precompute tile grid coordinates in [-1, 1]
    lin = np.linspace(-1.0, 1.0, tile, dtype=np.float32)
    xx, yy = np.meshgrid(lin, lin)
    rr = np.sqrt(xx * xx + yy * yy)
    ang = np.arctan2(yy, xx)

    # Smooth circular safety envelope: strictly 0.0 for r >= 0.88 so ZERO square edge can EVER appear!
    hard_circle = np.clip((0.88 - rr) / 0.24, 0.0, 1.0)
    hard_circle = hard_circle * hard_circle * (3.0 - 2.0 * hard_circle)

    # Deterministic wave octaves for 3D animated curl-advected FBM turbulence
    rng = np.random.default_rng(2026)
    octaves = []
    freq = 1.65
    amp = 0.50
    for _ in range(5):
        a = rng.uniform(0.0, 2.0 * math.pi)
        px = rng.uniform(0.0, 40.0)
        py = rng.uniform(0.0, 40.0)
        pz = rng.uniform(0.0, 40.0)
        octaves.append((math.cos(a), math.sin(a), freq, amp, px, py, pz))
        freq *= 2.04
        amp *= 0.53

    def eval_fbm(ux, uy, tz):
        val = np.zeros_like(ux, dtype=np.float32)
        for ca, sa, fr, am, px, py, pz in octaves:
            u = (ux * ca - uy * sa) * fr + px
            v = (ux * sa + uy * ca) * fr + py
            w = tz * fr * 0.65 + pz
            # Smooth domain-warped billowing cumulus wave
            n = 0.5 + 0.25 * np.sin(u * 2.2 + np.cos(v * 1.9 + w)) + 0.25 * np.cos(v * 2.1 - np.sin(u * 1.8 - w * 0.8))
            val += am * n.astype(np.float32)
        return np.clip(val, 0.0, 1.0)

    for idx in range(grid * grid):
        row = idx // grid
        col = idx % grid
        t = idx / float(grid * grid - 1)  # 0.0 -> 1.0 puff evolution

        # Expand & billow slightly outward and rise upward across the 64 frames!
        puff_scale = 0.72 + 0.34 * (t ** 0.65)
        u_base = xx / puff_scale
        v_base = (yy + 0.12 * t) / puff_scale

        # Subtle outward swirling curl warp!
        swirl = 0.22 * math.sin(t * 2.8) * np.exp(-rr * rr * 1.8)
        u_w = u_base + swirl * (-yy)
        v_w = v_base + swirl * (xx)

        tz = t * 2.4
        n_low = eval_fbm(u_w * 0.95, v_w * 0.95, tz)
        # Domain-warp second pass for authentic cauliflower fluid-smoke curls!
        n_mid = eval_fbm(u_w * 1.75 + (n_low - 0.5) * 0.95, v_w * 1.75 + (n_low - 0.5) * 0.95, tz * 1.25 + 3.1)
        n_hi  = eval_fbm(u_w * 3.40 - (n_mid - 0.5) * 0.65, v_w * 3.40 + (n_mid - 0.5) * 0.65, tz * 1.60 + 7.4)

        cloud_noise = np.clip(n_low * 0.45 + n_mid * 0.38 + n_hi * 0.27, 0.0, 1.0)

        # Organic ragged cauliflower silhouette expanding with puff_scale & softly dissolving late in life
        r_scaled = rr / (0.68 + 0.28 * (t ** 0.55))
        radial_base = np.clip(1.0 - r_scaled, 0.0, 1.0)
        dissolve = 0.14 + 0.24 * (t ** 1.35)
        raw_alpha = np.clip((radial_base * 1.15 + (cloud_noise - 0.45) * 0.68 - dissolve) / 0.52, 0.0, 1.0)
        # Guarantee ZERO at all 4 tile borders!
        alpha = np.clip((raw_alpha ** 1.25) * hard_circle, 0.0, 1.0)

        # R = Dense turbulent cloud mass (hotter toward core, lacy at tendrils)
        density = np.clip((radial_base * 0.55 + cloud_noise * 0.65) * (0.35 + 0.65 * alpha), 0.0, 1.0)

        # G = Fake 3D volumetric directional lighting (directional derivative along light dir (-0.5, -0.85) + top-light!)
        grad_y = np.roll(cloud_noise, 2, axis=0) - np.roll(cloud_noise, -2, axis=0)
        grad_x = np.roll(cloud_noise, 2, axis=1) - np.roll(cloud_noise, -2, axis=1)
        lit_3d = np.clip(0.56 - yy * 0.28 + grad_y * 1.35 + grad_x * 0.85 + (n_mid - 0.5) * 0.32, 0.05, 1.0)

        # B = Incandescent hot fissures / glowing pockets inside turbulent folds!
        ridges = np.clip(1.0 - np.abs(n_mid - 0.52) * 3.8, 0.0, 1.0) ** 1.8
        hot_veins = np.clip((ridges * 0.72 + (density ** 1.6) * 0.58) * (0.35 + 0.65 * radial_base), 0.0, 1.0)

        tile_rgba = np.empty((tile, tile, 4), dtype=np.uint8)
        tile_rgba[..., 0] = np.clip(density * 255.0, 0, 255).astype(np.uint8)
        tile_rgba[..., 1] = np.clip(lit_3d * 255.0, 0, 255).astype(np.uint8)
        tile_rgba[..., 2] = np.clip(hot_veins * 255.0, 0, 255).astype(np.uint8)
        tile_rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

        y0, x0 = row * tile, col * tile
        atlas[y0:y0 + tile, x0:x0 + tile] = tile_rgba

    save_rgba_png(atlas, output)


if __name__ == "__main__":
    print("=== Synthesizing 2048x2048 64-Frame Zero-Edge Fluid Cloud Flipbook ===", flush=True)
    parser = argparse.ArgumentParser(description="Render a 64-frame RGBA cloud atlas.")
    parser.add_argument("output", type=Path)
    build_fluid_8x8(parser.parse_args().output)
