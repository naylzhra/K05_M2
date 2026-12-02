import json
import math
import re
import sys

import config
import korpus
import llm

POLA_ATURAN = re.compile(r"\bR\d{2}\b")

def _token(teks):
    return re.findall(r"[a-z0-9]+", teks.lower())

def _kos(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0

def _id_aturan(chunk):
    return set(POLA_ATURAN.findall(chunk["teks"]))

def _skor_vektor(pertanyaan, chunks, indeks, vektor_kueri):
    tk = set(_token(pertanyaan))
    skor = []
    for c in chunks:
        kos = _kos(vektor_kueri, indeks[c["id"]])
        tc = set(_token(c["teks"]))
        leks = len(tk & tc) / len(tk) if tk else 0.0
        skor.append((0.75 * kos + 0.25 * leks, c))
    skor.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in skor]

def _retrieval_vektor(pertanyaan, chunks, indeks, k):
    return _skor_vektor(pertanyaan, chunks, indeks, llm.embed([pertanyaan])[0])[:k]

def _retrieval_vektor_perluasan(pertanyaan, chunks, indeks, k):
    import perluasan_kueri

    kueri = perluasan_kueri.perluas(pertanyaan)
    return _skor_vektor(pertanyaan, chunks, indeks, llm.embed([kueri])[0])[:k]

def _retrieval_graf(pertanyaan, chunks, indeks, k):
    import graf_pengetahuan

    dasar = _retrieval_vektor(pertanyaan, chunks, indeks, max(2, k // 2))
    return graf_pengetahuan.perkaya(pertanyaan, dasar, chunks, k)

def _retrieval_hibrida(pertanyaan, chunks, indeks, k):
    import retrieval

    return [c for c, _ in retrieval.cari(pertanyaan, chunks, k)]

STRATEGI = {
    "vektor": _retrieval_vektor,
    "vektor_perluasan": _retrieval_vektor_perluasan,
    "graf_neo4j": _retrieval_graf,
    "hibrida": _retrieval_hibrida,
}

def _muat_indeks(chunks):
    import retrieval

    matriks = retrieval.embedding_chunk(chunks)
    return {c["id"]: matriks[i].tolist() for i, c in enumerate(chunks)}

def evaluasi(k=config.JUMLAH_CHUNK):
    chunks = korpus.muat_chunk()
    indeks = _muat_indeks(chunks)
    with open(config.PATH_PERTANYAAN, encoding="utf-8") as f:
        daftar = json.load(f)

    ringkasan = {nama: {"recall_sumber": [], "cakupan_aturan": []} for nama in STRATEGI}

    for q in daftar:
        sumber_harap = set(q.get("sumber_terkait") or [])
        aturan_harap = set(q.get("aturan_terkait") or [])
        for nama, fungsi in STRATEGI.items():
            try:
                terambil = fungsi(q["pertanyaan"], chunks, indeks, k)
            except Exception as e:
                print(f"[{nama}] gagal pada {q['id']}: {e}", file=sys.stderr)
                continue

            if sumber_harap:
                sumber_dapat = {c["sumber"] for c in terambil}
                ringkasan[nama]["recall_sumber"].append(
                    len(sumber_harap & sumber_dapat) / len(sumber_harap)
                )
            if aturan_harap:
                aturan_dapat = set()
                for c in terambil:
                    aturan_dapat |= _id_aturan(c)
                ringkasan[nama]["cakupan_aturan"].append(
                    len(aturan_harap & aturan_dapat) / len(aturan_harap)
                )
        print(f"selesai {q['id']}", file=sys.stderr)

    hasil = {}
    for nama, m in ringkasan.items():
        hasil[nama] = {
            "recall_sumber": round(sum(m["recall_sumber"]) / len(m["recall_sumber"]), 4)
            if m["recall_sumber"] else None,
            "cakupan_aturan": round(sum(m["cakupan_aturan"]) / len(m["cakupan_aturan"]), 4)
            if m["cakupan_aturan"] else None,
            "n_pertanyaan": len(daftar),
            "k": k,
        }
    return hasil

def markdown(hasil):
    baris = [
        "| Strategi retrieval | Recall sumber@k | Cakupan aturan@k |",
        "| --- | --- | --- |",
    ]
    for nama, h in hasil.items():
        rs = f"{h['recall_sumber']:.3f}" if h["recall_sumber"] is not None else "-"
        ca = f"{h['cakupan_aturan']:.3f}" if h["cakupan_aturan"] is not None else "-"
        baris.append(f"| {nama} | {rs} | {ca} |")
    return "\n".join(baris)

def main():
    hasil = evaluasi()
    jalur = config.ROOT / "eval" / "hasil_retrieval.json"
    with open(jalur, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)
    print(markdown(hasil))
    print(f"\nDisimpan ke {jalur}", file=sys.stderr)

if __name__ == "__main__":
    main()
