from typing import List, Dict, Any
from langchain_text_splitters import RecursiveCharacterTextSplitter

class Chunker:
    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", " ", ""],
            is_separator_regex=False
        )

    def chunk(self, parsed_chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Takes larger logical sections (from Parser) and splits them into
        embedding-friendly chunks (e.g. 500 chars) while preserving metadata.
        """
        final_chunks = []
        
        for item in parsed_chunks:
            text = item['text']
            base_meta = item['metadata']
            
            # Split the text
            splits = self.splitter.create_documents([text])
            
            for split in splits:
                # Merge metadata
                new_meta = base_meta.copy()
                # Could add start_index if needed
                
                final_chunks.append({
                    "text": split.page_content,
                    "metadata": new_meta
                })
                
        return final_chunks

if __name__ == "__main__":
    # Test
    sample_data = [{"text": "Hello world. " * 50, "metadata": {"section": "Test"}}]
    chunker = Chunker(chunk_size=100, chunk_overlap=10)
    result = chunker.chunk(sample_data)
    print(f"Generated {len(result)} chunks.")
    print(result[0])
