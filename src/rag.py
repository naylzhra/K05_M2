import datetime
import json
import re
import sys

import config
import llm
import retrieval

POLA_ATURAN = re.compile(r"R0*(\d+)", re.IGNORECASE)

PROMPT_SISTEM = """Kamu adalah asisten kepatuhan SOP pendakian Taman Nasional Gunung Rinjani.
Jawab pertanyaan HANYA berdasarkan chunk pada KONTEKS. Jangan memakai pengetahuan umum.

Aturan:
1. Setiap chunk diawali ID dalam kurung siku, misalnya [S1_c12]. Sitasi hanya boleh memakai ID tersebut.
2. Susun langkah_penalaran dari bukti ke jawaban. Setiap langkah berisi satu klaim konkret (angka, tanggal, atau syarat dari chunk), 
ID chunk yang teksnya benar-benar memuat klaim itu, dan ID aturan (R01 sampai R22) bila klaim berasal dari aturan pada daftar aturan. 
Jika tidak ada aturan yang sesuai, isi null. Jangan menulis dua langkah dengan klaim yang sama, jika beberapa chunk mendukung satu klaim, 
tulis satu langkah dengan semua ID chunk-nya.
3. Jika konteks memuat pengecualian (house rules atau aturan twist), terapkan pengecualian itu.
4. Jika chunk memuat ketentuan yang berbeda menurut tanggal (misalnya "sampai 31 Desember 2025" dan "sejak 1 Januari 2026"), terapkan ketentuan yang berlaku pada tanggal kejadian.
Jika pertanyaan tidak menyebut tanggal, gunakan TANGGAL HARI INI. Chunk berawalan S0 adalah acuan utama bila bertentangan dengan chunk lain.
5. Jika konteks tidak cukup untuk menjawab, isi abstain dengan true, isi jawaban dengan alasan penolakan, dan kosongkan sitasi serta langkah_penalaran.
6. Jawab singkat dalam bahasa Indonesia.

Keluarkan HANYA JSON dengan bentuk:
{"jawaban": "...", "abstain": false, "sitasi": ["S1_c12"], "langkah_penalaran": [{"klaim": "...", "sitasi": ["S1_c12"], "aturan": "R08"}]}"""

def _muat_id_aturan(path=config.PATH_SUMBER / "S0_daftar_aturan.md"):
    return set(re.findall(r"^## +(R\d+)\s*$", path.read_text(encoding="utf-8"), flags=re.MULTILINE))


ID_ATURAN = _muat_id_aturan()


def _abstain(alasan):
    return {"jawaban": alasan, "abstain": True, "sitasi": [], "langkah_penalaran": []}


def _saring_sitasi(daftar, id_terambil):
    hasil = []
    for id_chunk in daftar if isinstance(daftar, list) else []:
        if id_chunk in id_terambil:
            if id_chunk not in hasil:
                hasil.append(id_chunk)
        else:
            print(f"[DIBUANG] sitasi {id_chunk}", file=sys.stderr)
    return hasil


def _normalisasi_aturan(aturan):
    if not isinstance(aturan, str):
        return None
    m = POLA_ATURAN.fullmatch(aturan.strip())
    if not m:
        return None
    id_aturan = f"R{int(m.group(1)):02d}"
    return id_aturan if id_aturan in ID_ATURAN else None


def ambil_chunk(pertanyaan, chunks, k=config.JUMLAH_CHUNK):
    """
    Pilih chunk yang paling relevan dengan pertanyaan.

    Masukan
        pertanyaan  teks pertanyaan pengguna
        chunks      list chunk yang boleh diambil. Chunk yang dikecualikan
                    dengan opsi --kecualikan sudah dibuang sebelum fungsi ini dipanggil
        k           jumlah chunk yang diambil

    Keluaran berupa list chunk terurut dari yang paling relevan.
    Metode: retrieval hibrida BM25 + dense embedding (config.MODEL_EMBEDDING) yang
    digabung dengan Reciprocal Rank Fusion, lalu chunk yang isinya hampir identik dilewati
    """
    return [chunk for chunk, _ in retrieval.cari(pertanyaan, chunks, k)]


def buat_jawaban(pertanyaan, chunk_terambil):
    """
    Hasilkan jawaban dan explanation dari chunk yang terambil.

    Keluaran berupa dict dengan kolom berikut.
        jawaban             teks jawaban, atau alasan penolakan jika abstain
        abstain             True jika bukti di chunk tidak cukup
        sitasi              list ID chunk yang mendukung jawaban
        langkah_penalaran   list dict berisi "klaim", "sitasi", dan "aturan"

    Prompt dan cara memastikan sitasi serta ID aturan valid ditentukan oleh kelompok.
    """
    if not chunk_terambil:
        return _abstain("Tidak ada chunk yang terambil dari korpus.")

    konteks = "\n\n".join(f"[{c['id']}]\n{c['teks']}" for c in chunk_terambil)
    pesan = f"TANGGAL HARI INI: {datetime.date.today().isoformat()}\n\nKONTEKS:\n{konteks}\n\nPERTANYAAN: {pertanyaan}"
    
    try:
        data = json.loads(llm.chat(PROMPT_SISTEM, pesan, format_json=True))
    except json.JSONDecodeError:
        return _abstain("Keluaran model tidak valid.")
    if not isinstance(data, dict):
        return _abstain("Keluaran model tidak valid.")
    if data.get("abstain") is True:
        return _abstain(str(data.get("jawaban") or "Korpus tidak memuat informasi yang cukup."))

    id_terambil = {c["id"] for c in chunk_terambil}
    langkah = []
    for l in data.get("langkah_penalaran") or []:
        if not isinstance(l, dict) or not l.get("klaim"):
            continue
        langkah.append({
            "klaim": str(l["klaim"]),
            "sitasi": _saring_sitasi(l.get("sitasi"), id_terambil),
            "aturan": _normalisasi_aturan(l.get("aturan")),
        })

    sitasi = _saring_sitasi(data.get("sitasi"), id_terambil)
    for l in langkah:
        for id_chunk in l["sitasi"]:
            if id_chunk not in sitasi:
                sitasi.append(id_chunk)

    if not sitasi:
        return _abstain("Jawaban tidak didukung chunk yang terambil.")
    return {
        "jawaban": str(data.get("jawaban") or ""),
        "abstain": False,
        "sitasi": sitasi,
        "langkah_penalaran": langkah,
    }


def jawab_tanpa_retrieval(pertanyaan):
    return llm.chat(
        "Jawab pertanyaan berikut dengan singkat dan jelas dalam bahasa Indonesia.",
        pertanyaan,
    )
