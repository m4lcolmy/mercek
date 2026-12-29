"""OCR ölçütü: noktalama ve hareke dışındaki harf, rakam ve boşluk hataları."""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from waraqa.alphabet import strip_diacritics

SET = KOK / "deneme/set"
NOKTALAMA = re.compile(r"[^\w\s\ufdfa\ufd41]|_")
RAKAM = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def yalin(t, sayfa):
    t = strip_diacritics(t).replace("ـ", "").replace("ٱ", "ا").translate(RAKAM)
    # cilt/sayfa: ٣/٩٤ ile ٩٤/٣ ekranda aynı görünür, sırası sayılmaz
    t = re.sub(r"(\d+)\s*/\s*(\d+)", lambda m: " ".join(sorted(m.groups())), t)
    t = re.sub(r"\s+", " ", NOKTALAMA.sub(" ", t)).strip()
    # 12 ve 13. sayfalar sondaki ي'yi noktasız basıyor: ikisi de doğru sayılır
    return re.sub(r"ى\b", "ي", t) if sayfa in ("12", "13") else t


def islemler(a, b):
    """okunan a → doğru b için en kısa düzeltme listesi [(okunan, doğru)]."""
    m = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        for j in range(len(b) + 1):
            m[i][j] = max(i, j) if not i or not j else min(m[i-1][j] + 1, m[i][j-1] + 1, m[i-1][j-1] + (a[i-1] != b[j-1]))
    i, j, c = len(a), len(b), []
    while i or j:
        if i and j and m[i][j] == m[i-1][j-1] + (a[i-1] != b[j-1]):
            if a[i-1] != b[j-1]:
                c.append((a[i-1], b[j-1]))
            i, j = i - 1, j - 1
        elif i and m[i][j] == m[i-1][j] + 1:
            c.append((a[i-1], "∅")); i -= 1
        else:
            c.append(("∅", b[j-1])); j -= 1
    return c


def yukle():
    return json.loads((SET / "set.json").read_text())


def olc(kayitlar, okunan, ayrinti=0, ad=""):
    """okunan: kayıtlarla aynı sırada metinler. Tür ve sayfa başına yanlış kare oranı ile harf hatası."""
    t = defaultdict(lambda: [0, 0, 0, 0])
    karisan, ornek = Counter(), []
    for k, o in zip(kayitlar, okunan):
        d, y = yalin(k["metin"], k["sayfa"]), yalin(o.replace("\n", " "), k["sayfa"])
        h = islemler(y, d) if y != d else []
        karisan.update(h)
        if h:
            ornek.append((k["dosya"], y, d))
        for anahtar in (k["tur"], "s" + k["sayfa"], "s" + k["sayfa"] + " " + k["tur"]):
            v = t[anahtar]
            v[0] += 1; v[1] += bool(h); v[2] += len(h); v[3] += len(d)
    satir = "  ".join(f"{a} {t[a][1]}/{t[a][0]}" for a in ("kelime", "ibare", "satir")) + " | " + "  ".join(
        f"{a} {100 * t[a][2] / max(1, t[a][3]):.2f}%" for a in ("s12", "s13", "s14", "s15"))
    toplam = [sum(t[a][i] for a in ("kelime", "ibare", "satir")) for i in range(4)]
    print(f"{ad:28} harf hatası {toplam[2]:4} ({100 * toplam[2] / toplam[3]:.2f}%)  yanlış kare: {satir}")
    if ayrinti:
        print("  karışan:", "  ".join(f"{a}→{b}×{n}" for (a, b), n in karisan.most_common(ayrinti)))
        for x in ornek[:: max(1, len(ornek) // (ayrinti * 2))]:
            print("   ", *x, sep=" | ")
    return toplam[2]
