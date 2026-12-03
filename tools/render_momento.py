#!/usr/bin/env python3
"""
Genera los frames de "Momento Revil" a partir del video de referencia.

Uso:
    pip install pillow numpy      (y tener ffmpeg instalado)
    python3 tools/render_momento.py ruta/al/video.mp4

Hace lo mismo que el video (misma duracion, mismos tiempos, glitch, tajos rojos) pero SOLO con la calavera
nueva (morada, ojos rojos, en perspectiva, animada: mandibula, cabeza, parpadeo); se quita el cuerpo del
personaje. Los tajos rojos del video quedan por encima de la calavera.
Salida: src/main/resources/assets/skullguardian/textures/anim2/f000.png ...
El audio se extrae aparte (ver README): ffmpeg -i video.mp4 -vn -ac 1 -c:a libvorbis -q:a 4 momento.ogg
"""
import math, os, subprocess, sys, tempfile, glob
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_animation as RA

OW, OH = 854, 480
FPS = 25
CELL = 10
ROW0, ROW1 = 100, 540
HEAD_X0, HEAD_X1 = 520, 760        # bloque de la cabeza (a 1278x720)
HEAD_Y0, HEAD_Y1 = 120, 470
CHIN_X0, CHIN_X1, CHIN_Y1 = 572, 712, 506
SK_CX, SK_CY = 640, 330
SEG_X0, SEG_X1 = 440, 840
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "main", "resources",
                       "assets", "skullguardian", "textures", "anim2")

_REF = None


