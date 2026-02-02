from typing import List, Dict, Any
from .base import RetrievalStrategy

class KAGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        KAG-Solver Implementation:
        1. Logical Form Induction (Decompose Query)
        2. Iterative Hybrid Execution (Vector + Graph)
        3. Reasoning & Deduction
        """
        contexts = []
        
        # 1. Logical Form Induction
        plan_prompt = f"""
        You are a KAG-Solver (Logical Reasoning Engine).
        Decompose the User Query into 2-3 distinct, logical sub-questions to verify sequentially.
        Format: Return ONLY a bulled list (hyphens).
        User Query: "{query}"
        """
        plan_text = self._generate_llm_response(plan_prompt)
        # Parse text steps
        steps = [line.strip('- ').strip() for line in plan_text.split('\n') if line.strip().startswith('-')]
        if not steps: 
            steps = [query]
            
        contexts.append({
            "source": "KAG (Logical Plan)",
            "text": f"**Reasoning Steps**:\n{plan_text}",
            "score": 1.0
        })
        
        # 2. Iterative Solver Loop (Detective Board)
        evidence_board = []
        
        for step in steps:
            # A. Vector Evidence
            emb = self.embedding_model.encode([step], return_dense=True)['dense_vecs'][0]
            search_result = self.qdrant.query_points(
                collection_name=self.collection_name, query=emb, limit=2, with_payload=True
            ).points
            
            # Gather Text and Graph Info for this step
            found_ids = []
            for hit in search_result:
                text_content = hit.payload.get('text', '')[:200] + "..."
                evidence_board.append(f"[Text Evidence] ({step}): {text_content}")
                if 'chunk_id' in hit.payload:
                    found_ids.append(hit.payload['chunk_id'])
            
            # B. Graph Evidence (Contextualize)
            if found_ids:
                 with self.graph_store.get_session(self.collection_name) as session:
                     # Find entities related to these evidence chunks
                     result = session.run("""
                        MATCH (c:Chunk {collection: $collection})-[:MENTIONS]->(e:Entity)
                        WHERE c.id IN $ids
                        RETURN DISTINCT e.name as entity
                        LIMIT 5
                     """, ids=found_ids, collection=self.collection_name)
                     
                     entities = [r['entity'] for r in result]
                     if entities:
                         evidence_board.append(f"[Graph Context] ({step}): Related Entities -> {', '.join(entities)}")

        evidence_str = "\n".join(evidence_board)
        contexts.append({
            "source": "KAG (Evidence Board)",
            "text": f"**Detective Board (Evidence)**:\n{evidence_str}",
            "score": 1.0
        })
        
        # 3. Final Deduction
        deduction = self._generate_llm_response(f"""
        User Query: {query}
        
        Logical Plan:
        {plan_text}
        
        Detective Board (Evidence):
        {evidence_str}
        
        Task: Perform a logical deduction to answer the query. Use 'Therefore' or 'Consequently' to show reasoning.
        """)
        
        contexts.append({
            "source": "KAG (Deduction)",
            "text": f"**Final Deduction**:\n{deduction}",
            "score": 1.0
        })
        
        return contexts

    def _generate_llm_response(self, prompt: str) -> str:
        messages = [{"role": "system", "content": "You are a KAG-Solver (Knowledge Augmented Generator)."}, {"role": "user", "content": prompt}]
        try:
            response = self.llm_client.client.chat.completions.create(
                model=self.llm_client.model,
                messages=messages,
                temperature=0.0
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error generation reasoning: {e}"
