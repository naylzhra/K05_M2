import os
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

PATH_KUERI_PROLOG = ROOT / "eval" / "kueri_prolog.json"
PATH_HASIL_PROLOG = ROOT / "eval" / "hasil_prolog.json"
PATH_PL = ROOT / "milestone-1" / "src" / "main.pl"

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "neo4j")
NEO4J_AKTIF = os.environ.get("NEO4J_AKTIF", "0") == "1"

PATH_HASIL_NEUROSIMBOLIK = ROOT / "eval" / "hasil_neurosimbolik.json"
PATH_HASIL_FAITHFULNESS = ROOT / "eval" / "hasil_faithfulness.json"
