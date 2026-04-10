from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.agent import KnowledgeBaseAgent
from src.embeddings import (
    EMBEDDING_PROVIDER_ENV,
    LOCAL_EMBEDDING_MODEL,
    OPENAI_EMBEDDING_MODEL,
    LocalEmbedder,
    OpenAIEmbedder,
    _mock_embed,
)
from src.models import Document
from src.store import EmbeddingStore
from src.chunking import SentenceChunker  # hoặc chunker khác
from src.chunking import RecursiveChunker

SAMPLE_FILES = [
    "data/dataset/vf8-1.md",
    "data/dataset/vf8-2.md",
    "data/dataset/vf8-3.md",
    "data/dataset/vf8-4.md",
    "data/dataset/vf8-5.md",
]


_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "charging": [
        "sạc", "charging", "charge", "battery charging", "pin sạc",
        "cổng sạc", "charge port", "ngắt sạc",
    ],
    "battery": [
        "battery", "pin", "high voltage", "hv battery", "lithium",
        "điện áp cao", "12v", "ắc-quy", "stored energy", "năng lượng lưu trữ",
    ],
    "safety": [
        "safety", "warning", "danger", "caution", "airbag", "túi khí",
        "cảnh báo", "nguy hiểm", "ứng phó khẩn cấp", "first responder",
        "rescue", "cứu hộ", "fire", "cháy", "submersion", "ngập nước",
    ],
    "operation": [
        "khởi động", "vận hành", "starting", "shutting down", "drive",
        "lái xe", "steering", "vô lăng", "braking", "phanh", "ghế",
        "seat", "mirror", "gương", "window", "cửa sổ", "door", "cửa",
        "locking", "khóa", "key", "chìa khóa",
    ],
    "maintenance": [
        "maintenance", "bảo dưỡng", "fluid", "tire", "wheel", "bánh xe",
        "cleaning", "vệ sinh", "schedule", "lịch bảo dưỡng",
    ],
    "troubleshooting": [
        "troubleshooting", "error", "fix", "hotfix", "reset", "lỗi",
        "sửa", "wrench", "issue", "problem", "malfunction",
    ],
    "navigation": [
        "navigation", "gps", "map", "bản đồ", "infotainment",
        "touchscreen", "màn hình", "display", "head up",
    ],
    "adas": [
        "adas", "cruise control", "lane", "collision", "park assist",
        "camera", "radar", "driver monitoring", "driving aids",
    ],
}


def _detect_category(heading: str) -> str:
    """Map a section heading to a category using keyword matching."""
    h = heading.lower()
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(kw in h for kw in keywords):
            return category
    return "general"


def load_documents_from_files(file_paths: list[str]) -> list[Document]:
    """Load documents from file paths for the manual demo."""
    allowed_extensions = {".md", ".txt"}
    documents: list[Document] = []
    chunker = RecursiveChunker(chunk_size=400)  # ← chọn chunker ở đây

    for raw_path in file_paths:
        path = Path(raw_path)

        if path.suffix.lower() not in allowed_extensions:
            print(f"Skipping unsupported file type: {path} (allowed: .md, .txt)")
            continue

        if not path.exists() or not path.is_file():
            print(f"Skipping missing file: {path}")
            continue

        content = path.read_text(encoding="utf-8")

        # Track headings (H2 and H3) to assign category per chunk
        current_heading = ""
        lines = content.splitlines()
        heading_positions: list[tuple[int, str]] = []
        for lineno, line in enumerate(lines):
            if line.startswith("### "):
                heading_positions.append((lineno, line[4:].strip()))
            elif line.startswith("## ") and not line.startswith("### "):
                h = line[3:].strip()
                # Skip generic headings that carry no category info
                if h.lower() not in ("content", "summary"):
                    heading_positions.append((lineno, h))

        chunks = chunker.chunk(content)

        # Map each chunk back to the nearest H2 heading above it
        char_offset = 0
        heading_idx = 0
        for i, chunk in enumerate(chunks):
            # Advance heading pointer based on where chunk appears in text
            chunk_start = content.find(chunk, char_offset)
            if chunk_start == -1:
                chunk_start = char_offset
            chunk_line = content[:chunk_start].count("\n")
            while (
                heading_idx + 1 < len(heading_positions)
                and heading_positions[heading_idx + 1][0] <= chunk_line
            ):
                heading_idx += 1
            if heading_positions:
                current_heading = heading_positions[heading_idx][1]
            char_offset = chunk_start + len(chunk)

            category = _detect_category(current_heading)
            documents.append(Document(
                id=f"{path.stem}_chunk_{i}",
                content=chunk,
                metadata={
                    "source": path.stem,
                    "extension": path.suffix.lower(),
                    "section": current_heading,
                    "category": category,
                },
            ))

    return documents


def demo_llm(prompt: str) -> str:
    """A simple mock LLM for manual RAG testing."""
    preview = prompt[:400].replace("\n", " ")
    return f"[DEMO LLM] Generated answer from prompt preview: {preview}..."


def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    query = question or "Summarize the key information from the loaded files."

    print("=== Manual File Test ===")
    print("Accepted file types: .md, .txt")
    print("Input file list:")
    for file_path in files:
        print(f"  - {file_path}")

    docs = load_documents_from_files(files)
    if not docs:
        print("\nNo valid input files were loaded.")
        print("Create files matching the sample paths above, then rerun:")
        print("  python3 main.py")
        return 1

    print(f"\nLoaded {len(docs)} documents")
    for doc in docs:
        print(f"  - {doc.id}: {doc.metadata['source']}")

    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "mock").strip().lower()
    if provider == "local":
        try:
            embedder = LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            embedder = _mock_embed
    elif provider == "openai":
        try:
            embedder = OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            embedder = _mock_embed
    else:
        embedder = _mock_embed

    print(f"\nEmbedding backend: {getattr(embedder, '_backend_name', embedder.__class__.__name__)}")

    store = EmbeddingStore(collection_name="manual_test_store", embedding_fn=embedder)
    store.add_documents(docs)

    print(f"\nStored {store.get_collection_size()} documents in EmbeddingStore")
    print("\n=== EmbeddingStore Search Test ===")
    print(f"Query: {query}")
    search_results = store.search(query, top_k=5)
    for index, result in enumerate(search_results, start=1):
        meta = result['metadata']
        print(f"{index}. score={result['score']:.3f} source={meta.get('source')} category={meta.get('category')} section={meta.get('section', '')[:50]}")
        print(f"   content preview: {result['content'][:120].replace(chr(10), ' ')}...")

    print("\n=== KnowledgeBaseAgent Test ===")
    agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)
    print(f"Question: {query}")
    print("Agent answer:")
    print(agent.answer(query, top_k=5))
    return 0


def main() -> int:
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_manual_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
