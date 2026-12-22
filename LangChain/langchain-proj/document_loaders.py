import os
import tempfile
from pathlib import Path
import httpx
from bs4 import BeautifulSoup
from langchain_core.documents import Document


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

if __name__ == "__main__":
    with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as temp_file:
        temp_file.write(
            b"Hello, this is a simple text file for testing purposes.\n"
            b"This is used to test loading text into a Document."
        )
        temp_file_path = temp_file.name

    try:
        documents = load_text(temp_file_path)
        for doc in documents:
            print("Document content\n")
            print(doc)
            print("Page content\n")
            print(doc.page_content)


        print(f"Loaded {len(documents)} document(s)")
        print(f"Content preview: {documents[0].page_content[:100]}...")
        print(f"Metadata: {documents[0].metadata}")

    finally:
        os.remove(temp_file_path)

    web_documents = web_loader()
    print(f"\nLoaded {len(web_documents)} web document(s)")
    print(f"Web metadata: {web_documents[0].metadata}")
    print(f"Web content preview: {web_documents[0].page_content[:300]}...")
