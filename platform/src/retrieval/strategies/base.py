from abc import ABC, abstractmethod
from typing import List, Dict, Any

class RetrievalStrategy(ABC):
    def __init__(self, graph_store, qdrant, embedding_model, llm_client, collection_name):
        self.graph_store = graph_store
        # self.driver is deprecated in favor of self.graph_store.get_session()
        # but for backward compatibility in strategies we might need self.driver property?
        # Better to update strategies to use self.graph_store.driver if needed, or get_session.
        self.driver = graph_store.driver 
        self.qdrant = qdrant
        self.embedding_model = embedding_model
        self.llm_client = llm_client
        self.collection_name = collection_name

    @abstractmethod
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        pass
