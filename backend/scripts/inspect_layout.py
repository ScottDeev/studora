"""Print the text blocks near the top and bottom of each page, to study headers and footers."""
import argparse
from pathlib import Path

import pymupdf

EDGE_ZONE = 0.12   # share of the page height to inspect at the top and at the bottom


def inspect(path: Path, max_pages: int) -> None:
    """Print page sizes and the blocks inside the top and bottom edge zones."""
    with pymupdf.open(path) as doc:
        print(f"{path.name}: {doc.page_count} pages")
        for page in doc.pages(0, min(max_pages, doc.page_count)):
            height = page.rect.height
            print(f"--- page {page.number + 1}  size={page.rect.width:.0f}x{height:.0f}")
            for x0, y0, x1, y1, text, block_no, block_type in page.get_text("blocks"):
                if y0 < height * EDGE_ZONE or y1 > height * (1 - EDGE_ZONE):
                    print(f"  y0={y0:6.1f}  y1={y1:6.1f}  {repr(text[:60])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="path to a PDF")
    parser.add_argument("--pages", type=int, default=6, help="how many pages to inspect")
    args = parser.parse_args()
    inspect(args.pdf, args.pages)