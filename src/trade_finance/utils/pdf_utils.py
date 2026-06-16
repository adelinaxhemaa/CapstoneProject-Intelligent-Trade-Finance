from __future__ import annotations

from pathlib import Path
from typing import Any


def extract_pages(pdf_path: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    try:
        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            for index, page in enumerate(pdf.pages):
                words = page.extract_words() or []
                lines = _group_lines(words)
                pages.append(
                    {
                        "page": index,
                        "text": page.extract_text() or "",
                        "lines": lines,
                        "width": float(page.width),
                        "height": float(page.height),
                    }
                )
        if pages:
            return pages
    except Exception:
        pages = []

    try:
        import fitz

        document = fitz.open(pdf_path)
        for index in range(document.page_count):
            page = document.load_page(index)
            text = page.get_text("text")
            words = page.get_text("words")
            line_map: dict[int, list[tuple[float, str, tuple[float, float, float, float]]]] = {}
            for word in words:
                x0, y0, x1, y1, token = word[0], word[1], word[2], word[3], word[4]
                key = int(round(y0))
                line_map.setdefault(key, []).append((x0, token, (x0, y0, x1, y1)))
            lines = []
            for key in sorted(line_map):
                items = sorted(line_map[key], key=lambda item: item[0])
                line_text = " ".join(item[1] for item in items)
                boxes = [item[2] for item in items]
                x0 = min(box[0] for box in boxes)
                y0 = min(box[1] for box in boxes)
                x1 = max(box[2] for box in boxes)
                y1 = max(box[3] for box in boxes)
                lines.append({"text": line_text, "bbox": (x0, y0, x1, y1)})
            pages.append(
                {
                    "page": index,
                    "text": text,
                    "lines": lines,
                    "width": float(page.rect.width),
                    "height": float(page.rect.height),
                }
            )
        document.close()
    except Exception:
        return pages
    return pages


def _group_lines(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[int, list[dict[str, Any]]] = {}
    for word in words:
        key = int(round(float(word["top"])))
        buckets.setdefault(key, []).append(word)
    lines = []
    for key in sorted(buckets):
        items = sorted(buckets[key], key=lambda item: float(item["x0"]))
        text = " ".join(str(item["text"]) for item in items)
        x0 = min(float(item["x0"]) for item in items)
        y0 = min(float(item["top"]) for item in items)
        x1 = max(float(item["x1"]) for item in items)
        y1 = max(float(item["bottom"]) for item in items)
        lines.append({"text": text, "bbox": (x0, y0, x1, y1)})
    return lines


def pdf_exists(path: str) -> bool:
    return Path(path).is_file()
