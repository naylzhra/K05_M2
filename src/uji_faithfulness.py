import argparse
import json
import sys
from collections import defaultdict

import config
import korpus
import retrieval
from ask import jalankan

JENIS_URUT = ["cq", "parafrase", "twist", "tak_terjawab", "multi_sumber"]
KOLOM_MANUAL = ("jawaban_berubah", "tetap_benar", "sitasi_terbukti_dipakai", "catatan")
AMBANG_MIRIP = 0.6
MINIMAL = 10

def _muat(path, bawaan):
    if not path.exists():
        return bawaan
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _tulis(hasil, path=config.PATH_HASIL_FAITHFULNESS):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)

def pilih_kandidat(hasil_eval, daftar_id=None):
    if daftar_id:
        per_id = {h["id"]: h for h in hasil_eval}
        hilang = [i for i in daftar_id if i not in per_id]
        if hilang:
            raise ValueError(f"ID tidak ada di hasil_evaluasi.json: {hilang}")
        return [per_id[i] for i in daftar_id]
    return [
        h for h in hasil_eval
        if h.get("benar_rag") is True and not h["rag"].get("abstain") and h["rag"].get("sitasi")
    ]

# Chunk pengganti yang isinya hampir sama, informasi yang dikecualikan tetap tersedia.
def _chunk_mirip(dikecualikan, terambil_baru, per_id):
    hasil = []
    for baru in terambil_baru:
        teks_baru = retrieval.isi_tanpa_header(per_id[baru]["teks"])
        for lama in dikecualikan:
            teks_lama = retrieval.isi_tanpa_header(per_id[lama]["teks"])
            if retrieval.kemiripan(teks_baru, teks_lama) >= AMBANG_MIRIP:
                hasil.append({"chunk_baru": baru, "mirip_dengan": lama})
    return hasil

def uji(h, chunks, per_id, lama):
    sitasi = h["rag"]["sitasi"]
    baru, peringatan = jalankan(h["pertanyaan"], kecualikan=sitasi, chunks=chunks)
    return {
        "id": h["id"],
        "jenis": h["jenis"],
        "pertanyaan": h["pertanyaan"],
        "jawaban_benar": h["jawaban_benar"],
        "dikecualikan": sitasi,
        "awal": {
            "jawaban": h["rag"]["jawaban"],
            "sitasi": sitasi,
            "chunk_terambil": h["rag"]["chunk_terambil"],
        },
        "setelah": {
            "jawaban": baru["jawaban"],
            "abstain": baru["abstain"],
            "sitasi": baru["sitasi"],
            "langkah_penalaran": baru["langkah_penalaran"],
            "chunk_terambil": baru["chunk_terambil"],
        },
        "peringatan": peringatan,
        "chunk_mirip": _chunk_mirip(sitasi, baru["chunk_terambil"], per_id),
        **{k: lama.get(k) for k in KOLOM_MANUAL},
    }

def hitung(hasil):
    per_jenis = defaultdict(list)
    for h in hasil:
        per_jenis[h["jenis"]].append(h)

    def _baris(daftar):
        dinilai = [h for h in daftar if h.get("sitasi_terbukti_dipakai") is not None]
        return {
            "diuji": len(daftar),
            "abstain": sum(1 for h in daftar if h["setelah"]["abstain"]),
            "dinilai": len(dinilai),
            "dipakai": sum(1 for h in dinilai if h["sitasi_terbukti_dipakai"]),
        }

    return {
        "per_jenis": {j: _baris(per_jenis[j]) for j in JENIS_URUT if per_jenis.get(j)},
        "total": _baris(hasil),
    }

def _sel(dipakai, dinilai):
    return f"{dipakai}/{dinilai}" if dinilai else "Belum dinilai"

def markdown(ringkasan):
    baris = [
        "| Jenis | Diuji | Abstain setelah dikecualikan | Sitasi terbukti dipakai |",
        "| --- | --- | --- | --- |",
    ]
    for jenis, t in ringkasan["per_jenis"].items():
        baris.append(f"| {jenis} | {t['diuji']} | {t['abstain']} | {_sel(t['dipakai'], t['dinilai'])} |")
    t = ringkasan["total"]
    baris.append(f"| **Total** | {t['diuji']} | {t['abstain']} | {_sel(t['dipakai'], t['dinilai'])} |")
    return "\n".join(baris)

def main(daftar_id=None, hanya_ringkasan=False):
    lama_peta = {h["id"]: h for h in _muat(config.PATH_HASIL_FAITHFULNESS, [])}

    if not hanya_ringkasan:
        hasil_eval = _muat(config.PATH_HASIL, None)
        if hasil_eval is None:
            sys.exit(f"{config.PATH_HASIL} belum ada. Jalankan src/evaluasi.py dan isi penilaian manual dulu.")
        kandidat = pilih_kandidat(hasil_eval, daftar_id)
        if len(kandidat) < MINIMAL:
            print(f"[peringatan] hanya {len(kandidat)} kandidat, minimal {MINIMAL}", file=sys.stderr)

        chunks = korpus.muat_chunk()
        per_id = {c["id"]: c for c in chunks}
        hasil = []
        for h in kandidat:
            lama = lama_peta.get(h["id"], {})
            if lama.get("dikecualikan") == h["rag"]["sitasi"] and lama.get("setelah"):
                print(f"Melewati {h['id']} (sudah ada hasil)", file=sys.stderr)
                hasil.append(lama)
                continue
            print(f"Menjalankan {h['id']} --kecualikan {' '.join(h['rag']['sitasi'])}", file=sys.stderr)
            hasil.append(uji(h, chunks, per_id, lama))
            _tulis(hasil)
        _tulis(hasil)
        lama_peta = {h["id"]: h for h in hasil}

    ringkasan = hitung(list(lama_peta.values()))
    print(markdown(ringkasan))
    print(f"\nDisimpan ke {config.PATH_HASIL_FAITHFULNESS}. Isi kolom {', '.join(KOLOM_MANUAL)} "
          "secara manual.", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Uji faithfulness sistem RAG")
    parser.add_argument("--id", nargs="*", default=None, metavar="ID_PERTANYAAN")
    parser.add_argument("--ringkasan", action="store_true", help="hanya cetak tabel dari hasil yang ada")
    arg = parser.parse_args()
    main(daftar_id=arg.id, hanya_ringkasan=arg.ringkasan)
