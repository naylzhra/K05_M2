import hashlib
import json
import math
import re
from collections import Counter

import numpy as np
import config
import llm

PATH_INDEKS = config.ROOT / "indeks"
RRF_K = 60
BM25_K1 = 1.5
BM25_B = 0.75
AMBANG_DUPLIKAT = 0.85
UKURAN_BATCH = 16
STOPWORD = set("""
yang dan di ke dari untuk dengan pada adalah itu ini atau dalam akan apa apakah
bagaimana berapa siapa kapan mengapa kenapa jika kalau bila apabila saya kami kita
ia dia mereka sebuah suatu oleh sebagai juga sudah telah masih bisa dapat harus
tersebut serta maka agar karena namun tetapi lalu jadi ada boleh nya sang para
""".split())

_cache = None

def tokenisasi(teks):
    hasil = []
    for t in re.findall(r"[a-z0-9]+", teks.lower()):
        if t in STOPWORD:
            continue
        for akhiran in ("nya", "lah", "kah"):
            if len(t) > len(akhiran) + 3 and t.endswith(akhiran):
                t = t[: -len(akhiran)]
                break
        hasil.append(t)
    return hasil

def skor_bm25(token_kueri, dokumen):
    n = len(dokumen)
    rerata = sum(len(d) for d in dokumen) / n
    df = Counter(t for d in dokumen for t in set(d))
    skor = []
    for d in dokumen:
        tf = Counter(d)
        s = 0.0
        for q in token_kueri:
            if q in tf:
                idf = math.log(1 + (n - df[q] + 0.5) / (df[q] + 0.5))
                s += idf * tf[q] * (BM25_K1 + 1) / (tf[q] + BM25_K1 * (1 - BM25_B + BM25_B * len(d) / rerata))
        skor.append(s)
    return skor

def _path_cache():
    nama = re.sub(r"[^\w.-]", "_", config.MODEL_EMBEDDING)
    return PATH_INDEKS / f"embedding_{nama}.json"

def _hash(teks):
    return hashlib.sha1(teks.encode("utf-8")).hexdigest()

def embedding_chunk(chunks):
    global _cache
    if _cache is None:
        path = _path_cache()
        _cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    kunci = [_hash(c["teks"]) for c in chunks]
    baru = [(k, c["teks"]) for k, c in zip(kunci, chunks) if k not in _cache]
    if baru:
        for i in range(0, len(baru), UKURAN_BATCH):
            batch = baru[i: i + UKURAN_BATCH]
            for (k, _), v in zip(batch, llm.embed([t for _, t in batch])):
                _cache[k] = v
        PATH_INDEKS.mkdir(parents=True, exist_ok=True)
        _path_cache().write_text(json.dumps(_cache), encoding="utf-8")

    matriks = np.array([_cache[k] for k in kunci], dtype=np.float32)
    return matriks / np.linalg.norm(matriks, axis=1, keepdims=True)

def skor_dense(pertanyaan, chunks):
    q = np.array(llm.embed(pertanyaan)[0], dtype=np.float32)
    return (embedding_chunk(chunks) @ (q / np.linalg.norm(q))).tolist()

def _peringkat(skor):
    urut = sorted(range(len(skor)), key=lambda i: skor[i], reverse=True)
    return {i: r for r, i in enumerate(urut, start=1)}

def isi_tanpa_header(teks):
    return set(tokenisasi(teks.split("\n", 1)[-1]))

def kemiripan(a, b):
    return len(a & b) / max(len(a | b), 1)

def cari(pertanyaan, chunks, k):
    if not chunks:
        return []
    bm25 = skor_bm25(tokenisasi(pertanyaan), [tokenisasi(c["teks"]) for c in chunks])
    dense = skor_dense(pertanyaan, chunks)
    rank_bm25, rank_dense = _peringkat(bm25), _peringkat(dense)
    rrf = [
        1 / (RRF_K + rank_dense[i]) + (1 / (RRF_K + rank_bm25[i]) if bm25[i] > 0 else 0)
        for i in range(len(chunks))
    ]

    terpilih, isi_terpilih = [], []
    for i in sorted(range(len(chunks)), key=lambda i: rrf[i], reverse=True):
        isi = isi_tanpa_header(chunks[i]["teks"])
        # SOP mengulang teks yang sama untuk pendaki nusantara dan mancanegara.
        if any(kemiripan(isi, lain) >= AMBANG_DUPLIKAT for lain in isi_terpilih):
            continue
        terpilih.append((chunks[i], {
            "rrf": rrf[i],
            "rank_dense": rank_dense[i],
            "rank_bm25": rank_bm25[i],
        }))
        isi_terpilih.append(isi)
        if len(terpilih) == k:
            break
    return terpilih