def slash_mask(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (r > 225) & (g < 70) & (b < 70)


def lit_mask(a):
    return a.max(axis=2) > 40


def grade(a, slash):
    """Tine de violeta lo rosado/blanco del cuerpo (los tajos y rojos intensos se quedan)."""
    f = a.astype(np.float32)
    mx, mn = f.max(axis=2), f.min(axis=2)
    sat = (mx - mn) / np.maximum(mx, 1)
    v = (0.3 * f[:, :, 0] + 0.59 * f[:, :, 1] + 0.11 * f[:, :, 2]) / 255.0
    lo = np.array((38, 10, 78), np.float32)
    hi = np.array((236, 212, 255), np.float32)
    pur = lo[None, None, :] + (hi - lo)[None, None, :] * np.clip(v * 1.15, 0, 1)[:, :, None] ** 0.9
    w = np.clip((0.58 - sat) / 0.22, 0, 1)
    w = np.where(mx > 25, w, 0)
    w = np.where(slash, 0, w)
    out = f * (1 - w[:, :, None]) + pur * w[:, :, None]
    return np.clip(out, 0, 255)


def row_alignment(lit, ref):
    """Por fila: desplazamiento y cobertura respecto al fotograma de referencia (para seguir el glitch)."""
    shifts = np.zeros(ROW1 + 10, int)
    cover = np.zeros(ROW1 + 10, np.float32)
    R = 110
    for y in range(ROW0, ROW1):
        r = ref[y, SEG_X0:SEG_X1].astype(np.float32)
        n = r.sum()
        if n < 5:
            continue
        f = np.zeros(SEG_X1 - SEG_X0 + 2 * R, np.float32)
        f[R:R + SEG_X1 - SEG_X0] = lit[y, SEG_X0:SEG_X1]
        # parte fuera del segmento (por si el glitch lo saca)
        lo, hi = max(0, SEG_X0 - R), min(lit.shape[1], SEG_X1 + R)
        f[:] = 0
        f[lo - (SEG_X0 - R):hi - (SEG_X0 - R)] = lit[y, lo:hi]
        c = np.correlate(f, r, mode="valid")          # c[k] = solape con desplazamiento k-R
        k = int(np.argmax(c))
        # prefiere 0 salvo que otro desplazamiento sea claramente mejor
        if c[R] >= 0.85 * n or c[R] >= 0.87 * c[k]:
            k = R
        shifts[y] = k - R
        cover[y] = c[k] / n
    return shifts, cover


def build_ref():
    global _REF
    if _REF is None:
        a = np.asarray(Image.open(SRC_REF).convert("RGB"))
        _REF = lit_mask(a) & ~slash_mask(a)
    return _REF


def process(args):
    idx, path, out_dir = args
    a = np.asarray(Image.open(path).convert("RGB"))
    H_, W_ = a.shape[:2]
    slash = slash_mask(a)
    ref = build_ref()
    shifts, cover = row_alignment(lit_mask(a), ref)
    t = idx / FPS
    flash = min(1.0, float(slash.sum()) / 9000.0)

    # --- animacion de la calavera (sola, sin el cuerpo del video)
    jaw = clamp01(0.05 + 0.55 * flash + 0.40 * max(0.0, math.sin(2 * math.pi * 0.55 * t)) ** 4)
    roll, yaw, dx, dy = RA.head_motion(t + 1.2)
    roll += 4.0 * flash * math.sin(t * 40)             # sacudida con cada tajo
    sp, em = RA.sprite(jaw, CELL, RA.blink_at(t * 0.8 + 2.0))
    sp, em = RA.prep(sp, roll), RA.prep(em, roll)
    sp2, co = RA.persp(sp, yaw, 1.0, 0.06)
    em2 = em.transform(sp2.size, Image.PERSPECTIVE, co, Image.BILINEAR)
    pulse = 0.6 + 0.4 * math.sin(t * 5.0)
    arr = np.asarray(sp2, np.float32).copy()
    lm = np.clip(np.asarray(em2.filter(ImageFilter.GaussianBlur(30)), np.float32)[:, :, None] / 255.0 * 3.2, 0, 1)
    k = 0.45 * pulse + 0.6 * flash
    arr[:, :, :3] = np.clip(arr[:, :, :3] * (1 - 0.3 * lm * k) + np.array((255, 30, 40), np.float32) * lm * 0.5 * k, 0, 255)
    sp3 = Image.fromarray(arr.astype(np.uint8), "RGBA")
    layer = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    eyes = Image.new("L", (W_, H_), 0)
    ox = int(SK_CX + dx - sp3.width / 2)
    oy = int(SK_CY + dy - sp3.height / 2)
    layer.paste(sp3, (ox, oy), sp3)
    eyes.paste(em2, (ox, oy))
    la = np.asarray(layer, np.uint8).copy()
    ea = np.asarray(eyes, np.uint8).copy()
    # --- el glitch: cada fila de la calavera sigue a la fila del video (aparece / se rompe igual)
    for y in range(ROW0, ROW1):
        s_ = int(shifts[y]); c = float(cover[y])
        p = 1.0 if c >= 0.75 else max(0.0, (c - 0.35) / 0.4)
        if s_:
            la[y] = np.roll(la[y], s_, axis=0)
            ea[y] = np.roll(ea[y], s_, axis=0)
        if p < 1.0:
            la[y, :, 3] = (la[y, :, 3] * p).astype(np.uint8)
            ea[y] = (ea[y] * p).astype(np.uint8)
    layer = Image.fromarray(la, "RGBA")
    eyes = Image.fromarray(ea, "L")

    img = Image.new("RGB", (W_, H_), (0, 0, 0))
    img = RA.add_rgba(img, RA.glow_of(layer, 24, (150, 70, 255), 0.6))
    img = RA.add_rgba(img, RA.glow_of(layer, 60, (255, 20, 40), 0.5 * (0.5 + flash)))
    base = img.convert("RGBA")
    base.alpha_composite(layer)
    img = base.convert("RGB")
    eg = Image.new("RGBA", (W_, H_), RA.RED + (0,))
    eg.putalpha(eyes)
    fl = 1.0 + 1.5 * flash
    img = RA.add_rgba(img, RA.glow_of(eg, 12, RA.RED, 2.0 * fl))
    img = RA.add_rgba(img, RA.glow_of(eg, 36, (255, 10, 30), 1.2 * fl))

    # --- tajos rojos por encima (se descartan las marcas rojas pequenas de la cara vieja)
    arr2 = np.asarray(img, np.uint8).copy()
    rect = np.zeros((H_, W_), bool)
    for y in range(HEAD_Y0, HEAD_Y1):
        s_ = int(shifts[y])
        rect[y, max(0, HEAD_X0 + s_):min(W_, HEAD_X1 + s_)] = True
    lab, nlab = ndi.label(slash)
    sm = slash
    if nlab:
        area = ndi.sum(slash, lab, index=np.arange(1, nlab + 1))
        small = np.isin(lab, np.nonzero(area < 150)[0] + 1)
        sm = slash & ~(small & rect)
    # tajos: se quitan las motas sueltas y se dibujan con nucleo candente y resplandor rojo
    if nlab:
        tiny = np.isin(lab, np.nonzero(area < 30)[0] + 1)
        sm = sm & ~tiny
    base_rgb = Image.fromarray(arr2, "RGB")
    sl = np.zeros((H_, W_, 4), np.uint8)
    hot = np.clip(a.astype(np.float32) * 0.55 + np.array((255, 150, 130), np.float32) * 0.45, 0, 255)
    core = ndi.binary_erosion(sm, iterations=2)
    sl[sm, :3] = a[sm]
    sl[core, :3] = hot[core].astype(np.uint8)
    sl[sm, 3] = 255
    slayer = Image.fromarray(sl, "RGBA")
    base_rgb = RA.add_rgba(base_rgb, RA.glow_of(slayer, 8, (255, 30, 50), 1.8))
    base_rgb = RA.add_rgba(base_rgb, RA.glow_of(slayer, 34, (255, 10, 30), 1.1))
    # rayos extra que salen de los ojos con cada tajo
    if flash > 0.12:
        bl = bolt_layer(idx // 2, eyes, W_, H_, flash)
        base_rgb = RA.add_rgba(base_rgb, RA.glow_of(bl, 9, (255, 40, 60), 2.0))
        base_rgb = RA.add_rgba(base_rgb, bl)
    base_rgb = base_rgb.convert("RGBA")
    base_rgb.alpha_composite(slayer)
    arr2 = np.asarray(base_rgb.convert("RGB"), np.uint8).copy()
    # destello rojo en pantalla con cada tajo
    if flash > 0.05:
        yy, xx = np.mgrid[0:H_, 0:W_]
        v = np.clip(((xx - W_ / 2) / (W_ / 2)) ** 2 + ((yy - H_ / 2) / (H_ / 2)) ** 2, 0, 1.5)
        arr2 = np.clip(arr2.astype(np.float32) + (np.array((85, 0, 10), np.float32) * (v[:, :, None] * 0.5 + 0.05) * flash), 0, 255).astype(np.uint8)

    # --- glitch de color mientras el personaje aparece o se deshace
    mc = float(cover[150:450].mean())
    g = clamp01((0.93 - mc) / 0.5)
    if g > 0:
        rng = np.random.default_rng(idx * 977 + 3)
        sh = int(16 * g)
        arr2[:, :, 0] = np.roll(arr2[:, :, 0], -sh, axis=1)
        arr2[:, :, 2] = np.roll(arr2[:, :, 2], sh, axis=1)
        n = int(260 * g)
        ys = rng.integers(0, H_ - 4, n); xs = rng.integers(0, W_ - 4, n)
        for y, x in zip(ys, xs):
            if 350 < x < 930 and 80 < y < 560:
                arr2[y:y + 3, x:x + 3] = rng.integers(0, 255, 3)
    out = Image.fromarray(arr2, "RGB").resize((OW, OH), Image.LANCZOS)
    q = out.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    q.save(os.path.join(out_dir, "f%03d.png" % idx), optimize=True)
    return idx


def bolt_layer(seed, eyes, W_, H_, flash):
    """Rayos electricos (nucleo blanco) que salen de los ojos hacia fuera."""
    import random
    from PIL import ImageDraw
    layer = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    e = np.asarray(eyes, np.uint8)
    ys, xs = np.nonzero(e > 128)
    if len(xs) < 20:
        return layer
    d = ImageDraw.Draw(layer)
    rng = random.Random(seed * 7919 + 5)
    cx = float(xs.mean())
    for side in (-1, 1):
        sel = (xs < cx) if side < 0 else (xs >= cx)
        if not sel.any():
            continue
        ex, ey = float(xs[sel].mean()), float(ys[sel].mean())
        for _ in range(1 + int(flash * 2.5)):
            x, y = ex, ey
            ang = (math.pi if side < 0 else 0.0) + rng.uniform(-0.9, 0.9)
            pts = [(x, y)]
            for _s in range(rng.randint(7, 13)):
                ang += rng.uniform(-0.8, 0.8)
                ln = rng.uniform(24, 52)
                x += math.cos(ang) * ln
                y += math.sin(ang) * ln
                pts.append((x, y))
                if rng.random() < 0.25:
                    bx, by, ba = x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                    br = [(bx, by)]
                    for _b in range(rng.randint(2, 4)):
                        ba += rng.uniform(-0.8, 0.8)
                        bx += math.cos(ba) * rng.uniform(14, 30)
                        by += math.sin(ba) * rng.uniform(14, 30)
                        br.append((bx, by))
                    d.line(br, fill=(255, 235, 235, 255), width=2, joint="curve")
            d.line(pts, fill=(255, 245, 245, 255), width=4, joint="curve")
    return layer


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


W = 1278
SRC_REF = None


def main():
    global SRC_REF
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    video = sys.argv[1]
    out_dir = os.path.abspath(OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    only = None
    rng_ = None
    if "--range" in sys.argv:
        j = sys.argv.index("--range")
        rng_ = (int(sys.argv[j + 1]), int(sys.argv[j + 2]))
    if "--only" in sys.argv:
        only = [int(x) for x in sys.argv[sys.argv.index("--only") + 1:]]
        out_dir = os.path.abspath("preview_frames_momento")
        os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp()
    subprocess.check_call(["ffmpeg", "-v", "error", "-i", video, "-vsync", "0", "-vf", "scale=1278:720",
                           os.path.join(tmp, "s%03d.png")])
    files = sorted(glob.glob(os.path.join(tmp, "s*.png")))
    print(len(files), "frames")
    SRC_REF = files[60]
    os.environ["SG_REF"] = SRC_REF
    idx = only if only is not None else (range(rng_[0], min(rng_[1], len(files))) if rng_ else range(len(files)))
    jobs = [(i, files[i], out_dir) for i in idx]
    with Pool(os.cpu_count() or 1, initializer=_init, initargs=(SRC_REF,)) as p:
        for n, _ in enumerate(p.imap_unordered(process, jobs)):
            if n % 20 == 0:
                print("frame", n, "/", len(jobs), flush=True)
    print("listo ->", out_dir, "(", len(files), "frames a", FPS, "fps )")


def _init(ref):
    global SRC_REF
    SRC_REF = ref


if __name__ == "__main__":
    main()
