#!/usr/bin/env python3
"""
Genera los frames PNG de la animacion "Skull Guardian".

Uso:
    pip install pillow numpy
    python3 tools/render_animation.py                 # todos los frames -> src/main/resources/assets/skullguardian/textures/anim
    python3 tools/render_animation.py --only 30 60    # solo algunos frames (para probar) -> ./preview_frames

La calavera sale del mapa de pixeles de tools/skullmap.py (basado en la imagen de referencia),
pintada en morado con ojos rojos y vista en perspectiva. Sin manos. Rayos y luz roja en la seccion de efectos.
"""
import math, os, random, sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ----------------------------------------------------------------- AJUSTES
W, H = 1280, 720          # resolucion logica de dibujo
OW, OH = 854, 480         # resolucion de los PNG finales
FPS = 20
DUR = 7.0
NF = int(FPS * DUR)       # 180 frames

# ----------------------------------------------------------------- PALETA (textura del boss)
BONE = (186, 126, 228)
BONE_HI = (234, 206, 253)
BONE_LO = (126, 56, 205)
DARK = (32, 8, 55)
WHITE = (255, 244, 255)
OUT = (24, 6, 44)
EYE_L = (255, 70, 170)    # halo del ojo izquierdo (el nucleo es blanco como en el boss)
EYE_R = (60, 225, 255)    # halo del ojo derecho

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "src", "main", "resources",
                       "assets", "skullguardian", "textures", "anim")


