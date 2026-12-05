"""Cut a page range out of a large PDF into a small sample PDF for development."""
import argparse
from pathlib import Path

import pymupdf

PDF_DIR = Path(__file__).parent.parent / "data" / "pdfs"


def make_sample(source: Path, first_page: int, last_page: int, output: Path) -> None:
    """Copy pages first_page..last_page (1-based, inclusive) from source into output."""
    with pymupdf.open(source) as src, pymupdf.open() as sample:
        sample.insert_pdf(src, from_page=first_page - 1, to_page=last_page - 1)
        sample.save(output, garbage=4, deflate=True)
    print(f"Wrote {last_page - first_page + 1} pages to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="file name inside data/pdfs/")
    parser.add_argument("first_page", type=int, help="first page as a PDF viewer numbers it (1-based)")
    parser.add_argument("last_page", type=int, help="last page, inclusive")
    parser.add_argument("output", help="output file name inside data/pdfs/")
    args = parser.parse_args()
    make_sample(PDF_DIR / args.source, args.first_page, args.last_page, PDF_DIR / args.output)