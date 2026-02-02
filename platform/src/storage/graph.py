from neo4j import GraphDatabase, basic_auth
from typing import List, Dict, Any

class GraphStore:
    def __init__(self, uri: str = "neo4j://localhost:7687", user: str = "neo4j", password: str = "neo4j123"):
        self.driver = GraphDatabase.driver(uri, auth=basic_auth(user, password))
        self.fallback_to_labels = False # Flag for Community Edition fallback

    def close(self):
        self.driver.close()

    def get_session(self, db_name: str):
        """
        Returns a session for the specific database.
        Handles checking if DB exists or if we need fallback.
        """
        sanitized_db = db_name.replace("-", "_") # Neo4j DB names restricted
        
        if self.fallback_to_labels:
            return self.driver.session() # Default DB, already fell back

        try:
            # 1. Lazy Database Creation (Enterprise Only)
            # We try to create/ensure the DB exists.
            # If this raises 'UnsupportedAdministrationCommand', we catch and fallback.
            try:
                with self.driver.session(database="system") as sys_sess:
                    sys_sess.run(f"CREATE DATABASE {sanitized_db} IF NOT EXISTS")
            except Exception as e:
                # If we can't create (Permission or Community Ed), we assume we can't use it.
                # But strict check: is it possible it exists but we can't create? 
                # Unlikely in this context. We treat creation failure as trigger for fallback.초ㅣ영
                raise e 

            # 2. Connectivity Check
            with self.driver.session(database=sanitized_db) as test_sess:
                test_sess.run("RETURN 1")

            return self.driver.session(database=sanitized_db)

        except Exception as e:
            error_str = str(e)
            if "UnsupportedAdministrationCommand" in error_str or "database does not exist" in error_str.lower():
                 # Community Edition or permissions issue -> Fallback
                 if not self.fallback_to_labels:
                     print(f"ℹ️ [GraphStore] Neo4j Enterprise features not available ({error_str.split('}')[0]}). Using Label Isolation (Community Edition compatible).")
                 self.fallback_to_labels = True
                 return self.driver.session() # Default DB
            else:
                 # Real error
                 print(f"⚠️ [GraphStore] Database connection error: {e}")
                 self.fallback_to_labels = True
                 return self.driver.session()

    def add_document(self, doc_name: str, chunks: List[Dict[str, Any]], collection_name: str = "default"):
        """
        Layer 1: Document -> Chunk
        """
        sanitized_db = collection_name.replace("-", "_")
        session = self.get_session(sanitized_db)
        
        # If fallback, we add an EXTRA label for isolation, instead of replacing the base label.
        # This ensures MATCH (n:Chunk) works for retrieval while providing specific labels for management.
        extra_label = f":{sanitized_db}_Document" if self.fallback_to_labels else ""
        extra_chunk_label = f":{sanitized_db}_Chunk" if self.fallback_to_labels else ""
        
        try:
            # Create Document Node
            # We always use :Document. If fallback, we attach extra label.
            session.run(f"""
                MERGE (d:Document{extra_label} {{name: $name, collection: $collection}})
            """, name=doc_name, collection=collection_name)
            
            for i, chunk in enumerate(chunks):
                chunk_id = chunk.get('id')
                text_preview = chunk['text'][:50] + "..."
                section = chunk['metadata'].get('section', 'Unknown')
                
                # Create Chunk Node and Link to Document
                session.run(f"""
                    MATCH (d:Document {{name: $doc_name, collection: $collection}})
                    MERGE (c:Chunk{extra_chunk_label} {{id: $chunk_id}})
                    SET c.text = $text, c.section = $section, c.index = $index, c.collection = $collection
                    MERGE (d)-[:HAS_CHUNK]->(c)
                """, doc_name=doc_name, chunk_id=chunk_id, text=text_preview, section=section, index=i, collection=collection_name)
        finally:
            session.close()

    def add_entities(self, chunk_id: str, entities: List[Dict[str, str]], collection_name: str = "default"):
        """
        Layer 2: Chunk -> Entity and Entity -> Entity (Relations)
        """
        sanitized_db = collection_name.replace("-", "_")
        session = self.get_session(sanitized_db)
        
        extra_chunk_label = f":{sanitized_db}_Chunk" if self.fallback_to_labels else ""
        extra_entity_label = f":{sanitized_db}_Entity" if self.fallback_to_labels else ""
        
        try:
            with session.begin_transaction() as tx:
                for triple in entities:
                    subj = triple['subject']
                    subj_type = triple.get('type', 'Entity')
                    pred = triple['predicate']
                    obj = triple['object']
                    
                    query = f"""
                    MATCH (c:Chunk {{id: $chunk_id}})
                    MERGE (s:Entity{extra_entity_label} {{name: $subj, collection: $collection}}) ON CREATE SET s.type = $subj_type
                    MERGE (o:Entity{extra_entity_label} {{name: $obj, collection: $collection}})
                    
                    MERGE (c)-[:MENTIONS]->(s)
                    MERGE (c)-[:MENTIONS]->(o)
                    
                    MERGE (s)-[r:RELATED_TO {{type: $pred}}]->(o)
                    """
                    tx.run(query, chunk_id=chunk_id, subj=subj, subj_type=subj_type, obj=obj, pred=pred, collection=collection_name)
        except Exception as e:
            print(f"Error adding entities: {e}")
        finally:
             session.close()
                
    def resolve_entities(self):
        """
        Simple Entity Resolution: Merge nodes with same name (already handled by MERGE).
        Advanced: Merge 'BioTech' and 'Biotechnology' (Future work).
        """
        pass
