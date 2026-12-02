import config
import llm
import retrieval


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
    raise NotImplementedError("buat_jawaban belum diimplementasikan")


def jawab_tanpa_retrieval(pertanyaan):
    return llm.chat(
        "Jawab pertanyaan berikut dengan singkat dan jelas dalam bahasa Indonesia.",
        pertanyaan,
    )
