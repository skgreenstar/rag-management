from typing import List, Dict, Any
from neo4j import GraphDatabase, basic_auth
from qdrant_client import QdrantClient
from FlagEmbedding import BGEM3FlagModel
from ..utils.llm import LLMClient
import logging
from transformers import logging as transformers_logging
transformers_logging.set_verbosity_error()

from ..storage.graph import GraphStore

# Import Strategies
from .strategies.basic_strategies import VectorRAGStrategy, LightRAGStrategy, KG2RAGStrategy
from .strategies.graphrag import GraphRAGStrategy
from .strategies.byokg import BYOKGStrategy
from .strategies.kag import KAGStrategy

class GraphRetriever:
    def __init__(self, 
                 neo4j_uri: str = "neo4j://localhost:7687",
                 qdrant_url: str = "http://localhost:6333",
                 collection_name: str = "platform_chunks"):
        
        self.graph_store = GraphStore(uri=neo4j_uri, user="neo4j", password="neo4j123")
        self.qdrant = QdrantClient(url=qdrant_url)
        self.collection_name = collection_name
        self.embedding_model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True)
        self.llm = LLMClient()
        
        # Initialize Strategies
        # Note: We pass the dependencies to each strategy
        # Changed: Pass graph_store instead of driver
        args = (self.graph_store, self.qdrant, self.embedding_model, self.llm, self.collection_name)
        
        self.strategies = {
            "Vector RAG": VectorRAGStrategy(*args),
            "GraphRAG": GraphRAGStrategy(*args),
            "LightRAG": LightRAGStrategy(*args),
            "BYOKG-RAG": BYOKGStrategy(*args),
            "KG2RAG": KG2RAGStrategy(*args),
            "KAG": KAGStrategy(*args),
            "hybrid": VectorRAGStrategy(*args) # Default
        }

    def retrieve(self, query: str, mode: str = "hybrid", architecture: str = "GraphRAG", limit: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieves context using the specific Architecture Strategy.
        Mode is now largely handled by the Architecture choice, but can still be passed if needed.
        """
        strategy_name = architecture if architecture in self.strategies else "Vector RAG"
        strategy = self.strategies[strategy_name]
        
        # Handle dynamic collection name switching if needed (naive approach: strategies hold ref to collection_name)
        # Assuming for now collection_name is constant per retriever instance. 
        # (In app.py we re-init retriever with new collection name, so this is fine).
        
        print(f"Executing Strategy: {strategy_name}")
        return strategy.retrieve(query, limit=limit)

    def chat(self, messages: List[Dict[str, str]], mode: str = "hybrid", architecture: str = "GraphRAG") -> str:
        """
        Multi-turn chat.
        """
        last_user_msg = messages[-1]['content']
        
        # 1. Retrieve
        contexts = self.retrieve(last_user_msg, mode=mode, architecture=architecture)
        
        # 2. Format Context
        context_str = "\n".join([f"[{ctx['source']}] {ctx['text']}" for ctx in contexts])
        
        # 3. Generate
        system_prompt = f"""You are a helpful assistant. Use the provided Context to answer the user's question.
        If the context is insufficient, say you don't know. 
        Architecture: {architecture}
        
        Context:
        {context_str}
        """
        
        llm_messages = [{"role": "system", "content": system_prompt}] + messages
        
        response = self.llm.client.chat.completions.create(
             model=self.llm.model,
             messages=llm_messages,
             temperature=0.2
        )
        
        # Special handling for KAG to append reasoning steps if embedded in context text
        # (The UI expects 'reasoning_steps' in session state, but here we just return string.
        # Ideally we return a rich object, but keeping signature str for compatibility).
        
        return response.choices[0].message.content
