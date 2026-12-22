import tempfile
from collections.abc import Iterator
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader
from langchain_pymupdf4llm import PyMuPDF4LLMLoader


def load_text(file_path: str) -> list[Document]:
    """Load text from a file into a LangChain Document."""
    path = Path(file_path)
    return [
        Document(
            page_content=path.read_text(encoding="utf-8"),
            metadata={"source": str(path)},
        )
    ]


def web_loader(url: str = "https://en.wikipedia.org/wiki/Web_scraping") -> list[Document]:
    """Load text from a web page into a LangChain Document."""
    with httpx.Client(verify=False, follow_redirects=True, timeout=15.0) as client:
        response = client.get(
            url,
            headers={"User-Agent": "langchain-proj/0.1"},
        )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    text = soup.get_text(separator="\n", strip=True)

    return [
        Document(
            page_content=text,
            metadata={"source": url, "title": title},
        )
    ]

class TextDirectoryLoader(BaseLoader):
    """Lazily load matching text files from a directory into LangChain Documents."""

    def __init__(self, directory: str | Path, glob: str = "*.txt") -> None:
        self.directory = Path(directory)
        self.glob = glob

    def lazy_load(self) -> Iterator[Document]:
        for path in sorted(self.directory.glob(self.glob)):
            if path.is_file():
                yield Document(
                    page_content=path.read_text(encoding="utf-8"),
                    metadata={"source": str(path)},
                )


def lazy_loading() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        for i in range(5):
            file_path = Path(temp_dir) / f"file_{i}.txt"
            file_path.write_text(f"This is the content of file {i}.", encoding="utf-8")

        loader = TextDirectoryLoader(temp_dir, glob="*.txt")
        count = 0
        for doc in loader.lazy_load():
            count += 1
            print(f"Streamed doc {count}: {doc.page_content} ({doc.metadata['source']})")
        print(f"Lazily loaded {count} documents from directory {temp_dir}")




def doc_structure():
    doc = Document(
        page_content="This is a sample document.",
        metadata={"source": "manual_creation.txt", "author": "John Doe","lenght": 30,"tags": ["sample", "test"]},
    )
    print("Document structure:")
    print(f"Page content (type): {type(doc.page_content)}")
    print(f"Page content: {doc.page_content}")
    print(f"Metadata: {doc.metadata}")

    updated_doc = Document(
        page_content=doc.page_content + "Additional content.",
        metadata={**doc.metadata, "updated": True},
    )
    print("\nUpdated Document structure:")
    print(f"Page content (type): {type(updated_doc.page_content)}")
    print(f"Page content: {updated_doc.page_content}")
    print(f"Metadata: {updated_doc.metadata}")


def pdf_loader(pdf_path: str):
    loader = PyPDFLoader(pdf_path)
    documents = loader.load()
    print(f"Loaded {len(documents)} from pdf")
    for doc in documents:
        print(f"Document content: {doc.page_content[:100]}...")
        print(f"Metadata: {doc.metadata}")


def pdf_loader2(pdf_path: str):
    loader = PyMuPDF4LLMLoader(pdf_path)
    documents = loader.load()
    print(f"Loaded {len(documents)} from pdf")
    for doc in documents:
        print(f"Document content: {doc.page_content[:100]}...")
        print(f"Metadata: {doc.metadata}")


if __name__ == "__main__":
#     with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as temp_file:
#         temp_file.write(
#             b"Hello, this is a simple text file for testing purposes.\n"
#             b"This is used to test loading text into a Document."
#         )
#         temp_file_path = temp_file.name
#
#     try:
#         documents = load_text(temp_file_path)
#         for doc in documents:
#             print("Document content\n")
#             print(doc)
#             print("Page content\n")
#             print(doc.page_content)
#
#
#         print(f"Loaded {len(documents)} document(s)")
#         print(f"Content preview: {documents[0].page_content[:100]}...")
#         print(f"Metadata: {documents[0].metadata}")
#
#     finally:
#         os.remove(temp_file_path)
#
#     web_documents = web_loader()
#     print(f"\nLoaded {len(web_documents)} web document(s)")
#     print(f"Web metadata: {web_documents[0].metadata}")
#     print(f"Web content preview: {web_documents[0].page_content[:300]}...")
#
#     print("\n--- Directory lazy loading ---")
#    lazy_loading()

    #doc_structure()
    pdf_loader("./docs/langchain_demo.pdf")
    print("\n--- PDF Loader 2 ---")
    pdf_loader2("./docs/langchain_demo.pdf")
