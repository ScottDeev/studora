"""Test helpers shared by unit and API tests: small real PDFs, and fakes for the slow parts of indexing."""
import pymupdf

SENTENCE = "Mitochondria release energy from glucose during cellular respiration. "


def pdf_bytes(page_texts: list[str]) -> bytes:
    """A real PDF with one page per text; an empty text makes a blank page."""
    with pymupdf.open() as doc:
        for text in page_texts:
            page = doc.new_page()
            if text:
                page.insert_textbox(pymupdf.Rect(72, 72, 540, 770), text)
        return doc.tobytes()


class FakeEmbedder:
    model_name = "fake-embedder"

    def embed_documents(self, texts):
        return [[1.0, 0.0] for _ in texts]


class FakeStore:
    """Records chunks per document like the vector store, without Chroma."""

    def __init__(self):
        self.chunks: dict[tuple[str, str], list] = {}

    def replace_document(self, info, chunks, vectors, embedding_model):
        self.chunks[(info.owner_id, info.document_id)] = chunks

    def delete_document(self, owner_id, document_id):
        self.chunks.pop((owner_id, document_id), None)