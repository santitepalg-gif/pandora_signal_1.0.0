"""Mapa de pixeles de la calavera (29x39 celdas) generado a partir de la referencia.
Niveles: -1 vacio, 0 contorno/oscuro, 1..5 de sombra a brillo. 'E' = ojo (se pinta de rojo)."""
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw

NX, NY = 29, 39
CX = 14.0
JAW_ROW = 33                 # desde aqui baja la mandibula (dientes inferiores + menton)
JAW_GAP = (9, 20)            # columnas del hueco oscuro de la boca al abrir

def _shape():
    S = Image.new("L", (NX * 8, NY * 8), 0)
    d = ImageDraw.Draw(S)
    k = 8
    def poly(pts): d.polygon([(x * k, y * k) for x, y in pts], fill=255)
    def ell(cx, cy, rx, ry): d.ellipse(((cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k), fill=255)
    ell(14.5, 11.3, 13.2, 11.4)                                  # craneo
    poly([(1.0, 14), (28, 14), (28.6, 20), (28.2, 24.3), (26, 25.6), (24, 33), (21, 36), (18, 38.9),
          (11, 38.9), (8, 36), (5, 33), (3, 25.6), (0.4, 24.3), (0.4, 20)])   # cara/pomulos/mandibula
    return np.asarray(S.resize((NX, NY), Image.BOX), np.float32) / 255.0

def lower_face(out):
    """Parte baja de la cara como la referencia: cuencas laterales oscuras con borde gris, maxilar,
    dientes superiores (barras blancas con huecos negros), dientes inferiores y menton redondeado."""
    out[27:, :] = -1
    c = 14
    hw = {27: 11.5, 28: 10.5, 29: 10, 30: 9.5, 31: 9.5, 32: 9, 33: 8.5, 34: 7.5, 35: 6.5, 36: 5.5, 37: 4.5}
    for y, h in hw.items():
        for x in range(NX):
            if abs(x - c) <= h:
                out[y, x] = 0
    # borde gris (2 celdas dentro del contorno negro); mas claro hacia abajo; luz desde la izquierda
    for y in range(27, 35):
        h = hw[y]
        for x in range(NX):
            d = abs(x - c)
            if h - 2.6 < d <= h - 0.6:
                lv = min(5, 2 + (y - 27) // 2 + (1 if (h - d) > 1.6 else 0))
                if x > c:
                    lv = max(1, lv - 1)
                out[y, x] = lv
    # maxilar bajo la nariz
    for y in (27, 28):
        for x in range(c - 4, c + 5):
            out[y, x] = 5 if abs(x - c) < 3 else 3
    out[27, c - 1:c + 2] = 4
    # dientes superiores: barras blancas en columnas pares, huecos negros
    for y in range(29, 33):
        for x in range(c - 5, c + 6):
            if (x - c) % 2 == 0:
                out[y, x] = 5 if x <= c else 4
            else:
                out[y, x] = 0
        out[y, c - 6] = 0
        out[y, c + 6] = 0
    # dientes inferiores (entre los superiores) + menton
    for y in (33, 34):
        for x in range(c - 5, c + 6):
            out[y, x] = 4 if (x - c) % 2 else 0
        out[y, c - 6:c - 5] = 3
        out[y, c + 6:c + 7] = 2
    for y, lv in ((35, 3), (36, 4), (37, 5)):
        h = hw[y]
        for x in range(NX):
            d = abs(x - c)
            if d <= h - 1.0:
                out[y, x] = lv if (d < h - 2.0) else max(1, lv - 2)
        if y == 35:
            out[y, c] = 0
            out[y, c - 2] = 0
            out[y, c + 2] = 0
    out[35, c] = 0
    out[38, c - 4:c + 5] = 0
    return out


def build():
    sil = _shape() > 0.5
    # --- huecos (cuencas y nariz)
    hole = Image.new("L", (NX * 8, NY * 8), 0)
    d = ImageDraw.Draw(hole)
    k = 8
    for sx in (1, -1):
        pts = [(2.8, 16.6), (6.5, 15.4), (11.4, 17.8), (11.8, 20.2), (10.8, 22.4), (7.5, 23.2), (4.3, 22.6), (2.6, 20.4)]
        d.polygon([((x if sx == 1 else NX - x) * k, y * k) for x, y in pts], fill=255)
    d.polygon([(13.3 * k, 21.6 * k), (15.7 * k, 21.6 * k), (17.4 * k, 25.0 * k), (16.4 * k, 26.4 * k),
               (12.6 * k, 26.4 * k), (11.6 * k, 25.0 * k)], fill=255)
    holes = np.asarray(hole.resize((NX, NY), Image.BOX), np.float32) / 255.0 > 0.5
    # --- dientes: ranuras verticales oscuras
    teeth = np.zeros_like(holes)
    for x in range(8, 21):
        if (x - 8) % 2 == 1:
            teeth[28:34, x] = True
    # espacio oscuro tras los dientes
    mouth = np.zeros_like(holes); mouth[27:35, 7:22] = True
    # --- altura (domo) y luz arriba-izquierda
    inside = sil & ~holes
    dist = ndi.distance_transform_edt(sil)
    hgt = np.minimum(dist / 11.0, 1.0)
    hgt = ndi.gaussian_filter(hgt, 1.0)
    gy, gx = np.gradient(hgt)
    light = -(gx * 0.8 + gy * 0.9)                       # luz desde arriba-izquierda
    base = 0.40 + 0.50 * hgt + 2.4 * light
    lvl = np.clip(np.round(base * 5.4), 1, 5).astype(int)
    # frente y pomulos mas brillantes, sienes oscuras
    yy, xx = np.mgrid[0:NY, 0:NX]
    lvl = np.where((yy >= 12) & (yy <= 14) & (hgt > 0.3) & (xx < CX + 3), 5, lvl)   # arco de las cejas
    lvl = np.where((yy >= 21) & (yy <= 24) & (np.abs(xx - CX) > 11), 4, lvl)   # pomulos
    temple = (np.abs(xx - CX) > 11.0) & (yy >= 3) & (yy <= 13)
    lvl = np.where(temple, np.minimum(lvl, 3), lvl)
    lvl = np.where((yy >= 25) & (hgt > 0.0), np.maximum(np.minimum(lvl, 4), 2), lvl)  # mandibula algo mas oscura
    # sombra de los lados (derecha) para dar volumen
    lvl = np.where((xx > CX + 8) & (lvl >= 3), lvl - 1, lvl)
    lvl = np.where((xx < CX - 8) & (xx > 2) & (lvl == 5) & (yy > 12), 4, lvl)
    # --- contorno
    edge = sil & ~ndi.binary_erosion(sil)
    out = np.full((NY, NX), -1, int)
    out[sil] = lvl[sil]
    out[edge] = 0
    out[holes] = 0
    # contorno grueso de las cuencas: borde de 1 celda con nivel 1-2
    rim = ndi.binary_dilation(holes) & ~holes & sil
    out[rim] = np.minimum(out[rim], 3)
    # sombra bajo la ceja
    out[mouth & sil & ~holes] = 0
    out[teeth & sil] = 0
    # dientes claros
    for x in range(8, 21):
        if (x - 8) % 2 == 0:
            out[28:33, x] = 5 if x < CX else 4
            out[27, x] = 4
    out[33, 8:21] = 2
    # lineas del craneo (suturas) y mellas
    for y, x in [(2, 14), (3, 14), (4, 15), (5, 15), (6, 14), (7, 14), (8, 15), (9, 15)]:
        out[y, x] = 3 if out[y, x] > 0 else out[y, x]
    # huecos de las sienes
    for (y, x) in [(9, 3), (10, 3), (9, 25), (10, 25), (10, 8), (10, 20), (11, 10), (11, 18)]:
        if out[y, x] > 0: out[y, x] = 0
    # ojos: nucleo dentro de cada cuenca (se pintan de rojo)
    eyes = np.zeros((NY, NX), bool)
    for sx in (0, 1):
        for (y, x0, x1) in [(18, 8, 10), (19, 5, 10), (20, 5, 9), (21, 6, 8)]:
            xs = range(x0, x1 + 1)
            for x in xs:
                eyes[y, x if sx == 0 else NX - 1 - x] = True
    lower_face(out)
    return out, eyes, mouth

if __name__ == "__main__":
    out, eyes, mouth = build()
    for j in range(NY):
        print("".join("." if v < 0 else ("E" if eyes[j, i] else str(v)) for i, v in enumerate(out[j])))
    pal = {-1: (255, 255, 255), 0: (10, 10, 10), 1: (60, 60, 70), 2: (110, 110, 125), 3: (160, 160, 175), 4: (205, 205, 215), 5: (250, 250, 255)}
    im = np.zeros((NY, NX, 3), np.uint8)
    for j in range(NY):
        for i in range(NX):
            im[j, i] = (255, 0, 0) if eyes[j, i] else pal[int(out[j, i])]
    Image.fromarray(im).resize((NX * 12, NY * 12), Image.NEAREST).save("map_preview.png")
