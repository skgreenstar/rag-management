from typing import List, Dict, Any
from .base import RetrievalStrategy

class BYOKGStrategy(RetrievalStrategy):
    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        BYOKG Strategy (Strict Mode):
        1. Entity Linking (Validate terms against DB)
        2. Schema-aware Cypher Generation (Use official names)
        3. Execution & Verification
        """
        contexts = []
        
        # 1. Entity Extraction (LLM)
        # Ask LLM which entities it THINKS are in the query
        extract_prompt = f"Extract potential entities (Proper Nouns, IDs, Codes) from this query: '{query}'. Return as comma-separated list."
        candidates_str = self._generate_llm_response(extract_prompt)
        candidates = [c.strip() for c in candidates_str.split(',')]
        
        valid_entities = []
        
        # 2. Entity Linking (Validation against DB)
        # Check if these candidates actually exist in the Graph
        with self.graph_store.get_session(self.collection_name) as session:
             for cand in candidates:
                 # Fuzzy match or exact match check
                 # Using contains for broader matching in legacy DBs
                 check_result = session.run("""
                    MATCH (n)
                    WHERE n.collection = $collection AND toLower(n.name) CONTAINS toLower($cand)
                    RETURN distinct n.name as official_name, labels(n) as lbl
                    LIMIT 1
                 """, collection=self.collection_name, cand=cand)
                 
                 record = check_result.single()
                 if record:
                     # Clean labels: filter out internal labels containing underscores or collection names if possible
                     raw_labels = record['lbl']
                     clean_labels = [l for l in raw_labels if "_" not in l and "Chunk" not in l] 
                     # Fallback if all are filtered (e.g. only have internal labels)
                     best_label = clean_labels[0] if clean_labels else raw_labels[0]
                     
                     valid_entities.append({"candidate": cand, "official": record['official_name'], "label": best_label})
        
        if not valid_entities:
            # Fallback: strict mode failed
            return [{
                "source": "BYOKG (Validation)", 
                "text": f"❌ No valid entities found in Corporate DB matching your query: {candidates}. Please verify the terms.", 
                "score": 0.0
            }]

        # 3. Schema-Aware Cypher Generation
        # Construct constraints based on validated entities
        entity_constraints = [f"n.name = '{v['official']}'" for v in valid_entities] # Use strict equality for official names
        constraint_str = " OR ".join(entity_constraints)
        
        # 2.5 Fetch Schema (Labels & Relationships) to prevent Hallucination
        try:
             with self.graph_store.get_session(self.collection_name) as session:
                 schema_res = session.run(f"""
                    CALL db.schema.visualization() 
                    YIELD nodes, relationships
                    RETURN nodes, relationships
                 """)
                 rec = schema_res.single()
                 
                 # Parse schema 
                 node_labels = []
                 for n in rec['nodes']:
                     node_labels.extend([l for l in n.labels if "_" not in l])
                 
                 rel_types = []
                 for r in rec['relationships']:
                     rel_types.append(type(r))
                     
                 schema_summary = f"Labels: {list(set(node_labels))}, Relationships: {list(set(rel_types))}"
                 print(f"DEBUG: Fetched Schema for BYOKG: {schema_summary}")
        except Exception as e:
             print(f"DEBUG: Schema fetch failed: {e}")
             schema_summary = "Schema fetch failed. Assume basic schema: Labels: [Entity, Chunk], Relationships: [MENTIONS, RELATED_TO]"

        # Hallucination Guard: Explicitly forbid labels that are NOT in the schema
        # Common hallucinations for this domain
        forbidden_candidates = ['Report', 'Section', 'Metric', 'DisclosureItem', 'Page', 'Table']
        # Only forbid if they are really not in the schema (case insensitive check)
        existing_labels_lower = [l.lower() for l in node_labels] if 'node_labels' in locals() else ['entity', 'chunk']
        forbidden_list = [f for f in forbidden_candidates if f.lower() not in existing_labels_lower]
        
        prompt = f"""
        You are a Corporate DB Query Expert.
        Construct a precise Neo4j Cypher query to answer the goal.
        
        Goal: Answer "{query}"
        
        Confirmed Entities in DB:
        {valid_entities}
        
        REAL Graph Schema (USE THESE LABELS ONLY):
        {schema_summary}
        
        CRITICAL RULES (NO HALLUCINATIONS):
        1. The graph is likely FLAT: (:Chunk)-[:MENTIONS]->(:Entity)-[:RELATED]->(:Entity).
        2. DO NOT assume a hierarchical document structure (Report -> Section -> Item) unless it is listed in the Schema above.
        3. If the User asks for "Section X", look for an *Entity* named "X", NOT a (:Section) node.
        4. FORBIDDEN LABELS (Do NOT use these): {forbidden_list}
        
        Query Construction:
        1. START with the confirmed entities using their OFFICIAL NAMES.
           Example: MATCH (n) WHERE {constraint_str}
        2. EXPAND from these nodes to find relevant neighbors (1-2 hops).
           MATCH (n)-[r]-(neighbor)
        3. FILTER results:
           - ALWAYS add: WHERE n.collection = "{self.collection_name}" 
        4. RETURN interesting properties:
           RETURN n.name, n.description, type(r), neighbor.name
        5. Output ONLY the raw Cypher query string. No markdown.
        """
        
        cypher_query = self._generate_llm_response(prompt).strip().replace("```cypher", "").replace("```", "")
        
        # 4. Execute
        try:
            with self.graph_store.get_session(self.collection_name) as session:
                result = session.run(cypher_query)
                records = [r.data() for r in result]
                
                if not records:
                    contexts.append({
                        "source": "BYOKG (Execution)",
                        "text": f"Query was valid, but no related relationships found.\nQuery: {cypher_query}",
                        "score": 0.5
                    })
                else:
                    # Serialize
                    data_str = "\n".join([str(r) for r in records])
                    contexts.append({
                        "source": "BYOKG (Corporate DB)",
                        "text": f"✅ **Validated Data**:\n{data_str}",
                        "score": 1.0
                    })

        except Exception as e:
            contexts.append({
                "source": "BYOKG Error",
                "text": f"Query Error: {e}\nQuery: {cypher_query}",
                "score": 0.0
            })
            
        return contexts

    def _generate_llm_response(self, prompt: str) -> str:
        # Helper to call LLM (assuming self.llm_client.client exists)
        messages = [{"role": "system", "content": "You are a Cypher generator."}, {"role": "user", "content": prompt}]
        response = self.llm_client.client.chat.completions.create(
            model=self.llm_client.model,
            messages=messages,
            temperature=0.0
        )
        return response.choices[0].message.content