# ----------------------------------------------------------------- utilidades
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def out_back(x):
    x = clamp(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def lerp_col(a, b, t):
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


# ----------------------------------------------------------------- fondo
_yy, _xx = np.mgrid[0:H, 0:W]
_d = np.hypot((_xx - 640) / 760.0, (_yy - 380) / 520.0)
BG_GLOW = np.exp(-(_d ** 2) * 2.4).astype(np.float32)
VIGNETTE = np.clip(1.15 - 0.55 * _d ** 1.6, 0.25, 1.0).astype(np.float32)

_r = random.Random(7)
STARS = [(_r.uniform(0, W), _r.uniform(0, H), _r.choice([2, 2, 3, 4]), _r.uniform(0, 6.28),
          _r.choice([(255, 255, 255), (190, 170, 255), (255, 120, 200), (120, 200, 255), (210, 190, 255)]))
         for _ in range(260)]


def background(t):
    dark = np.array((7, 4, 18), np.float32)
    mid = np.array((70, 30, 135), np.float32)
    if t < 0.8:
        k = 0.12 + 0.1 * smooth(t / 0.8)
    elif t < 1.0:
        k = 0.3
    else:
        k = lerp(1.0, 0.8, smooth((t - 1.0) / 0.7)) + 0.04 * math.sin(t * 2.2)
    img = dark[None, None, :] + (mid - dark)[None, None, :] * (BG_GLOW * k)[:, :, None]
    if 0.78 <= t < 1.02:                          # neblina grisacea antes del estallido
        h = smooth((t - 0.78) / 0.12) * (1 - smooth((t - 0.98) / 0.04))
        img = img + np.array((38, 34, 52), np.float32)[None, None, :] * h
    if 1.0 <= t < 1.5:                            # destello rosado del estallido
        f = (1 - (t - 1.0) / 0.5) ** 2
        img = img + np.array((150, 6, 20), np.float32)[None, None, :] * f
    img = img * VIGNETTE[:, :, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def draw_stars(im, t):
    d = ImageDraw.Draw(im)
    cx, cy = 640, 360
    for i, (x, y, s, ph, col) in enumerate(STARS):
        if t < 0.85:                              # las estrellas convergen al centro
            e = smooth(t / 0.85)
            x = lerp(x, cx + (x - cx) * 0.03, e)
            y = lerp(y, cy + (y - cy) * 0.03, e)
        elif t < 1.35:                            # y salen disparadas en el estallido
            e = smooth((t - 0.85) / 0.5)
            x = lerp(cx + (x - cx) * 0.03, x, e)
            y = lerp(cy + (y - cy) * 0.03, y, e)
        tw = 0.55 + 0.45 * math.sin(t * 3 + ph)
        if t < 0.85:
            tw = 0.35 + 0.65 * smooth(t / 0.85)
        c = tuple(int(v * tw) for v in col)
        d.rectangle((x, y, x + s, y + s), fill=c)


# ----------------------------------------------------------------- efectos
def glow_of(layer_rgba, radius, color, strength):
    a = layer_rgba.getchannel("A").filter(ImageFilter.GaussianBlur(radius))
    a = a.point(lambda v: int(min(255, v * strength)))
    g = Image.new("RGBA", layer_rgba.size, color + (255,))
    g.putalpha(a)
    return g


def add_rgba(base_rgb, layer_rgba):
    """Suma aditiva de una capa (color*alpha) sobre la imagen RGB."""
    a = np.asarray(layer_rgba.getchannel("A"), np.float32)[:, :, None] / 255.0
    c = np.asarray(layer_rgba.convert("RGB"), np.float32)
    b = np.asarray(base_rgb, np.float32)
    return Image.fromarray(np.clip(b + c * a, 0, 255).astype(np.uint8), "RGB")


def whiten(layer, g, seed):
    """Calavera/manos se vuelven blancas y con ruido negro (inicio del glitch)."""
    if g <= 0:
        return layer
    arr = np.asarray(layer, np.float32).copy()
    a = arr[:, :, 3:4] / 255.0
    arr[:, :, :3] = arr[:, :, :3] * (1 - 0.8 * g) + 255 * 0.8 * g
    rng = np.random.default_rng(seed)
    sp = (rng.random((H // 3 + 1, W // 3 + 1)) < 0.03 * g).astype(np.float32)
    sp = np.kron(sp, np.ones((3, 3), np.float32))[:H, :W, None]
    arr[:, :, :3] = arr[:, :, :3] * (1 - sp) + np.array(OUT, np.float32) * sp
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


# ----------------------------------------------------------------- calavera (pixel art, de la referencia)
import skullmap

CELL = 12                                   # tamano de cada "pixel" de la calavera (a 1280x720)
PAL = {0: (20, 5, 38), 1: (48, 16, 88), 2: (88, 42, 158), 3: (128, 72, 198), 4: (176, 122, 230), 5: (232, 204, 254)}
EYE_RED = (255, 38, 48)
EYE_CORE = (255, 110, 100)
_MAP, _EYES, _MOUTH = skullmap.build()
NYM, NXM = _MAP.shape
JAW_ROW = skullmap.JAW_ROW                  # a partir de aqui baja la mandibula
MAXJAW = 4
PAD = 90                                    # margen del sprite para la perspectiva
_SK = {}


def sprite(a, cell=None, blink=False):
    """Calavera morada de ojos rojos. a = apertura de mandibula 0..1.
    Devuelve (rgba, mascara_de_ojos) a tamano completo (cada celda = CELL px)."""
    cell = cell or CELL
    k = int(round(clamp(a) * MAXJAW))
    if (k, cell, blink) in _SK:
        return _SK[(k, cell, blink)]
    lv = np.full((NYM + k, NXM), -1, int)
    ey = np.zeros((NYM + k, NXM), bool)
    lv[:JAW_ROW] = _MAP[:JAW_ROW]
    ey[:JAW_ROW] = _EYES[:JAW_ROW]
    lv[JAW_ROW + k:] = _MAP[JAW_ROW:]
    if k:
        g0, g1 = skullmap.JAW_GAP
        for r in range(JAW_ROW, JAW_ROW + k):
            lv[r] = lv[JAW_ROW - 1]                 # el borde lateral sigue la cara
            lv[r, g0:g1] = 0                        # interior oscuro de la boca
    rng = np.random.default_rng(5)
    h, w = lv.shape
    rgb = np.zeros((h, w, 3), np.float32)
    alpha = (lv >= 0).astype(np.uint8) * 255
    noise = rng.normal(1.0, 0.035, (h, w)).astype(np.float32)
    for lvl, col in PAL.items():
        rgb[lv == lvl] = col
    rgb *= noise[:, :, None]
    # un poco mas de violeta en las sombras y de brillo en lo claro
    rgb = np.clip(rgb, 0, 255)
    # ojos rojos: borde rojo intenso y nucleo claro
    core = np.zeros_like(ey)
    core[19:21, 6:10] = True
    core[:, NXM // 2 + 1:] |= core[:, :NXM // 2][:, ::-1][:, :NXM - NXM // 2 - 1] if False else False
    for x0 in range(NXM):
        pass
    mirror = core[:, ::-1]
    core = (core | mirror) & ey
    if blink:
        rgb[ey] = PAL[0]
        ey = np.zeros_like(ey)
    else:
        rgb[ey] = EYE_RED
        rgb[core] = EYE_CORE
    up = np.kron(rgb, np.ones((cell, cell, 1), np.float32))
    yy, xx = np.mgrid[0:h * cell, 0:w * cell]
    shade = np.ones(yy.shape, np.float32)
    shade[((yy % cell) == cell - 1) | ((xx % cell) == cell - 1)] = 0.84
    shade[((yy % cell) == 0) | ((xx % cell) == 0)] = 1.08
    up = np.clip(up * shade[:, :, None], 0, 255)
    A = np.kron(alpha, np.ones((cell, cell), np.uint8))
    sp = Image.fromarray(np.dstack([up.astype(np.uint8), A]), "RGBA")
    em = Image.fromarray(np.kron(ey.astype(np.uint8) * 255, np.ones((cell, cell), np.uint8)), "L")
    _SK[(k, cell, blink)] = (sp, em)
    return _SK[(k, cell, blink)]


def _coeffs(dst, src):
    """Coeficientes PIL PERSPECTIVE (salida -> entrada) a partir de 4 puntos."""
    A = []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    sol = np.linalg.solve(np.array(A, np.float64), np.array(src, np.float64).reshape(8))
    return tuple(sol)


def prep(im, roll):
    """Rellena el sprite y lo inclina (roll, grados) sin recortar los bordes."""
    m = 40
    c = Image.new(im.mode, (im.width + 2 * m, im.height + 2 * m), 0)
    c.paste(im, (m, m))
    return c.rotate(roll, Image.BICUBIC) if roll else c


def persp(im, yaw, scale=1.0, lookup=0.07):
    """Perspectiva suave: se ve desde abajo (parte alta mas estrecha) y gira un poco (yaw)."""
    w, h = im.size
    cw, ch = w + 2 * PAD, h + 2 * PAD
    cx, cy = cw / 2, ch / 2
    sL, sR = 1 + 0.30 * yaw, 1 - 0.30 * yaw
    sh = yaw * 26
    dst = [(cx - w / 2 * (1 - lookup) * scale + sh, cy - h / 2 * sL * scale),
           (cx + w / 2 * (1 - lookup) * scale + sh, cy - h / 2 * sR * scale),
           (cx + w / 2 * (1 + 0.03) * scale, cy + h / 2 * sR * scale),
           (cx - w / 2 * (1 + 0.03) * scale, cy + h / 2 * sL * scale)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    co = _coeffs(dst, src)
    return im.transform((cw, ch), Image.PERSPECTIVE, co, Image.BILINEAR), co


# ----------------------------------------------------------------- rayos, iluminacion roja
RED = (255, 30, 50)
VIOLET = (160, 80, 255)


def red_amt(t):
    """Intensidad de la iluminacion roja ambiente."""
    if t < 1.0:
        return 0.0
    base = 0.50 + 0.22 * math.sin(t * 3.1) + 0.10 * math.sin(t * 11.0)
    burst = max(0.0, 1 - (t - 1.0) / 0.7) ** 2 * 1.3
    return max(0.0, base + burst)


def rays(t, cx=640, cy=380):
    """Haces afilados que salen de la calavera: rojos y violetas, girando; estallido al inicio."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if t < 1.0 or t > 4.9:
        return layer
    d = ImageDraw.Draw(layer)
    tt = t - 1.0
    burst = max(0.0, 1 - tt / 0.8)
    amb = 0.22 + 0.10 * math.sin(t * 2.2)
    if t > 4.3:
        amb *= max(0.0, 1 - (t - 4.3) / 0.6)
    k = amb + burst * 0.95
    rr = random.Random(99)
    n = 16
    for i in range(n):
        ang = i * (2 * math.pi / n) + tt * (0.35 if i % 2 else -0.22) + rr.uniform(-0.12, 0.12)
        spread = rr.uniform(0.018, 0.05) * (1.0 + 0.6 * burst)
        ln = rr.uniform(700, 1500) * (0.55 + 0.45 * smooth(tt / 0.5))
        col = RED if i % 3 else VIOLET
        a = int(255 * clamp(k * rr.uniform(0.55, 1.0)))
        p0 = (cx + math.cos(ang) * 40, cy + math.sin(ang) * 40)
        p1 = (cx + math.cos(ang - spread) * ln, cy + math.sin(ang - spread) * ln)
        p2 = (cx + math.cos(ang + spread) * ln, cy + math.sin(ang + spread) * ln)
        d.polygon([p0, p1, p2], fill=col + (a,))
    layer = layer.filter(ImageFilter.GaussianBlur(2.5))
    return layer


def shock_ring(t, cx=640, cy=380):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tt = t - 1.0
    if tt < 0 or tt > 0.8:
        return layer
    e = smooth(tt / 0.8)
    rr = 180 + 520 * e
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=RED + (int(220 * (1 - e)),), width=int(24 * (1 - e) + 4))
    d.ellipse((cx - rr * 0.8, cy - rr * 0.8, cx + rr * 0.8, cy + rr * 0.8),
              outline=VIOLET + (int(150 * (1 - e)),), width=int(10 * (1 - e) + 2))
    return layer.filter(ImageFilter.GaussianBlur(1.5))


def bolts(t):
    """Rayos electricos (rojos con nucleo blanco y violetas). Devuelve (capa, color)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if t < 1.1 or t > 4.7:
        return layer, RED
    slot = int(t * 12)
    rng = random.Random(slot * 7919 + 13)
    col = RED if rng.random() < 0.7 else VIOLET
    if rng.random() > 0.55:
        return layer, col
    d = ImageDraw.Draw(layer)
    big = rng.random() < 0.3
    for _ in range(2 if big else 1):
        if big:
            x, y = 640 + rng.uniform(-420, 420), -10.0
            ang = math.pi / 2 + rng.uniform(-0.5, 0.5)
            steps = rng.randint(11, 16)
        else:
            side = rng.choice([-1, 1])
            x, y = 640 + side * rng.uniform(140, 380), rng.uniform(60, 560)
            ang = rng.uniform(0, 6.28)
            steps = rng.randint(6, 10)
        pts = [(x, y)]
        for s in range(steps):
            ang += rng.uniform(-1.0, 1.0) if not big else rng.uniform(-0.7, 0.7)
            ln = rng.uniform(22, 48) if not big else rng.uniform(40, 70)
            x += math.cos(ang) * ln
            y += math.sin(ang) * ln
            pts.append((x, y))
            if rng.random() < 0.22:                       # ramificacion
                bx, by, ba = x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                br = [(bx, by)]
                for _ in range(rng.randint(2, 4)):
                    ba += rng.uniform(-0.8, 0.8)
                    bx += math.cos(ba) * rng.uniform(16, 32)
                    by += math.sin(ba) * rng.uniform(16, 32)
                    br.append((bx, by))
                d.line(br, fill=(255, 255, 255, 255), width=2, joint="curve")
        d.line(pts, fill=(255, 255, 255, 255), width=4 if big else 3, joint="curve")
    return layer, col


def eye_beams(t, eyes_xy, strength):
    """Conos de luz roja que salen de los ojos."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if strength <= 0:
        return layer
    d = ImageDraw.Draw(layer)
    for (ex, ey), side in zip(eyes_xy, (-1, 1)):
        sway = 0.08 * math.sin(t * 2.0 + side)
        tx = ex + side * (260 + 90 * math.sin(t * 1.3))
        d.polygon([(ex, ey - 8), (ex, ey + 12), (tx + 140 + 300 * sway, H + 80), (tx - 140 + 300 * sway, H + 80)],
                  fill=RED + (int(255 * strength * 0.30),))
    return layer.filter(ImageFilter.GaussianBlur(14))


def jaw_open(t):
    """Mandibula: grito al aparecer, se cierra de golpe, castañetea y al final vuelve a gritar."""
    if t < 1.0:
        return 1.0
    if t < 2.3:
        return 0.80 + 0.12 * math.sin(2 * math.pi * 2.2 * t)          # ruge temblando
    if t < 2.7:
        return lerp(0.80, 0.0, smooth((t - 2.3) / 0.4))                # se cierra de golpe
    if t < 4.2:
        ph = (t - 2.7) * 3.4                                           # castañeteo de dientes
        return 0.05 + 0.45 * max(0.0, math.sin(2 * math.pi * ph)) ** 1.5
    if t < 4.6:
        return lerp(0.1, 0.9, smooth((t - 4.2) / 0.4))                 # grito final
    return 0.9


def head_motion(t):
    """Balanceo de la cabeza: (roll en grados, yaw, desplazamiento x, y)."""
    tt = max(0.0, t - 1.0)
    amp = smooth(tt / 0.8)
    roll = amp * (3.2 * math.sin(t * 1.9) + 1.2 * math.sin(t * 4.7))
    if 2.3 <= t < 2.7:
        roll += 5.0 * math.sin((t - 2.3) / 0.4 * math.pi)               # cabezazo al cerrar
    yaw = amp * (0.16 * math.sin(t * 1.25) + 0.05 * math.sin(t * 3.3))
    dx = amp * 10.0 * math.sin(t * 1.1)
    dy = amp * 9.0 * math.sin(t * 2.6)
    if 2.3 <= t < 2.7:
        dy += 22.0 * math.sin((t - 2.3) / 0.4 * math.pi)
    return roll, yaw, dx, dy


def blink_at(t):
    slot = int(t * 9)
    return random.Random(slot * 131 + 7).random() < 0.09 and 1.6 < t < 4.5


def eye_flare(t):
    """Los ojos se encienden en latidos (1 = normal, mas = destello)."""
    return 1.0 + 1.4 * max(0.0, math.sin(t * 3.1)) ** 10 + (0.8 if 2.3 <= t < 2.5 else 0.0)


def skull_layer(t, presence=1.0, cx=640, cy=385, size=1.0, rock=1.0, jaw=None, roll=0.0, yaw=None, blink=False, cell=None):
    """Capa RGBA (WxH) con la calavera en perspectiva, luz roja de los ojos y su mascara de ojos.
    Tambien devuelve la posicion de los ojos en pantalla."""
    sp, em = sprite(jaw_open(t) if jaw is None else jaw, cell, blink)
    if yaw is None:
        yaw = rock * (0.10 * math.sin(t * 1.25) + 0.035 * math.sin(t * 3.3))
    sc = size * (1.0 + 0.012 * math.sin(t * 2.3))
    sp, em = prep(sp, roll), prep(em, roll)
    sp2, co = persp(sp, yaw, sc)
    em2 = em.transform(sp2.size, Image.PERSPECTIVE, co, Image.BILINEAR)
    # luz roja que lanzan los ojos sobre la cara (y mas fuerte en los latidos)
    pulse = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 6.0))
    ra = red_amt(t)
    lightm = np.asarray(em2.filter(ImageFilter.GaussianBlur(46)), np.float32) / 255.0
    lightm = np.clip(lightm * 3.4, 0, 1)[:, :, None]
    arr = np.asarray(sp2, np.float32).copy()
    a = arr[:, :, 3:4] / 255.0
    lum = arr[:, :, :3].mean(axis=2, keepdims=True) / 255.0
    red = np.array((255, 30, 40), np.float32)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * (1 - 0.35 * lightm * pulse * min(1.0, ra + 0.3)) +
                            red * lightm * (0.35 + 0.7 * lum) * 0.55 * pulse * min(1.3, ra + 0.3), 0, 255)
    # luz roja rasante en los bordes (lado derecho) como contraluz
    h2, w2 = arr.shape[:2]
    xs = np.linspace(-1, 1, w2, dtype=np.float32)[None, :, None]
    rim = np.clip(xs * 1.4 - 0.55, 0, 1) * a
    arr[:, :, :3] = np.clip(arr[:, :, :3] + np.array((190, 10, 30), np.float32) * rim * 0.5 * (0.5 + ra * 0.5), 0, 255)
    sp3 = Image.fromarray(arr.astype(np.uint8), "RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = int(cx - sp3.width / 2), int(cy - sp3.height / 2)
    layer.paste(sp3, (ox, oy), sp3)
    eyes_layer = Image.new("L", (W, H), 0)
    eyes_layer.paste(em2, (ox, oy))
    eyes_layer = ImageChops.multiply(eyes_layer, layer.getchannel("A"))
    p = presence
    if p < 1.0:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * p)))
        eyes_layer = eyes_layer.point(lambda v: int(v * p))
    # posicion aproximada de los ojos (centroides de la mascara)
    e = np.asarray(eyes_layer, np.float32)
    ys, xs_ = np.nonzero(e > 128)
    exy = [(cx - 100, cy - 60), (cx + 100, cy - 60)]
    if len(xs_) > 20:
        L = xs_ < cx
        if L.any() and (~L).any():
            exy = [(float(xs_[L].mean()), float(ys[L].mean())), (float(xs_[~L].mean()), float(ys[~L].mean()))]
    return layer, eyes_layer, exy


def red_ambient(img, t, k):
    """Suma luz roja de ambiente: halo central + bordes de pantalla."""
    if k <= 0:
        return img
    b = np.asarray(img, np.float32)
    center = BG_GLOW[:, :, None] * np.array((120, 6, 18), np.float32) * k
    edge = np.clip(1.0 - VIGNETTE, 0, 1)[:, :, None] * np.array((95, 0, 10), np.float32) * k * 0.9
    return Image.fromarray(np.clip(b + center + edge, 0, 255).astype(np.uint8), "RGB")


# ----------------------------------------------------------------- composicion de un frame
def render_frame(i):
    t = i / FPS
    img = background(t)
    draw_stars(img, t)

    if t < 1.0 or t > 6.9:
        return finish(img, t, i)

    tt = t - 1.0
    rng = random.Random(i)
    appear = out_back(tt / 0.45)
    pres = clamp(tt / 0.12)
    roll, yaw, hdx, hdy = head_motion(t)
    cy = 385 + hdy
    shake = hdx
    if tt < 0.7:
        shake += 7.0 * (1 - tt / 0.7) * math.sin(t * 40)
    elif 4.2 <= t < 4.6:
        shake += 4.0 * math.sin(t * 60)                  # tiembla antes del glitch
    flare = eye_flare(t)
    glitch = clamp((t - 4.6) / 0.45)
    jx = rng.uniform(-8, 8) * glitch

    # --- iluminacion roja de ambiente + rayos (detras)
    bl, bcol = bolts(t)
    flash = 0.45 if bl.getbbox() else 0.0
    img = red_ambient(img, t, red_amt(t) + flash)
    img = add_rgba(img, rays(t))
    img = add_rgba(img, shock_ring(t))

    # --- calavera
    skull, eyes, exy = skull_layer(t, pres, cx=640 + jx + shake, cy=cy, size=(0.35 + 0.65 * appear) * 1.2,
                                   roll=roll, yaw=yaw, blink=blink_at(t))
    seed = i * 31 + 5
    skull = whiten(skull, glitch, seed)

    # --- brillos
    img = add_rgba(img, glow_of(skull, 30, VIOLET, 0.8))
    img = add_rgba(img, glow_of(skull, 70, RED, 0.75 * clamp(red_amt(t), 0, 1.4)))
    img = add_rgba(img, eye_beams(t, exy, clamp((t - 1.4) / 0.6) * (1 - glitch)))
    base = img.convert("RGBA")
    base.alpha_composite(skull)
    img = base.convert("RGB")
    eg = Image.new("RGBA", (W, H), RED + (0,))
    eg.putalpha(eyes)
    img = add_rgba(img, glow_of(eg, 16, RED, 2.2 * flare))
    img = add_rgba(img, glow_of(eg, 48, (255, 10, 30), 1.4 * flare))
    # rayos electricos
    img = add_rgba(img, glow_of(bl, 9, bcol, 1.8))
    img = add_rgba(img, bl)
    return finish(img, t, i)


# ----------------------------------------------------------------- post: glitch + desintegracion
def finish(img, t, i):
    arr = np.asarray(img, np.uint8).copy()
    rng = np.random.default_rng(i * 977 + 3)
    g = clamp((t - 4.6) / 0.7)
    if g > 0:
        # bandas horizontales desplazadas
        for _ in range(int(4 + 14 * g)):
            y0 = int(rng.integers(0, H - 20))
            hh = int(rng.integers(4, 40))
            dx = int(rng.integers(-90, 90) * g)
            arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], dx, axis=1)
        # separacion RGB
        sh = int(16 * g)
        arr[:, :, 0] = np.roll(arr[:, :, 0], -sh, axis=1)
        arr[:, :, 2] = np.roll(arr[:, :, 2], sh, axis=1)
        # ruido de bloques de colores
        n = int(450 * g)
        ys = rng.integers(0, H - 4, n)
        xs = rng.integers(0, W - 4, n)
        for y, x in zip(ys, xs):
            arr[y:y + 3, x:x + 3] = rng.integers(0, 255, 3)
    d = clamp((t - 5.2) / 1.4)
    if d > 0:
        bs = int(lerp(6, 22, d))
        small = Image.fromarray(arr).resize((W // bs, H // bs), Image.BOX)
        pix = np.asarray(small.resize((W, H), Image.NEAREST), np.float32)
        keep = (rng.random((H // bs + 1, W // bs + 1)) > d ** 0.7).astype(np.float32)
        keep = np.kron(keep, np.ones((bs, bs), np.float32))[:H, :W, None]
        lum = pix.mean(axis=2, keepdims=True)
        # los bloques que "sobreviven" flotan; el resto cae a oscuro
        mixed = pix * keep + pix * 0.12 * (1 - keep)
        fade = 1.0 - smooth((t - 5.9) / 0.7)
        arr = np.clip(mixed * (0.15 + 0.85 * fade) + 0 * lum, 0, 255).astype(np.uint8)
        if t > 6.5:
            arr = (arr.astype(np.float32) * (1 - smooth((t - 6.5) / 0.3))).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


# ----------------------------------------------------------------- salida
def save_frame(args):
    i, out_dir = args
    im = render_frame(i).resize((OW, OH), Image.LANCZOS)
    q = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    q.save(os.path.join(out_dir, "f%03d.png" % i), optimize=True)
    return i


def main():
    only = None
    if "--only" in sys.argv:
        only = [int(x) for x in sys.argv[sys.argv.index("--only") + 1:]]
    out_dir = os.path.abspath(OUT_DIR if only is None else "preview_frames")
    os.makedirs(out_dir, exist_ok=True)
    idx = only if only is not None else list(range(NF))
    with Pool(os.cpu_count() or 1) as p:
        for n, _ in enumerate(p.imap_unordered(save_frame, [(i, out_dir) for i in idx])):
            if n % 20 == 0:
                print("frame", n, "/", len(idx), flush=True)
    print("listo ->", out_dir)


if __name__ == "__main__":
    main()
