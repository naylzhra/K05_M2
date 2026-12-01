import json
import sys
from collections import defaultdict

import config

JENIS_URUT = ["cq", "parafrase", "twist", "tak_terjawab", "multi_sumber"]

def _akurasi(daftar, kolom):
    dinilai = [d for d in daftar if d.get(kolom) is not None]
    benar = sum(1 for d in dinilai if d[kolom] is True)
    return benar, len(dinilai)

def hitung(path=config.PATH_HASIL):
    with open(path, encoding="utf-8") as f:
        daftar = json.load(f)

    per_jenis = defaultdict(list)
    for d in daftar:
        per_jenis[d["jenis"]].append(d)

    tabel = {}
    for jenis in JENIS_URUT:
        baris = per_jenis.get(jenis, [])
        if not baris:
            continue
        tabel[jenis] = {
            "jumlah": len(baris),
            "prolog": _akurasi(baris, "benar_prolog")[0],
            "prolog_dinilai": _akurasi(baris, "benar_prolog")[1],
            "tanpa_retrieval": _akurasi(baris, "benar_tanpa_retrieval")[0],
            "tanpa_retrieval_dinilai": _akurasi(baris, "benar_tanpa_retrieval")[1],
            "rag": _akurasi(baris, "benar_rag")[0],
            "rag_dinilai": _akurasi(baris, "benar_rag")[1],
        }

    total = {
        "jumlah": len(daftar),
        "prolog": _akurasi(daftar, "benar_prolog")[0],
        "prolog_dinilai": _akurasi(daftar, "benar_prolog")[1],
        "tanpa_retrieval": _akurasi(daftar, "benar_tanpa_retrieval")[0],
        "tanpa_retrieval_dinilai": _akurasi(daftar, "benar_tanpa_retrieval")[1],
        "rag": _akurasi(daftar, "benar_rag")[0],
        "rag_dinilai": _akurasi(daftar, "benar_rag")[1],
    }
    return {"per_jenis": tabel, "total": total}

def _sel(benar, dinilai, jumlah):
    if dinilai is None or dinilai == 0 or benar is None:
        return "Tidak diuji"
    if dinilai < jumlah:
        return f"{benar}/{dinilai}*"
    return f"{benar}/{dinilai}"

def markdown(ringkasan):
    baris = [
        "| Jenis | Jumlah | Prolog | Qwen tanpa retrieval | RAG |",
        "| --- | --- | --- | --- | --- |",
    ]
    for jenis, t in ringkasan["per_jenis"].items():
        baris.append(
            f"| {jenis} | {t['jumlah']} "
            f"| {_sel(t['prolog'], t['prolog_dinilai'], t['jumlah'])} "
            f"| {_sel(t['tanpa_retrieval'], t['tanpa_retrieval_dinilai'], t['jumlah'])} "
            f"| {_sel(t['rag'], t['rag_dinilai'], t['jumlah'])} |"
        )
    t = ringkasan["total"]
    baris.append(
        f"| **Total** | {t['jumlah']} "
        f"| {_sel(t['prolog'], t['prolog_dinilai'], t['jumlah'])} "
        f"| {_sel(t['tanpa_retrieval'], t['tanpa_retrieval_dinilai'], t['jumlah'])} "
        f"| {_sel(t['rag'], t['rag_dinilai'], t['jumlah'])} |"
    )
    return "\n".join(baris)

def main():
    ringkasan = hitung()
    jalur = config.ROOT / "eval" / "tabel_perbandingan.json"
    with open(jalur, "w", encoding="utf-8") as f:
        json.dump(ringkasan, f, ensure_ascii=False, indent=2)
    print(markdown(ringkasan))
    print(f"\nDisimpan ke {jalur}", file=sys.stderr)

if __name__ == "__main__":
    main()
