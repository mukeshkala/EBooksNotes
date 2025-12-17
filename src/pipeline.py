"""Command-line pipeline for processing book content.

Provides resumable subcommands for splitting a PDF, submitting OCR jobs,
parsing OCR output, cleaning the parsed text, chunking the content, and
summarizing the chunks. Use ``--force`` to overwrite existing outputs.
"""

from __future__ import annotations

import argparse
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Sequence


@dataclass
class SkipDecision:
    output: Path
    skipped: bool
    reason: str | None = None


def ensure_parent(path: Path) -> None:
    """Ensure the parent directory for ``path`` exists."""

    path.parent.mkdir(parents=True, exist_ok=True)


def should_skip(output: Path, force: bool, step_name: str) -> SkipDecision:
    """Return whether a step should be skipped based on existing output."""

    if output.exists() and not force:
        return SkipDecision(output=output, skipped=True, reason=f"{step_name} already exists at {output} (use --force to regenerate)")
    return SkipDecision(output=output, skipped=False)


def read_text_file(path: Path) -> str:
    """Read text with UTF-8 encoding."""

    return path.read_text(encoding="utf-8")


def write_text_file(path: Path, content: str) -> None:
    """Write text with UTF-8 encoding after ensuring parent directories exist."""

    ensure_parent(path)
    path.write_text(content, encoding="utf-8")


def load_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, data: object) -> None:
    ensure_parent(path)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# Step implementations -----------------------------------------------------


def split(args: argparse.Namespace) -> Path:
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else input_path.with_suffix("") / "split_manifest.json"
    decision = should_skip(output_path, args.force, "Split manifest")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    page_count = args.page_count
    pages = [f"{input_path.stem}_page_{i+1:04d}.png" for i in range(page_count)]
    payload = {
        "input_pdf": str(input_path),
        "created_at": datetime.utcnow().isoformat() + "Z",
        "page_count": page_count,
        "pages": pages,
        "note": "Local pre-upload split manifest. Replace page images with real outputs as needed.",
    }
    dump_json(output_path, payload)
    print(f"Wrote split manifest to {output_path}")
    return output_path


def ocr_submit(args: argparse.Namespace) -> Path:
    manifest = Path(args.manifest)
    output_path = Path(args.output) if args.output else manifest.parent / "ocr_job.json"
    decision = should_skip(output_path, args.force, "OCR submission")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    if not manifest.exists():
        raise FileNotFoundError(f"Split manifest not found: {manifest}")

    job_payload = {
        "submitted_at": datetime.utcnow().isoformat() + "Z",
        "job_id": f"docai-{uuid.uuid4()}",
        "manifest": str(manifest),
        "status": "submitted",
        "details": "This is a placeholder. Replace with actual Document AI batch submission handling.",
    }
    dump_json(output_path, job_payload)
    print(f"Recorded OCR submission metadata at {output_path}")
    return output_path


def parse(args: argparse.Namespace) -> Path:
    input_path = Path(args.input)
    output_path = Path(args.output)
    decision = should_skip(output_path, args.force, "Parsed text")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    if not input_path.exists():
        raise FileNotFoundError(f"Input text not found: {input_path}")

    raw_text = read_text_file(input_path)
    pages = [chunk.strip() for chunk in raw_text.split("\f") if chunk.strip()]
    if not pages:
        pages = [raw_text.strip()]

    parsed_pages = [
        {
            "page": index + 1,
            "content": content,
        }
        for index, content in enumerate(pages)
    ]
    dump_json(output_path, parsed_pages)
    print(f"Parsed {len(parsed_pages)} pages into {output_path}")
    return output_path


def clean(args: argparse.Namespace) -> Path:
    input_path = Path(args.input)
    output_path = Path(args.output)
    decision = should_skip(output_path, args.force, "Cleaned text")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    parsed_pages = load_json(input_path)
    cleaned_pages = []
    for page in parsed_pages:
        content = page.get("content", "")
        cleaned_content = " ".join(content.split())
        cleaned_pages.append({"page": page.get("page"), "content": cleaned_content})
    dump_json(output_path, cleaned_pages)
    print(f"Cleaned {len(cleaned_pages)} pages into {output_path}")
    return output_path


def chunk(args: argparse.Namespace) -> Path:
    input_path = Path(args.input)
    output_path = Path(args.output)
    decision = should_skip(output_path, args.force, "Chunked text")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    cleaned_pages = load_json(input_path)
    chunk_size = args.chunk_size

    def chunk_from_pages(pages: Sequence[dict], size: int) -> List[dict]:
        current_words: List[str] = []
        chunks: List[dict] = []
        for page in pages:
            words = page.get("content", "").split()
            for word in words:
                current_words.append(word)
                if sum(len(w) + 1 for w in current_words) >= size:
                    chunks.append({
                        "id": len(chunks) + 1,
                        "words": current_words,
                        "source_page": page.get("page"),
                    })
                    current_words = []
        if current_words:
            chunks.append({
                "id": len(chunks) + 1,
                "words": current_words,
                "source_page": pages[-1].get("page") if pages else None,
            })
        return chunks

    chunks = chunk_from_pages(cleaned_pages, chunk_size)
    formatted_chunks = [
        {
            "id": chunk_item["id"],
            "content": " ".join(chunk_item["words"]),
            "source_page": chunk_item["source_page"],
        }
        for chunk_item in chunks
    ]
    dump_json(output_path, formatted_chunks)
    print(f"Created {len(formatted_chunks)} chunks in {output_path}")
    return output_path


