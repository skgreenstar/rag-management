from .ingestion.parser import PDFParser
from .ingestion.chunker import Chunker
from .ingestion.extractor import SchemaExtractor
from .storage.vector import VectorStore
from .storage.graph import GraphStore
from FlagEmbedding import BGEM3FlagModel
import os
from .utils.llm import LLMClient
import networkx as nx
from cdlib import algorithms
import json

class IngestionPipeline:
    def __init__(self, 
                 qdrant_url="http://localhost:6333", 
                 neo4j_uri="neo4j://localhost:7687", 
                 llm_model="exaone3.5:7.8b",
                 chunk_size=500,
                 chunk_overlap=50,
                 collection_name="platform_chunks"):
        
        # Modules
        self.parser = PDFParser()
        self.chunker = Chunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.extractor = SchemaExtractor(model_name=llm_model)
        self.llm_client = LLMClient(model_name=llm_model)
        
        # Storage
        self.vector_store = VectorStore(url=qdrant_url, collection_name=collection_name)
        self.graph_store = GraphStore(uri=neo4j_uri)
        
        # Embedding Model (Load once)
        self.embedding_model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True)

    def run(self, file_path: str, mode: str = "hybrid", strategy: str = "GraphRAG"):
        """
        Main ingestion flow.
        Modes: 'vector_only', 'graph_only', 'hybrid'
        Strategies (Graph): 'Text2Cypher', 'VectorLink', 'Template', 'GraphRAG' (Community)
        """
        print(f"--- Starting Pipeline for {file_path} (Mode: {mode}, Strategy: {strategy}) ---")
        
        # 1. Parse & Chunk
        raw_chunks = self.parser.parse_with_metadata(file_path)
        chunks = self.chunker.chunk(raw_chunks)
        print(f"Generated {len(chunks)} chunks.")
        
        # 2. Embeddings (Vector)
        chunk_texts = [c['text'] for c in chunks]
        embeddings = self.embedding_model.encode(chunk_texts, return_dense=True)['dense_vecs']
        
        chunk_ids = []
        
        # 3. Vector Storage
        # Strict Isolation: GraphRAG should NOT pollute Vector DB.
        save_to_vector = True
        if strategy == "GraphRAG":
            save_to_vector = False
            print("Strict Isolation: Skipping Qdrant storage for GraphRAG.")

        if mode in ["vector_only", "hybrid"] and save_to_vector:
            print("Upserting to Qdrant...")
            chunk_ids = self.vector_store.add_chunks(chunks, embeddings)
        
        # 4. Graph Storage
        if mode in ["graph_only", "hybrid"]:
            print("Processing Graph Layer...")
            doc_name = os.path.basename(file_path)
            
            # Layer 1: Doc -> Chunks
            if not chunk_ids:
                 import uuid
                 for c in chunks:
                     if 'id' not in c:
                         c['id'] = str(uuid.uuid4())
            
            self.graph_store.add_document(doc_name, chunks, collection_name=self.vector_store.collection_name)
            
            # Layer 2: Entity Extraction (Expensive!)
            # Apply strategy logic here
            if strategy in ["Template", "GraphRAG"]:
                print("Extracting Entities (LLM)... this may take time.")
                for chunk in chunks:
                    entities = self.extractor.extract(chunk['text'])
                    if entities:
                        self.graph_store.add_entities(chunk['id'], entities, collection_name=self.vector_store.collection_name)
            
            elif strategy == "VectorLink":
                # Just link chunks, no entity extraction (already done in add_document)
                 pass
                 
            # Layer 3: Community (GraphRAG specific)
            if strategy == "GraphRAG":
                print("Building Communities... (Leiden Algorithm)")
                self._build_communities(self.vector_store.collection_name)

        print("--- Ingestion Complete ---")

    def _build_communities(self, collection_name: str):
        """
        GraphRAG Core: Leiden Algorithm + LLM Summarization
        """
        print(f"--- Running Community Detection for '{collection_name}' ---")
        
        # 1. Fetch Graph from Neo4j into NetworkX
        graph = nx.Graph()
        with self.graph_store.get_session(collection_name) as session:
            # Fetch nodes and edges for this collection
            result = session.run("""
                MATCH (s:Entity)-[r:RELATED_TO]->(o:Entity)
                WHERE s.collection = $collection AND o.collection = $collection
                RETURN s.name as source, o.name as target
            """, collection=collection_name)
            
            for record in result:
                graph.add_edge(record['source'], record['target'])
        
        if graph.number_of_nodes() == 0:
            print("No entities found for community detection.")
            return

        print(f"Graph loaded: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges.")

        # 2. Run Leiden Algorithm using cdlib
        try:
            # method='modularity' or 'cpm'. modularity is standard for general use.
            communities = algorithms.leiden(graph) 
            # communities.communities is a list of lists of nodes
            com_list = communities.communities
            print(f"Detected {len(com_list)} communities.")
        except Exception as e:
            print(f"Leiden failed ({e}), falling back to Louvain (NetworkX).")
            # Fallback to simple connected components or Louvain if available
            com_list = list(nx.community.louvain_communities(graph))
            print(f"Detected {len(com_list)} communities (Louvain).")

        # 3. Summarize & Write
        with self.graph_store.driver.session() as session:
            for idx, members in enumerate(com_list):
                if len(members) < 2: continue # Skip singletons to reduce noise
                
                com_name = f"Community_{idx}"
                member_str = ", ".join(members[:20]) # Limit for prompt context
                
                # Generate Summary using LLM
                prompt = f"""
                Analyze the following list of entities that belong to a single community/topic.
                Entities: {member_str}
                
                1. Identify the common topic.
                2. Write a concise summary (3 sentences) explaining this topic.
                3. Provide a short Title.
                
                Format: JSON {{ "title": "...", "summary": "..." }}
                """
                try:
                    resp = self.llm_client.generate(prompt)
                    # Simple JSON parsing (robustness needed ideally)
                    if "```json" in resp:
                         resp = resp.split("```json")[1].split("```")[0]
                    data = json.loads(resp)
                    title = data.get("title", com_name)
                    summary = data.get("summary", "No summary.")
                except:
                    title = f"Topic {idx}"
                    summary = f"Cluster of entities including {member_str}."

                # Write to Neo4j
                session.run("""
                    MERGE (c:Community {name: $title, collection: $collection})
                    SET c.summary = $summary, c.id = $cid
                    
                    WITH c
                    UNWIND $members as member
                    MATCH (e:Entity {name: member, collection: $collection})
                    MERGE (e)-[:BELONGS_TO]->(c)
                """, title=title, summary=summary, cid=str(idx), members=members, collection=collection_name)
                
                print(f"  + Created Community: {title} ({len(members)} members)")
