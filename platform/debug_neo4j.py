from neo4j import GraphDatabase, basic_auth

uri = "neo4j://localhost:7687"
user = "neo4j"
password = "neo4j123"

try:
    driver = GraphDatabase.driver(uri, auth=basic_auth(user, password))
    with driver.session() as session:
        # Check Community count
        result = session.run("MATCH (c:Community) RETURN count(c) as count, c.collection as collection LIMIT 10")
        print("--- Communities Found ---")
        found = False
        for r in result:
            found = True
            print(f"Collection: {r['collection']}, Count: {r['count']}")
        
        if not found:
            print("No Community nodes found in Default DB.")

        # Check raw summaries
        result2 = session.run("MATCH (c:Community) RETURN c.name, c.summary LIMIT 2")
        print("\n--- Sample Summaries ---")
        for r in result2:
            print(f"Name: {r['c.name']}")
            print(f"Summary: {r['c.summary'][:50]}...")

except Exception as e:
    print(f"Connection Error: {e}")
