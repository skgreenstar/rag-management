try:
    import fitz  # PyMuPDF
    import pdf4llm
except ImportError:
    raise ImportError("Please install pymupdf and pdf4llm: pip install pymupdf pdf4llm")

from typing import List, Dict, Any, Optional
import re

class PDFParser:
    def __init__(self):
        pass

    def parse(self, file_path: str) -> str:
        """
        Convert PDF to Markdown using pdf4llm.
        Preserves headers, lists, and tables.
        """
        print(f"Parsing PDF: {file_path}")
        # pdf4llm.to_markdown returns the full markdown string
        md_text = pdf4llm.to_markdown(file_path)
        return md_text

    def parse_with_metadata(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Parses PDF and splits it into logical sections based on Headers (#, ##).
        Returns a list of dicts: {'text': ..., 'metadata': {'header': ...}}
        """
        md_text = self.parse(file_path)
        
        # Simple splitting by Header level 1 or 2
        # Strategy:
        # 1. Split by line.
        # 2. Detect headers.
        # 3. Group content under headers.
        
        chunks = []
        lines = md_text.split('\n')
        
        current_header = "Intro"
        current_buffer = []
        
        for line in lines:
            # Check for Header 1 or 2 (e.g., "# Title" or "## Section")
            # We strictly look for "# " or "## " at start of line
            if re.match(r'^#{1,3}\s', line):
                # Save previous chunk if not empty
                if current_buffer:
                    chunks.append({
                        "text": "\n".join(current_buffer).strip(),
                        "metadata": {"section": current_header}
                    })
                    current_buffer = []
                
                # Update header
                current_header = line.strip().lstrip('#').strip()
                # Include header in the text as well for context
                current_buffer.append(line)
            else:
                current_buffer.append(line)
        
        # Last chunk
        if current_buffer:
            chunks.append({
                "text": "\n".join(current_buffer).strip(),
                "metadata": {"section": current_header}
            })
            
        return chunks

if __name__ == "__main__":
    # Test
    import sys
    if len(sys.argv) > 1:
        parser = PDFParser()
        chunks = parser.parse_with_metadata(sys.argv[1])
        for i, c in enumerate(chunks[:3]):
            print(f"--- Chunk {i} ---")
            print(f"Section: {c['metadata']['section']}")
            print(c['text'][:100] + "...")
