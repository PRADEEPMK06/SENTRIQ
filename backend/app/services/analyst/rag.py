import re
from pathlib import Path

import chromadb


class EvidenceRag:
    def __init__(self, host: str = "chromadb", port: int = 8000) -> None:
        self.client = chromadb.HttpClient(host=host, port=port)
        self.runbooks = self.client.get_or_create_collection("runbooks")
        self.past_incidents = self.client.get_or_create_collection("past_incidents")

    def load_runbooks(self, directory: Path) -> int:
        count = 0
        for path in directory.glob("*.md"):
            text = path.read_text(encoding="utf-8")
            title = re.sub(r"^#\\s*", "", text.splitlines()[0]) if text else path.stem
            self.runbooks.upsert(ids=[path.stem], documents=[text], metadatas=[{"title": title}])
            count += 1
        return count

    def retrieve(self, query: str, top_k: int = 3) -> str:
        result = self.runbooks.query(query_texts=[query], n_results=top_k)
        return "\n\n".join(result.get("documents", [[]])[0])

    def add_past_incident(self, incident_id: str, summary: str, metadata: dict[str, str]) -> None:
        self.past_incidents.upsert(ids=[incident_id], documents=[summary], metadatas=[metadata])
