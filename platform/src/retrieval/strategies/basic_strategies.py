from typing import List, Dict, Any
from .base import RetrievalStrategy

class VectorRAGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        emb = self.embedding_model.encode([query], return_dense=True)['dense_vecs'][0]
        search_result = self.qdrant.query_points(
            collection_name=self.collection_name, query=emb, limit=limit, with_payload=True
        ).points
        
        contexts = []
        for hit in search_result:
            contexts.append({
                "source": "Vector RAG",
                "text": hit.payload.get('text', ''),
                "score": hit.score
            })
        return contexts

class LightRAGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        # 1. Low-level (Specific chunks)
        emb = self.embedding_model.encode([query], return_dense=True)['dense_vecs'][0]
        search_result = self.qdrant.query_points(
            collection_name=self.collection_name, query=emb, limit=limit, with_payload=True
        ).points
        
        contexts = []
        for hit in search_result:
            contexts.append({
                "source": "LightRAG (Specific)",
                "text": hit.payload.get('text', ''),
                "score": hit.score
            })
        
        # 2. High-level (Broader Topics/Communities)
        # "Post-it" Organization: Fetch summaries of Communities related to these chunks
        chunk_ids = [hit.payload['chunk_id'] for hit in search_result if 'chunk_id' in hit.payload]
        if chunk_ids:
             with self.graph_store.get_session(self.collection_name) as session:
                 # Logic: Chunk -> Entity -> Community -> Summary
                 result = session.run("""
                    MATCH (c:Chunk {collection: $collection})-[:MENTIONS]->(e:Entity)-[:BELONGS_TO]->(com:Community)
                    WHERE c.id IN $ids
                    RETURN DISTINCT com.name as name, com.summary as summary
                    LIMIT 3
                 """, ids=chunk_ids, collection=self.collection_name)
                 
                 high_level_contexts = []
                 for r in result:
                     summary = r['summary'] if r['summary'] else "No summary available."
                     high_level_contexts.append(f"Topic: {r['name']}\nSummary: {summary}")
                 
                 if high_level_contexts:
                    contexts.append({
                        "source": "LightRAG (High-Level Topics)",
                        "text": "**Broader Context (Communities):**\n" + "\n---\n".join(high_level_contexts),
                        "score": 0.9
                    })
        return contexts

class KG2RAGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        # Vector -> Graph Triples -> Verbalize
        emb = self.embedding_model.encode([query], return_dense=True)['dense_vecs'][0]
        search_result = self.qdrant.query_points(
            collection_name=self.collection_name, query=emb, limit=3, with_payload=True
        ).points
        
        contexts = []
        chunk_ids = [hit.payload['chunk_id'] for hit in search_result if 'chunk_id' in hit.payload]
        
        if chunk_ids:
             with self.graph_store.get_session(self.collection_name) as session:
                 # KG-guided Expansion: Get entities in chunk AND their 1-hop neighbors
                 result = session.run("""
                    MATCH (c:Chunk {collection: $collection})-[:MENTIONS]->(e1:Entity)
                    WHERE c.id IN $ids
                    
                    // Expansion: Find related entities (1-hop)
                    MATCH (e1)-[r]-(e2:Entity)
                    RETURN e1.name as s, type(r) as p, e2.name as o
                    LIMIT 20
                 """, ids=chunk_ids, collection=self.collection_name)
                 
                 triples = [f"({r['s']}, {r['p']}, {r['o']})" for r in result]
                 
                 if triples:
                     # "Data Translator": Verbalize triples using LLM
                     raw_graph_data = "\n".join(triples)
                     
                     prompt = f"""
                     You are a Knowledge Graph Verbalizer.
                     Translate the following Graph Triples into a coherent, natural language summary.
                     Focus on the relationships and facts relevant to the query context.
                     
                     Triples:
                     {raw_graph_data}
                     
                     Natural Summary:
                     """
                     
                     messages = [{"role": "user", "content": prompt}]
                     response = self.llm_client.client.chat.completions.create(
                        model=self.llm_client.model,
                        messages=messages,
                        temperature=0.3
                     )
                     verbalized_text = response.choices[0].message.content
                     
                     contexts.append({
                         "source": "KG2RAG (Graph Context)",
                         "text": verbalized_text,
                         "score": 1.0
                     })
        return contexts
