import json
import re
import sys

import config

PATH_ONTOLOGI = config.ROOT / ".private" / "K05_M1P1" / "K05_M1P1_ontologi.owl"
PATH_RINGKASAN = config.ROOT / "data" / "ontologi" / "ringkasan_ontologi.json"

SINONIM = {
    "guide": ["pemandu", "pemandu gunung", "guide"],
    "pemandu": ["guide", "pemandu gunung"],
    "to": ["trekking organizer", "TO"],
    "trekking organizer": ["TO", "jasa TO"],
    "pendaki": ["pendaki nusantara", "pendaki mancanegara", "calon pendaki"],
    "pendaki mancanegara": ["pendaki asing", "warga asing", "pendaki"],
    "pendaki nusantara": ["pendaki lokal", "pendaki"],
    "etiket": ["e-tiket", "eTiket", "tiket"],
    "overtime": ["kelebihan hari", "kelebihan durasi"],
    "refund": ["pengembalian dana", "pengembalian"],
    "asuransi": ["premi asuransi", "asuransi premium", "asuransi standar"],
    "pelanggaran": ["pelanggaran ringan", "pelanggaran sedang", "pelanggaran berat"],
    "check in": ["check-in", "pemeriksaan masuk"],
    "check out": ["check-out", "pemeriksaan keluar"],
    "pack in": ["pack-in"],
    "pack out": ["pack-out"],
    "sampah": ["trash bag", "checklist sampah", "wadah guna ulang"],
    "blacklist": ["daftar cekal", "cekal"],
    "penyedia": ["penyedia jasa makanan dan minuman", "penyedia jasa"],
    "wallet": [],
}

_HIERARKI = None

def _normalisasi(nama_kelas):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", nama_kelas).lower()

def _muat_hierarki():
    global _HIERARKI
    if _HIERARKI is not None:
        return _HIERARKI
    _HIERARKI = {}

    if PATH_RINGKASAN.exists():
        try:
            data = json.loads(PATH_RINGKASAN.read_text(encoding="utf-8"))
            for sub, supers in (data.get("subkelas_dari") or {}).items():
                for sup in supers:
                    a, b = _normalisasi(sub), _normalisasi(sup)
                    _HIERARKI.setdefault(a, set()).add(b)
                    _HIERARKI.setdefault(b, set()).add(a)
            for kelas in data.get("kelas") or []:
                _HIERARKI.setdefault(_normalisasi(kelas), set())
            return _HIERARKI
        except (OSError, ValueError) as e:
            print(f"[perluasan_kueri] ringkasan ontologi tidak terbaca: {e}", file=sys.stderr)

    if not PATH_ONTOLOGI.exists():
        return _HIERARKI
    try:
        import rdflib
        from rdflib.namespace import RDFS
    except Exception:
        return _HIERARKI

    try:
        g = rdflib.Graph()
        g.parse(str(PATH_ONTOLOGI))
    except Exception as e:
        print(f"[perluasan_kueri] gagal memuat ontologi: {e}", file=sys.stderr)
        return _HIERARKI

    def nama(uri):
        return str(uri).split("#")[-1]

    for sub, _, sup in g.triples((None, RDFS.subClassOf, None)):
        if not str(sup).startswith("http") or not str(sub).startswith("http"):
            continue
        a, b = nama(sub), nama(sup)
        _HIERARKI.setdefault(a.lower(), set()).add(b.lower())
        _HIERARKI.setdefault(b.lower(), set()).add(a.lower())
    return _HIERARKI

def _pecah_kata_frasa(teks):
    teks = teks.lower()
    return set(re.findall(r"[a-z]+", teks))

def perluas(pertanyaan):
    tambahan = []
    rendah = pertanyaan.lower()

    terpakai = rendah
    for kunci in sorted(SINONIM, key=len, reverse=True):
        if kunci in terpakai:
            tambahan.extend(SINONIM[kunci])
            terpakai = terpakai.replace(kunci, " ")

    hierarki = _muat_hierarki()
    kata = _pecah_kata_frasa(pertanyaan)
    for istilah, terkait in hierarki.items():
        if istilah in kata:
            tambahan.extend(terkait)

    tambahan = [t for t in dict.fromkeys(tambahan) if t and t.lower() not in rendah]
    if not tambahan:
        return pertanyaan
    return pertanyaan + " " + " ".join(tambahan)

if __name__ == "__main__":
    for contoh in (
        "Apakah guide wajib bersertifikat?",
        "Bagaimana ketentuan overtime bagi pendaki?",
        "Apakah pendaki mancanegara wajib memakai TO?",
    ):
        print(contoh, "->", perluas(contoh))
