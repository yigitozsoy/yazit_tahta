"""Çizim yumuşatma (saf hesap): fareyle çizerken elin titremesi ve piksel basamakları süzülür.

Ham noktalar önce eğriyle birleştirilip eşit aralıkla örneklenir, sonra yol boyunca iki yönlü Gauss ortalaması
alınır. İki yönlü olduğu için çizgi imlecin gerisinde kalmaz ve kıvrımlar bir yana kaymaz; uçlarda pencere daralır:
çizgi tam basılan noktada başlar, tam imleçte biter. Yalnızca imlece yakın kısa kuyruk her harekette yeniden hesaplanır."""
import math

LEVELS = ("off", "light", "normal", "strong")
SIGMA = {"light": 2.0, "normal": 4.0, "strong": 8.0}      # ekran pikseli
DEFAULT = "normal"
EMIT = 3          # canlı çizimde kaç örnekte bir nokta verilir


def sigma():
    from .config import prefs
    return SIGMA.get(prefs.get("mouse_smooth", DEFAULT), 0.0)


class Smoother:
    """sigma: ekran pikseli, zoom: görünüm ölçeği; noktalar sahne koordinatında (x, y)."""

    def __init__(self, x, y, sigma, zoom=1.0):
        self.step = 1.0 / max(zoom, 1e-6)
        self.win = max(1, int(math.ceil(sigma * 2.5)))
        self.k = [math.exp(-(i * i) / (2.0 * sigma * sigma)) for i in range(self.win + 1)]
        self.raw = [(x, y)]
        self.s = [(x, y)]         # kesinleşen örnekler
        self._end = (x, y)        # örneklenen eğrinin şimdiki ucu (son iki ham noktanın ortası)
        self._sent = 0            # canlı çizime verilen son örnek

    def add(self, x, y):
        """Yeni fare noktası; bir pikselden kısa hareket yok sayılır (False)."""
        px, py = self.raw[-1]
        if math.hypot(x - px, y - py) < self.step * 0.99:
            return False
        self.raw.append((x, y))
        mid = ((px + x) / 2, (py + y) / 2)
        self._curve(self._end, (px, py), mid, self.s)
        self._end = mid
        return True

    def _curve(self, a, c, b, out):
        n = max(1, int(round((math.dist(a, c) + math.dist(c, b)) / self.step)))
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            out.append((u * u * a[0] + 2 * u * t * c[0] + t * t * b[0],
                        u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]))

    def _all(self):
        if len(self.raw) < 2:
            return self.s
        tail = []
        self._curve(self._end, self._end, self.raw[-1], tail)
        return self.s + tail

    def _at(self, s, i):
        w = min(self.win, i, len(s) - 1 - i)
        k = self.k
        x, y = s[i]
        n = 1.0
        for j in range(1, w + 1):
            a, b, g = s[i - j], s[i + j], k[j]
            x += (a[0] + b[0]) * g
            y += (a[1] + b[1]) * g
            n += 2 * g
        return x / n, y / n

    def live(self):
        """(artık değişmeyecek yeni noktalar, imlece uzanan geçici kuyruk)."""
        s = self._all()
        new, last = [], len(self.s) - 1 - self.win
        while self._sent + EMIT <= last:
            self._sent += EMIT
            new.append(self._at(s, self._sent))
        tail = [self._at(s, i) for i in range(self._sent + EMIT, len(s) - 1, EMIT)]
        if len(s) > 1:
            tail.append(s[-1])
        return new, tail

    def final(self):
        s = self._all()
        return [self._at(s, i) for i in range(len(s))]