def summarize(args: argparse.Namespace) -> Path:
    input_path = Path(args.input)
    output_path = Path(args.output)
    decision = should_skip(output_path, args.force, "Summary")
    if decision.skipped:
        print(decision.reason)
        return decision.output

    chunk_data = load_json(input_path)
    summary_lines: List[str] = ["# Summary", ""]
    max_words = args.summary_words

    for chunk_item in chunk_data:
        content_words = chunk_item.get("content", "").split()
        excerpt = " ".join(content_words[:max_words])
        summary_lines.append(f"- Chunk {chunk_item.get('id')}: {excerpt}")

    write_text_file(output_path, "\n".join(summary_lines))
    print(f"Wrote summary to {output_path}")
    return output_path


# Orchestration -----------------------------------------------------------


def run_all(args: argparse.Namespace) -> None:
    workdir = Path(args.workdir)
    parsed_path = Path(args.parse_output or workdir / "parsed.json")
    cleaned_path = Path(args.clean_output or workdir / "clean.json")
    chunked_path = Path(args.chunk_output or workdir / "chunks.json")
    summary_path = Path(args.summary_output or workdir / "summary.md")

    # Parse
    parse_namespace = argparse.Namespace(input=args.input, output=parsed_path, force=args.force)
    parse(parse_namespace)

    # Clean
    clean_namespace = argparse.Namespace(input=parsed_path, output=cleaned_path, force=args.force)
    clean(clean_namespace)

    # Chunk
    chunk_namespace = argparse.Namespace(input=cleaned_path, output=chunked_path, chunk_size=args.chunk_size, force=args.force)
    chunk(chunk_namespace)

    # Summarize
    summarize_namespace = argparse.Namespace(input=chunked_path, output=summary_path, summary_words=args.summary_words, force=args.force)
    summarize(summarize_namespace)


# CLI parsing -------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the e-book processing pipeline")
    subparsers = parser.add_subparsers(dest="command")

    # split
    split_parser = subparsers.add_parser("split", help="Split a PDF locally before upload")
    split_parser.add_argument("--input", required=True, help="Path to the PDF file")
    split_parser.add_argument("--output", help="Optional path for the split manifest JSON")
    split_parser.add_argument("--page-count", type=int, default=1, help="Number of pages expected in the PDF (default: 1)")
    split_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    split_parser.set_defaults(func=split)

    # ocr-submit
    ocr_parser = subparsers.add_parser("ocr-submit", help="Submit split images to Document AI (metadata only)")
    ocr_parser.add_argument("--manifest", required=True, help="Path to the split manifest produced by split")
    ocr_parser.add_argument("--output", help="Optional path for the OCR submission metadata JSON")
    ocr_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    ocr_parser.set_defaults(func=ocr_submit)

    # parse
    parse_parser = subparsers.add_parser("parse", help="Parse OCR output into structured pages")
    parse_parser.add_argument("--input", required=True, help="Text file containing OCR output")
    parse_parser.add_argument("--output", required=True, help="Path to write parsed JSON")
    parse_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    parse_parser.set_defaults(func=parse)

    # clean
    clean_parser = subparsers.add_parser("clean", help="Normalize whitespace and clean parsed text")
    clean_parser.add_argument("--input", required=True, help="Parsed JSON from the parse step")
    clean_parser.add_argument("--output", required=True, help="Path to write cleaned JSON")
    clean_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    clean_parser.set_defaults(func=clean)

    # chunk
    chunk_parser = subparsers.add_parser("chunk", help="Chunk cleaned text into smaller segments")
    chunk_parser.add_argument("--input", required=True, help="Cleaned JSON from the clean step")
    chunk_parser.add_argument("--output", required=True, help="Path to write chunked JSON")
    chunk_parser.add_argument("--chunk-size", type=int, default=1200, help="Approximate character length per chunk")
    chunk_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    chunk_parser.set_defaults(func=chunk)

    # summarize
    summarize_parser = subparsers.add_parser("summarize", help="Summarize chunked content")
    summarize_parser.add_argument("--input", required=True, help="Chunked JSON from the chunk step")
    summarize_parser.add_argument("--output", required=True, help="Path to write the summary (Markdown)")
    summarize_parser.add_argument("--summary-words", type=int, default=40, help="Number of words per chunk to include in the summary")
    summarize_parser.add_argument("--force", action="store_true", help="Recreate the output even if it already exists")
    summarize_parser.set_defaults(func=summarize)

    # all
    all_parser = subparsers.add_parser("all", help="Run parse → clean → chunk → summarize")
    all_parser.add_argument("--input", required=True, help="Text file containing OCR output")
    all_parser.add_argument("--workdir", default="artifacts/pilot1", help="Directory to store pipeline outputs")
    all_parser.add_argument("--parse-output", help="Override parsed JSON path")
    all_parser.add_argument("--clean-output", help="Override cleaned JSON path")
    all_parser.add_argument("--chunk-output", help="Override chunked JSON path")
    all_parser.add_argument("--summary-output", help="Override summary path")
    all_parser.add_argument("--chunk-size", type=int, default=1200, help="Approximate character length per chunk")
    all_parser.add_argument("--summary-words", type=int, default=40, help="Number of words per chunk to include in the summary")
    all_parser.add_argument("--force", action="store_true", help="Recreate outputs even if they already exist")
    all_parser.set_defaults(func=run_all)

    return parser


def main(argv: Iterable[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not hasattr(args, "func"):
        parser.print_help()
        return

    args.func(args)


if __name__ == "__main__":
    main()
