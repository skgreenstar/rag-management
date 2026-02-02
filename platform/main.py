import argparse
import sys
from src.pipeline import IngestionPipeline

def main():
    parser = argparse.ArgumentParser(description="GraphRAG Platform CLI")
    
    # Mode selection
    parser.add_argument("file", help="Path to PDF file")
    parser.add_argument("--mode", choices=["vector_only", "graph_only", "hybrid"], default="hybrid", help="Ingestion Mode")
    parser.add_argument("--strategy", choices=["Text2Cypher", "VectorLink", "Template", "GraphRAG"], default="GraphRAG", help="Graph Strategy")
    
    # Chunking config
    parser.add_argument("--chunk-size", type=int, default=500, help="Chunk size")
    parser.add_argument("--chunk-overlap", type=int, default=20, help="Chunk overlap")
    
    args = parser.parse_args()
    
    print(f"Initializing Pipeline (Chunk Size: {args.chunk_size}, Overlap: {args.chunk_overlap})...")
    
    try:
        pipeline = IngestionPipeline(
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap
        )
        
        pipeline.run(args.file, mode=args.mode, strategy=args.strategy)
        print("Done.")
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
