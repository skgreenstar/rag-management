from typing import List, Dict, Any
from .base import RetrievalStrategy

class GraphRAGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Real GraphRAG Global Search (Community Summaries)
        Instead of searching Chunks, we search Community nodes directly.
        (This assumes Community nodes have 'summary' property indexed or available)
        """
        contexts = []
        
        # In a real GraphRAG Global Search, we map the query to communities.
        # Since we use Qdrant for vectors, let's assume we might have 'community_summaries' collection
        # OR we search chunks -> find community -> Read Summary.
        
        # However, to be "Global", we should ideally vector search the Summaries directly.
        # For this PoC, we will try to find communities via broad keyword matching or vector search on chunks 
        # and then prioritize the Community Summary over the Chunk text.
        
        # 1. Pure Graph Global Search
        # Since we do NOT store vectors for GraphRAG (as per strict isolation), we must fetch summaries from Neo4j.
        # Strategy: Fetch ALL Community Summaries for this collection -> Rank in-memory.
        # Warning: This scales poorly for millions of communities, but excellent for PoC/mid-size.
        # For production, we would index Community Summaries in a SEPARATE Vector Index or use Neo4j Vector Index.
        
        try:
             with self.graph_store.get_session(self.collection_name) as session:
                 # Fetch all community summaries in this Knowledge Base
                 result = session.run("""
                    MATCH (c:Community {collection: $collection})
                    WHERE c.summary IS NOT NULL
                    RETURN c.name as name, c.summary as summary
                    LIMIT 200
                 """, collection=self.collection_name)
                 
                 communities = [{"name": r["name"], "summary": r["summary"]} for r in result]
                 print(f"DEBUG: Found {len(communities)} communities in Neo4j.")
                 
                 if not communities:
                     print("DEBUG: No communities found.")
                     return [{
                         "source": "GraphRAG (System)", 
                         "text": "No Community Reports found in this Knowledge Base. Please run ingestion first.",
                         "score": 0.0
                     }]

                 # 2. In-Memory Ranking (Cosine Similarity)
                 query_vec = self.embedding_model.encode([query], return_dense=True)['dense_vecs'][0]
                 summary_texts = [c['summary'] for c in communities]
                 summary_vecs = self.embedding_model.encode(summary_texts, return_dense=True)['dense_vecs']
                 
                 # Calculate similarity
                 import numpy as np
                 def cosine_similarity(a, b):
                     return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
                 
                 scores = []
                 for i, vec in enumerate(summary_vecs):
                     score = cosine_similarity(query_vec, vec)
                     scores.append((score, communities[i]))
                 
                 # Sort and Top-K
                 scores.sort(key=lambda x: x[0], reverse=True)
                 if scores:
                      print(f"DEBUG: Top Score: {scores[0][0]:.4f} for {scores[0][1]['name']}")
                 
                 # Sort and Top-K
                 scores.sort(key=lambda x: x[0], reverse=True)
                 top_k = scores[:limit]
                 
                 for score, com in top_k:
                     contexts.append({
                         "source": "GraphRAG (Global Community Report)", 
                         "text": f"### Community: {com['name']}\n**Summary**: {com['summary']}\n*(Relevance: {score:.4f})*",
                         "score": float(score)
                     })
                     
        except Exception as e:
            return [{
                "source": "GraphRAG (Error)", 
                "text": f"Global Search Failed: {e}",
                "score": 0.0
            }]
            
        return contexts
