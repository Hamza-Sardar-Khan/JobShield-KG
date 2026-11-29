"""One pinned local model and common settings for both experimental arms."""
import hashlib
import os
import re
import threading
import time
from pathlib import Path
from .graph import ROOT

MODEL = "Qwen2.5-3B-Instruct / Q4_K_M"
FILENAME = "qwen2.5-3b-instruct-q4_k_m.gguf"
REVISION = "7dabda4d13d513e3e842b20f0d435c732f172cbe"
SHA256 = "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
DOWNLOAD = f"https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/{REVISION}/{FILENAME}"
SETTINGS = dict(temperature=0.0, top_p=1.0, top_k=1, seed=51, max_tokens=1400,
                repeat_penalty=1.05)
SYSTEM = """You answer questions about JobShield KG, a finite classroom graph of occupations, tasks and skills.
Answer accurately and completely. If the requested fact cannot be established, say what information is missing.
Do not invent sample-specific facts or citations. If evidence is provided, preserve each record's names,
numbers, task text and relationship direction. Curated AI overlap is a classroom annotation."""
def model_path():
    return Path(os.environ.get("JOBSHIELD_MODEL", str(ROOT / "models" / FILENAME))).expanduser()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def messages(question, evidence=None):
    context = evidence.prompt_context() if evidence is not None else "No external graph records were supplied."
    text = (
        "Question\n" + question.strip() + "\n\nEvidence\n" + context +
        "\n\nResponse instructions\n"
        "With evidence: answer with one bullet for EVERY result record, in record order. "
        "For every bullet, reproduce that record's fact text faithfully and append its exact [E#] ID. "
        "Preserve full lists, task examples and directed routes. Include each fact once. "
        "The first node of a route is the source and the final node is the destination. "
        "Do not add facts beyond the records. "
        "Without evidence: use your own knowledge to answer if possible, and state uncertainty where needed. "
        "Never manufacture evidence IDs."
    )
    return [{"role":"system","content":SYSTEM},{"role":"user","content":text}]


def citation_audit(answer, evidence=None):
    # Accept either a bracketed citation or an explicit evidence label at the start of a result line.
    bracketed = re.findall(r"\[E(\d+)\]", answer)
    labels = re.findall(r"(?m)^\s*(?:[-*]\s+)?E(\d+)\s*:", answer)
    ids = sorted(set(bracketed + labels), key=int)
    ids = ["E" + n for n in ids]
    allowed = [row["id"] for row in evidence.rows] if evidence is not None else []
    source_urls = sorted({url for row in evidence.rows for url in row["sources"]}) if evidence is not None and evidence.intent=="source" else []
    missing_source_urls = [url for url in source_urls if url not in answer]
    return dict(cited_ids=ids, invalid_ids=[x for x in ids if x not in allowed],
                valid_ids=[x for x in ids if x in allowed],
                missing_ids=[x for x in allowed if x not in ids],
                missing_source_urls=missing_source_urls)


class LocalModel:
    def __init__(self):
        from llama_cpp import Llama
        path = model_path()
        if not path.is_file():
            raise FileNotFoundError("Model missing. Run python -m scripts.fetch_model before starting model-based QA.")
        if digest(path) != SHA256:
            raise ValueError("Model fingerprint differs from the pinned release. Re-run the model download.")
        self.threads = int(os.environ.get("JOBSHIELD_THREADS", min(os.cpu_count() or 2, 6)))
        self.engine = Llama(model_path=str(path), n_ctx=8192, n_threads=self.threads,
                            n_threads_batch=self.threads, chat_format="chatml", verbose=False)
        self.lock = threading.Lock()

    def generate(self, question, evidence=None):
        if evidence is not None and (evidence.reason or not evidence.rows):
            raise ValueError("Insufficient evidence must be handled before generation.")
        prompt = messages(question,evidence)
        with self.lock:
            self.engine.reset()
            start = time.monotonic()
            result = self.engine.create_chat_completion(messages=prompt, **SETTINGS)
            seconds = time.monotonic()-start
        answer = result["choices"][0]["message"]["content"] or ""
        audit = citation_audit(answer, evidence)
        return dict(answer=answer, **audit, seconds=round(seconds,3),
                    usage=result["usage"],finish_reason=result["choices"][0]["finish_reason"],messages=prompt)
