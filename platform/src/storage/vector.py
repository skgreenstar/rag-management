from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from typing import List, Dict, Any
import uuid

class VectorStore:
    def __init__(self, url: str = "http://localhost:6333", collection_name: str = "platform_chunks"):
        self.client = QdrantClient(url=url)
        self.collection_name = collection_name
        self._ensure_collection()

    def _ensure_collection(self):
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=1024, distance=Distance.COSINE) # Assumes BGE-M3
            )

    def add_chunks(self, chunks: List[Dict[str, Any]], embeddings: List[List[float]]):
        """
        Add chunks + embeddings to Qdrant.
        Chunk dict must have 'text' and 'metadata'.
        """
        points = []
        for i, chunk in enumerate(chunks):
            # Generate deterministic ID based on content hash or use simple index if temporary
            # For platform, let's use UUID or hash.
            # Using UUID for now.
            pid = str(uuid.uuid4())
            
            # Store ID in metadata for graph linking
            chunk['id'] = pid 
            
            payload = chunk['metadata']
            payload['text'] = chunk['text']
            payload['chunk_id'] = pid
            
            points.append(PointStruct(
                id=pid,
                vector=embeddings[i],
                payload=payload
            ))
            
        self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )
        return [p.id for p in points]
