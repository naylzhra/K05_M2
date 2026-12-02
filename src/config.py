from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OLLAMA_URL = "http://localhost:11434"
MODEL_LLM = "qwen3:8b"
MODEL_EMBEDDING = "bge-m3"
TEMPERATURE = 0
TIMEOUT_DETIK = 300

JUMLAH_CHUNK = 5

PATH_SUMBER = ROOT / "data" / "sumber"
PATH_CHUNKS = ROOT / "data" / "chunks.jsonl"
PATH_PERTANYAAN = ROOT / "eval" / "pertanyaan.json"
PATH_HASIL = ROOT / "eval" / "hasil_evaluasi.json"
