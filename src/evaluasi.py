import argparse
import json
import sys

import config
import korpus
import prolog_eval
from ask import jalankan

JENIS_VALID = {"cq", "parafrase", "twist", "tak_terjawab", "multi_sumber"}
KOLOM_WAJIB = ("id", "jenis", "pertanyaan", "jawaban_benar", "aturan_terkait", "sumber_terkait")

def muat_pertanyaan(path=config.PATH_PERTANYAAN):
    with open(path, encoding="utf-8") as f:
        daftar = json.load(f)
    ids = set()
    for i, q in enumerate(daftar):
        for kolom in KOLOM_WAJIB:
            if kolom not in q:
                raise ValueError(f"Pertanyaan ke-{i} tidak memiliki kolom '{kolom}'")
        if q["jenis"] not in JENIS_VALID:
            raise ValueError(f"Pertanyaan {q['id']} memiliki jenis '{q['jenis']}' yang tidak valid")
        if q["id"] in ids:
            raise ValueError(f"ID pertanyaan '{q['id']}' muncul lebih dari sekali")
        ids.add(q["id"])
    return daftar

def muat_hasil_lama(path=config.PATH_HASIL):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {h["id"]: h for h in json.load(f)}

def muat_hasil_prolog(path=config.PATH_HASIL_PROLOG):
    if not path.exists():
        print(f"{path} belum ada, menjalankan eksperimen Prolog...", file=sys.stderr)
        return prolog_eval.jalankan_eksperimen()
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _tulis(hasil, path=config.PATH_HASIL):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)

def _blok_prolog(q, hasil_prolog, lama):
    if q["jenis"] not in ("cq", "parafrase"):
        return None
    p = hasil_prolog.get(q["id"])
    if not p:
        print(f"  [peringatan] {q['id']} belum punya pemetaan kueri Prolog", file=sys.stderr)
        return None
    return {
        "kueri": f"classify({p['individu']}, {p['kelas']})",
        "hasil": p.get("hasil"),
        "bukti": p.get("bukti"),
        "alasan": p.get("alasan"),
        "benar": lama.get("benar_prolog"),
    }

def segarkan_prolog():
    daftar = muat_pertanyaan()
    lama_peta = muat_hasil_lama()
    hasil_prolog = prolog_eval.jalankan_eksperimen()
    hasil = []
    for q in daftar:
        lama = lama_peta.get(q["id"], {})
        if not lama:
            print(f"[lewati] {q['id']} belum punya hasil evaluasi", file=sys.stderr)
            continue
        baru = dict(lama)
        baru["prolog"] = _blok_prolog(q, hasil_prolog, lama)
        hasil.append(baru)
    _tulis(hasil)
    print(f"Kolom prolog diperbarui pada {config.PATH_HASIL}", file=sys.stderr)

def main(segarkan=False):
    if segarkan:
        segarkan_prolog()
        return

    daftar = muat_pertanyaan()
    chunks = korpus.muat_chunk()
    hasil_lama = muat_hasil_lama()
    hasil_prolog = muat_hasil_prolog()
    hasil = []

    for q in daftar:
        lama = hasil_lama.get(q["id"], {})

        if lama.get("rag") and lama.get("tanpa_retrieval") is not None:
            print(f"Melewati {q['id']} (sudah ada hasil)", file=sys.stderr)
            hasil.append(lama)
            _tulis(hasil)
            continue

        print(f"Menjalankan {q['id']}", file=sys.stderr)
        keluaran_rag, peringatan = jalankan(q["pertanyaan"], chunks=chunks)
        keluaran_tanpa, _ = jalankan(q["pertanyaan"], tanpa_retrieval=True)

        hasil.append({
            **q,
            "rag": keluaran_rag,
            "peringatan_rag": peringatan,
            "tanpa_retrieval": keluaran_tanpa["jawaban"],
            "prolog": _blok_prolog(q, hasil_prolog, lama),
            "benar_rag": lama.get("benar_rag"),
            "benar_tanpa_retrieval": lama.get("benar_tanpa_retrieval"),
            "benar_prolog": lama.get("benar_prolog"),
            "kategori_kesalahan": lama.get("kategori_kesalahan"),
            "catatan": lama.get("catatan"),
        })

        _tulis(hasil)

    _tulis(hasil)
    print(f"Hasil disimpan ke {config.PATH_HASIL}. Isi kolom benar_rag, benar_tanpa_retrieval, "
          "benar_prolog, dan kategori_kesalahan secara manual.", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Jalankan seluruh pertanyaan evaluasi")
    parser.add_argument("--segarkan-prolog", action="store_true",
                        help="perbarui kolom prolog tanpa memanggil model bahasa")
    arg = parser.parse_args()
    main(segarkan=arg.segarkan_prolog)
