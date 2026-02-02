from typing import List, Dict, Any
from openai import OpenAI
import json
import re

class SchemaExtractor:
    def __init__(self, model_name: str = "exaone3.5:7.8b", base_url: str = "http://localhost:11434/v1"):
        self.client = OpenAI(base_url=base_url, api_key="ollama")
        self.model = model_name

    def extract(self, text: str) -> List[Dict[str, str]]:
        """
        Extracts entities and relationships from text.
        Returns a list of dicts: {"subject": "...", "predicate": "...", "object": "...", "type": "..."}
        """
        system_prompt = """You are an expert Knowledge Graph builder. 
        Extract meaningful entities and relationships from the provided text.
        Return the output ONLY as a JSON list of objects with the following keys:
        - "subject": Source entity (e.g. "Apple")
        - "type": Entity type (e.g. "Company", "Person", "Technology")
        - "predicate": Relationship (e.g. "FOUNDED_BY", "USES")
        - "object": Target entity (e.g. "Steve Jobs")
        
        Example:
        [{"subject": "Apple", "type": "Company", "predicate": "RELEASED", "object": "iPhone"}]
        
        Do not include any explanation or markdown formatting (```json) outside the list.
        """
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Text:\n{text}"}
                ],
                temperature=0.1,
                max_tokens=2048
            )
            
            raw_response = response.choices[0].message.content.strip()
            return self._parse_json_robust(raw_response)
            
        except Exception as e:
            print(f"Extraction Error: {e}")
            return []

    def _parse_json_robust(self, text: str) -> List[Dict[str, str]]:
        """
        Attempts to parse JSON with heuristic cleaning.
        1. Finds the first '[' and last ']'
        2. Tries standard json.loads
        3. (Optional) Could try json_repair if installed
        """
        try:
            # 1. Naive cleaning
            # Find the first '[' and the last ']'
            match = re.search(r'(\[.*\])', text, re.DOTALL)
            if not match:
                # If no brackets found, maybe it's just a single object?
                # But we expect a list. 
                # Let's try to interpret lines if they look like json objects?
                # For now, if no format match, return empty or try full text
                return []
            
            json_str = match.group(1)
            
            # Simple fix for trailing commas in objects which LLMs love to do: e.g. "key": "value", }
            # careful not to break valid commas. 
            # This regex looks for , followed by whitespace and closing brace
            json_str = re.sub(r',\s*\}', '}', json_str)
            json_str = re.sub(r',\s*\]', ']', json_str)

            triples = json.loads(json_str)
            return triples
        except json.JSONDecodeError as e:
            print(f"JSON Parse Error (raw text len: {len(text)}): {e}")
            # Fallback: could try manual line-by-line parsing if the list is broken
            return []
        except Exception as e:
            print(f"Unexpected parsing error: {e}")
            return []

if __name__ == "__main__":
    extractor = SchemaExtractor()
    text = "Elon Musk founded SpaceX in 2002. SpaceX designs, manufactures and launches advanced rockets and spacecraft."
    result = extractor.extract(text)
    print(json.dumps(result, indent=2))
