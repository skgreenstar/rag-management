# import os
# from neo4j import GraphDatabase, basic_auth

# # Configuration
# NEO4J_URI = "neo4j://localhost:7687"
# NEO4J_USER = "neo4j"
# NEO4J_PASSWORD = "neo4j123"

# import sys

# def insert_medical_knowledge(collection_name="byokg_repo"):
#     driver = GraphDatabase.driver(NEO4J_URI, auth=basic_auth(NEO4J_USER, NEO4J_PASSWORD))
    
#     print(f"--- Inserting Medical Knowledge Graph (BYOKG Demo) into '{collection_name}' ---")
    
#     # We use f-string for the collection value in Cypher literal string. 
#     # Safe here as it comes from internal call, but parameterized query is better.
#     # Actually, in FOREACH, we can just pass parameter.
    
#     cypher_query = """
#     // 1. Define Diseases
#     MERGE (d1:Disease {name: "Tsutsugamushi Disease", description: "Acute febrile illness caused by Orientia tsutsugamushi."})
#     MERGE (d2:Disease {name: "Influenza", description: "Viral infection that attacks your respiratory system."})
    
#     // 2. Define Symptoms
#     MERGE (s1:Symptom {name: "High Fever"})
#     MERGE (s2:Symptom {name: "Skin Rash"})
#     MERGE (s3:Symptom {name: "Muscle Pain"})
#     MERGE (s4:Symptom {name: "Cough"})
#     MERGE (s5:Symptom {name: "Eschar", description: "Black scab at the bite site"})
    
#     // 3. Define Relationships (Knowledge)
#     MERGE (d1)-[:HAS_SYMPTOM {probability: "High"}]->(s1)
#     MERGE (d1)-[:HAS_SYMPTOM {probability: "High"}]->(s2)
#     MERGE (d1)-[:HAS_SYMPTOM {probability: "Medium"}]->(s3)
#     MERGE (d1)-[:HAS_SYMPTOM {probability: "Critical"}]->(s5)
    
#     MERGE (d2)-[:HAS_SYMPTOM {probability: "High"}]->(s1)
#     MERGE (d2)-[:HAS_SYMPTOM {probability: "High"}]->(s4)
#     MERGE (d2)-[:HAS_SYMPTOM {probability: "Medium"}]->(s3)
    
#     // 4. Label as 'MedicalKnowledge' for BYOKG isolation and Add Collection Property
#     FOREACH (n IN [d1, d2, s1, s2, s3, s4, s5] | 
#         SET n:MedicalKnowledge, n.collection = $collection
#     )
#     """
    
#     with driver.session() as session:
#         session.run(cypher_query, collection=collection_name)
        
#     driver.close()
#     print(f"✅ Medical Knowledge Graph inserted successfully into scope: {collection_name}")

# if __name__ == "__main__":
#     # Check for CLI arg
#     target_collection = sys.argv[1] if len(sys.argv) > 1 else "byokg_repo"
#     insert_medical_knowledge(target_collection)
