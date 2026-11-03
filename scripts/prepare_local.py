import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

import requests

from src.config import ROOT

RUNTIME_URL = "https://github.com/ggml-org/llama.cpp/releases/download/b11960/llama-b11960-bin-win-cpu-x64.zip"
RUNTIME_SHA = "73f962f82850d244db47eaacb9d913637027b82399124324298576d58c5f4287"
MODEL_URL = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
MODEL_NAME = "qwen2.5-1.5b-instruct-q4_k_m.gguf"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(url: str, target: Path, expected: str, limit: int):
    if target.exists() and digest(target) == expected:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".partial")
    total = 0
    with requests.get(url, stream=True, timeout=(10, 120)) as response:
        response.raise_for_status()
        with partial.open("wb") as stream:
            for block in response.iter_content(1024 * 1024):
                total += len(block)
                if total > limit:
                    raise ValueError("Download exceeds the documented size limit.")
                stream.write(block)
    if digest(partial) != expected:
        raise ValueError("Download checksum mismatch.")
    partial.replace(target)


def main():
    parser = argparse.ArgumentParser(
        description="Optional project-local Windows CPU LLM setup (~1.14 GB plus NLI)."
    )
    parser.add_argument(
        "--download", action="store_true", help="Explicitly download the pinned runtime and model"
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Run an existing model on 127.0.0.1:11435; Ctrl+C stops it",
    )
    args = parser.parse_args()
    runtime = ROOT / ".tools/llama"
    archive = runtime / "runtime.zip"
    model = ROOT / ".cache/llm" / MODEL_NAME
    if args.download:
        if sys.platform != "win32":
            raise SystemExit(
                "This download helper targets Windows x64. On other systems use an official llama.cpp CPU build or Ollama."
            )
        download(RUNTIME_URL, archive, RUNTIME_SHA, 30_000_000)
        with zipfile.ZipFile(archive) as zipped:
            for entry in zipped.infolist():
                target = (runtime / entry.filename).resolve()
                if not target.is_relative_to(runtime.resolve()):
                    raise ValueError("Unsafe path in runtime archive.")
            zipped.extractall(runtime)
        download(MODEL_URL, model, MODEL_SHA, 1_300_000_000)
        print(
            "Runtime and model checksums verified. Cache NLI with: python -m scripts.prepare_models --nli"
        )
    if args.serve:
        executable = runtime / "llama-server.exe"
        if not executable.exists() or not model.exists():
            raise SystemExit(
                "Run with --download first, or configure an already installed Ollama model."
            )
        raise SystemExit(
            subprocess.call(
                [
                    str(executable),
                    "--model",
                    str(model),
                    "--ctx-size",
                    "4096",
                    "--threads",
                    "4",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "11435",
                    "--n-gpu-layers",
                    "0",
                    "--parallel",
                    "1",
                    "--alias",
                    "smartdesk-qwen-1.5b",
                ]
            )
        )
    if not args.download:
        parser.print_help()


if __name__ == "__main__":
    main()
