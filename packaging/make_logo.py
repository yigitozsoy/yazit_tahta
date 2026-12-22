"""yazıt logosu: Göktürk "y" harfi (kalın bir "D" gibi: solda dikey gövde, düz üst ve alt kollar, sağda yarım daire;
her yerde aynı kalınlıkta çizgi, tırnaksız). kamug'un logo üreticisiyle (kamug\\packaging\\make_logo.py) aynı tarz.

Üretir (Pillow gerekir):
  yazit/assets/logo.png — beyaz harf, saydam (arayüzde tema rengine boyanır); eski logoyla aynı 262×306 tuval
  yazit/assets/logo.ico — açık gri yuvarlak kare üstünde koyu harf, 16–256 px
  yazit/assets/snip.ico — aynı zemin, kement (yakalama ilmeği), sağ alt köşede küçük harf ("yazıt alıntı" kısayolu)
Logo değişirse bir kez çalıştırılır:
    python packaging/make_logo.py
"""
import math
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "yazit", "assets")
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]

# Harf, yükseklik = 1 birim. Gövde + düz kollar STRAIGHT kadar, sonra sağda yarım daire (yatay yarıçap RX;
# 0,5 tam daire olurdu, biraz dar tutuldu). İç boşluk her yandan T içeride → çizgi her yerde aynı kalınlıkta.
T = 0.17                        # çizgi kalınlığı (kamug'un "k"sı 0,135; D'nin iç boşluğu büyük, biraz kalın)
STRAIGHT = 0.27                 # yarım dairenin merkezi (sol kenardan); T'den küçük olamaz
RX = 0.39                       # yarım dairenin yatay yarıçapı (dikeyde 0,5)
W = STRAIGHT + RX               # harf genişliği
INK = (24, 24, 24, 255)         # simgede harf rengi (kamug ile aynı)


def glyph_mask(h, ss=1):
    """Harfin alfa maskesi: genişlik W·h, yükseklik h (piksel, ss kat büyük çizilir sonra küçültülür)."""
    H = round(h * ss)
    Wp = round(W * h * ss)
    m = Image.new("L", (Wp + 2 * ss, H), 0)
    d = ImageDraw.Draw(m)
    cx, rx, t = STRAIGHT * H, RX * H, T * H
    # dış biçim: dikdörtgen (gövde + düz kollar) + sağda yarım daire
    d.rectangle([0, 0, cx, H - 1], fill=255)
    d.pieslice([cx - rx, 0, cx + rx, H - 1], -90, 90, fill=255)
    # iç boşluk: aynı biçim, her yandan t içeride
    if cx > t:
        d.rectangle([t, t, cx, H - 1 - t], fill=0)
    d.pieslice([cx - (rx - t), t, cx + (rx - t), H - 1 - t], -90, 90, fill=0)
    m = m.crop((0, 0, Wp, H))
    if ss > 1:
        m = m.resize((max(1, round(Wp / ss)), max(1, round(H / ss))), Image.LANCZOS)
    return m


def paste_glyph(img, x, y, h, color, ss=1):
    m = glyph_mask(h, ss)
    img.paste(Image.new("RGBA", m.size, color), (round(x), round(y)), m)


def make_png(path):
    w, h = 262, 306                              # eski Δ logosuyla aynı tuval (yerleşim değişmesin)
    gh = h - 60
    img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    paste_glyph(img, (w - W * gh) / 2, 30, gh, (255, 255, 255, 255), ss=8)
    img.save(path)


# Kement (256'lık karede): tek kalınlıkta, kesintisiz tek çizgi. Yatık ilmek döner, kendi üstünden geçip (altta kalan
# parça ince bir boşlukla kesilir) sola kıvrılarak iner.
LOOP = (128, 92, 84, 50, -10)      # merkez x, y, yarıçaplar, eğim (derece)
CROSS_AT = 58                      # ipin ilmekten ayrıldığı açı
TAIL = (74, (72, 146), (66, 214))  # ayrılırken teğet uzunluğu, ikinci kontrol noktası, uç
GAP = 9
SNIP_GLYPH_H = 58 / 256


def _loop_pt(deg):
    cx, cy, rx, ry, tilt = LOOP
    a, k = math.radians(deg), math.radians(tilt)
    x, y = rx * math.cos(a), ry * math.sin(a)
    return cx + x * math.cos(k) - y * math.sin(k), cy + x * math.sin(k) + y * math.cos(k)


def lasso_mask(n, size):
    u = n / 256
    w = 19 if size >= 48 else 22 if size >= 24 else 25
    gap = GAP if size >= 48 else 12
    p0, p1 = _loop_pt(CROSS_AT), _loop_pt(CROSS_AT + 1)
    L = math.dist(p0, p1)
    k, c2, end = TAIL
    c1 = (p0[0] + (p1[0] - p0[0]) / L * k, p0[1] + (p1[1] - p0[1]) / L * k)
    tail = []
    for i in range(401):
        t = i / 400
        a = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        tail.append(tuple(sum(q * p[j] for q, p in zip(a, (p0, c1, c2, end))) for j in (0, 1)))
    m = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(m)

    def stroke(pts, width, v):
        r = width / 2
        for x, y in pts:
            d.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], fill=v)
    stroke([_loop_pt(CROSS_AT + i / 3) for i in range(541)], w, 255)          # ilmeğin alttan başlayan yarısı
    stroke(tail, w + 2 * gap, 0)                                              # ipin geçtiği yerde boşluk
    stroke([_loop_pt(CROSS_AT + 180 + i / 3) for i in range(541)], w, 255)    # üst yarı + ip
    stroke(tail, w, 255)
    return m


def tile(size, snip=False, ss=8):
    n = size * ss
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    grad = Image.new("RGBA", (n, n))
    gd = ImageDraw.Draw(grad)
    for yy in range(n):                          # üstten alta açık griden biraz koyuya
        v = int(236 - (236 - 191) * yy / max(1, n - 1))
        gd.line([(0, yy), (n, yy)], fill=(v, v, v, 255))
    mask = Image.new("L", (n, n), 0)
    r = int(n * 0.19)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], r, fill=255)
    img.paste(grad, (0, 0), mask)
    ImageDraw.Draw(img).rounded_rectangle([ss // 2, ss // 2, n - 1 - ss // 2, n - 1 - ss // 2], r,
                                          outline=(150, 150, 150, 255), width=max(1, ss // 2))
    if snip:   # ekran alıntısı: kement; harf sağ alt köşede küçük (16–20 pikselde okunmaz, konmaz)
        img.paste(Image.new("RGBA", (n, n), INK), (0, 0), lasso_mask(n, size))
        if size >= 24:
            gh = n * (SNIP_GLYPH_H if size >= 48 else 0.29)
            paste_glyph(img, n * 0.885 - W * gh, n * 0.885 - gh, gh, INK)
        return img.resize((size, size), Image.LANCZOS)
    else:
        gh = n * (0.60 if size > 24 else 0.68)
    paste_glyph(img, (n - W * gh) / 2, (n - gh) / 2, gh, INK)
    return img.resize((size, size), Image.LANCZOS)


def make_ico(path, snip=False):
    imgs = [tile(s, snip) for s in SIZES]
    imgs[-1].save(path, sizes=[(s, s) for s in SIZES], append_images=imgs[:-1])


if __name__ == "__main__":
    make_png(os.path.join(ASSETS, "logo.png"))
    make_ico(os.path.join(ASSETS, "logo.ico"))
    make_ico(os.path.join(ASSETS, "snip.ico"), snip=True)
    print("logo.png + logo.ico + snip.ico üretildi")
