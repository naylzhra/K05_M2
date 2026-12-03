import json
import re
import sys

import config

POSITIF = {"ya", "boleh", "dapat", "diizinkan", "diperbolehkan", "sah", "valid", "benar",
           "memenuhi", "sesuai", "pelanggaran", "emas", "perak", "perunggu", "berwenang"}
NEGATIF = {"tidak", "bukan", "belum", "dilarang", "tidak boleh", "tidak valid",
           "tidak sesuai", "tidak memenuhi", "gagal"}

TANDA = "[usulan-otomatis]"

def _kata(teks):
    return re.findall(r"[a-z0-9]+", (teks or "").lower())

def _polaritas(teks):
    kata = _kata(teks)
    if not kata:
        return None

    utama = re.split(r"[,.;]", (teks or "").lower())[0]
    kata_utama = _kata(utama)[:14]

    if kata[0] in ("tidak", "bukan", "belum", "gagal"):
        return False
    if kata[0] in POSITIF:
        return True
    if any(k in kata_utama for k in ("tidak", "belum", "bukan", "gagal")):
        return False
    if any(k in kata_utama for k in ("ya", "boleh", "dapat", "diizinkan", "valid",
                                     "memenuhi", "sesuai", "berwenang")):
        return True
    return None

def _abstain(keluaran):
    return bool(keluaran.get("abstain"))

KATEGORI = ("pelanggaran ringan", "pelanggaran sedang", "pelanggaran berat")

def _kategori(teks):
    t = (teks or "").lower()
    penanda = ["menghasilkan", "menjadi", "adalah", "termasuk", "kategori", "berupa"]
    for p in penanda:
        for m in re.finditer(p, t):
            ekor = t[m.end():]
            posisi = [(ekor.find(k), k) for k in KATEGORI if k in ekor]
            if posisi:
                posisi.sort()
                return posisi[0][1]

    posisi = [(t.find(k), k) for k in KATEGORI if k in t]
    if not posisi:
        return None
    posisi.sort()
    return posisi[0][1]

def _nilai_satu(item, keluaran):
    harap = item["jawaban_benar"]
    jenis = item["jenis"]

    if jenis == "tak_terjawab" or str(harap).strip().lower() == "abstain":
        return _abstain(keluaran), ("abstain sesuai harapan" if _abstain(keluaran)
                                    else "seharusnya abstain tetapi sistem menjawab")

    if _abstain(keluaran):
        return False, "sistem abstain padahal jawaban tersedia di korpus"

    kategori_harap = _kategori(harap)
    if kategori_harap:
        kategori_jawab = _kategori(keluaran.get("jawaban"))
        if kategori_jawab is None:
            return False, f"jawaban tidak menyebut kategori (harap {kategori_harap})"
        return kategori_jawab == kategori_harap, (
            f"kategori harap={kategori_harap}, jawab={kategori_jawab}")

    pol_harap = _polaritas(harap)
    pol_jawab = _polaritas(keluaran.get("jawaban"))
    if pol_harap is not None and pol_jawab is not None:
        return pol_harap == pol_jawab, f"polaritas harap={pol_harap}, jawab={pol_jawab}"

    STOP = {"yang", "dan", "atau", "adalah", "dengan", "untuk", "pada", "dari", "di",
            "ke", "ini", "itu", "serta", "juga", "harus", "wajib", "dapat", "tidak",
            "boleh", "serta", "setelah", "sebelum", "saat", "jika", "bila", "maka",
            "agar", "karena", "dalam", "oleh", "sebagai", "merupakan", "yaitu"}
    kata_harap = set(_kata(harap)) - STOP
    kata_jawab = set(_kata(keluaran.get("jawaban"))) - STOP
    irisan = kata_harap & kata_jawab
    rasio = len(irisan) / len(kata_harap) if kata_harap else 0.0

    return rasio >= 0.35, f"tumpang tindih kata kunci {rasio:.2f}"

def _nilai_prolog(item, r):
    harap = item["jawaban_benar"]
    pol_harap = _polaritas(harap)
    hasil = r.get("hasil")
    if hasil is None:
        return None, "Prolog tidak menghasilkan keputusan"
    if pol_harap is None:
        return None, "jawaban harapan tidak berpolaritas jelas, perlu penilaian manual"
    return hasil == pol_harap, f"Prolog={hasil}, harap={pol_harap}"

def main():
    with open(config.PATH_HASIL, encoding="utf-8") as f:
        daftar = json.load(f)

    for item in daftar:
        catatan = item.get("catatan") or ""
        milik_manusia = bool(catatan) and TANDA not in catatan

        if not milik_manusia:
            b_rag, alasan_rag = _nilai_satu(item, item.get("rag", {}))
            b_tanpa, alasan_tanpa = _nilai_satu(item, {"jawaban": item.get("tanpa_retrieval"),
                                                       "abstain": _abstain_teks(item.get("tanpa_retrieval"))})
            item["benar_rag"] = b_rag
            item["benar_tanpa_retrieval"] = b_tanpa
            bagian = [
                f"{TANDA} RAG: {alasan_rag}",
                f"tanpa retrieval: {alasan_tanpa}",
            ]
            prolog = item.get("prolog")
            if prolog is not None:
                b_prolog, alasan_prolog = _nilai_prolog(item, prolog)
                prolog["benar"] = b_prolog
                item["benar_prolog"] = b_prolog
                bagian.append(f"prolog: {alasan_prolog}")
            item["catatan"] = "; ".join(bagian)

        item.setdefault("kategori_kesalahan", None)

    with open(config.PATH_HASIL, "w", encoding="utf-8") as f:
        json.dump(daftar, f, ensure_ascii=False, indent=2)

    rag = sum(1 for d in daftar if d.get("benar_rag") is True)
    tanpa = sum(1 for d in daftar if d.get("benar_tanpa_retrieval") is True)
    prolog = sum(1 for d in daftar if d.get("benar_prolog") is True)
    print(f"Usulan penilaian ditulis ke {config.PATH_HASIL}", file=sys.stderr)
    print(f"RAG benar: {rag}/{len(daftar)}; tanpa retrieval benar: {tanpa}/{len(daftar)}; "
          f"Prolog benar: {prolog} (dari yang diuji)", file=sys.stderr)
    print("Periksa dan sesuaikan secara manual; hapus tanda "
          f"'{TANDA}' setelah diverifikasi.", file=sys.stderr)

def _abstain_teks(teks):
    t = (teks or "").lower()
    return any(frasa in t for frasa in (
        "tidak memiliki informasi",
        "tidak ada informasi",
        "tidak memuat informasi",
        "tidak memuat bukti",
        "tidak ditemukan dalam konteks",
        "tidak tersedia dalam konteks",
        "informasi tersebut tidak tersedia",
        "maaf, saya tidak",
    ))

if __name__ == "__main__":
    main()
