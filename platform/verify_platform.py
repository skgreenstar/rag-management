from src.pipeline import IngestionPipeline
import os
from reportlab.pdfgen import canvas

def create_dummy_pdf(path):
    c = canvas.Canvas(path)
    c.drawString(100, 750, "# Introduction")
    c.drawString(100, 730, "GraphRAG is a technique to combine Knowledge Graphs and LLMs.")
    c.drawString(100, 710, "Neo4j is a graph database.")
    c.drawString(100, 690, "Qdrant is a vector database.")
    c.save()

def main():
    print("Running Verification...")
    
    # 1. Create Dummy PDF
    pdf_path = "test_doc.pdf"
    create_dummy_pdf(pdf_path)
    
    # 2. Init Pipeline
    pipeline = IngestionPipeline()
    
    # 3. Run Pipeline (Hybrid + GraphRAG Strategy)
    try:
        pipeline.run(pdf_path, mode="hybrid", strategy="GraphRAG")
        print("\n[SUCCESS] Pipeline completed successfully.")
    except Exception as e:
        print(f"\n[FAILURE] Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

if __name__ == "__main__":
    main()
