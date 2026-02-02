# 플랫폼 구현 계획: GraphRAG 구조 및 파이프라인

## 1. 목표 (Goal)
PDF를 수집하고, 레이아웃/계층 구조를 이해하며, **3계층 그래프 (텍스트청크 -> 개체 -> 커뮤니티)**를 구축하고 **벡터 저장소(Qdrant)**와 동기화하는 확장 가능한 GraphRAG 플랫폼을 구축합니다.

## 2. 디렉토리 구조 (`graphrag-platform/`)
```text
├── src/
│   ├── ingestion/
│   │   ├── parser.py       # 레이아웃 인식 PDF 파싱 (PyMuPDF)
│   │   ├── chunker.py      # 설정 가능한 청킹 (크기, 오버랩)
│   │   └── extractor.py    # LLM 기반 개체/관계 추출
│   ├── storage/
│   │   ├── vector.py       # Qdrant 핸들러
│   │   └── graph.py        # Neo4j 핸들러 (3계층 로직)
│   ├── pipeline.py         # 오케스트레이터 (PDF -> 저장소 적재 흐름 제어)
│   └── utils/
│       └── llm.py          # LLM 클라이언트 래퍼
├── app.py                  # Streamlit UI (설정 및 시각화)
├── main.py                 # CLI/진입점
└── requirements.txt
```

## 3. 핵심 전략 (Key Strategies)

### A. 레이아웃 인식 파싱 (Layout-Aware Parsing)
*   **도구**: `pdf4llm` (PyMuPDF 기반 Markdown 변환).
*   **로직**: PDF를 LLM 친화적인 Markdown으로 변환하여 헤더, 표, 리스트 구조를 보존합니다.
*   **결과**: 구조화된 Markdown 텍스트 (챕터/섹션 헤더 포함).

### B. 지능형 청킹 (Intelligent Chunking)
*   **설정**: `chunk_size` (기본 500), `chunk_overlap` (기본 50).
*   **전략**: 의미적 맥락을 유지하기 위해 가능한 한 섹션(Section) 경계 내에서 청킹합니다.

### C. 3계층 그래프 아키텍처 (Neo4j)
1.  **Level 1: 문서/청크 계층 (Document/Chunk Layer)**
    *   `(:Document)-[:HAS_CHUNK]->(:Chunk)`
    *   청크는 원문 텍스트 속성과 임베딩 참조를 포함합니다.
2.  **Level 2: 개체 계층 (Entity Layer)**
    *   `(:Chunk)-[:MENTIONS]->(:Entity)`
    *   개체는 `name`, `type`, `description`을 가집니다.
    *   `(:Entity)-[:RELATED_TO {weight: ...}]->(:Entity)`
3.  **Level 3: 커뮤니티/요약 계층 (Community/Summary Layer)**
    *   `(:Entity)-[:BELONGS_TO]->(:Community)`
    *   커뮤니티는 LLM이 생성한 `summary`를 가집니다. (전역 검색용)

### D. 그래프 구축 전략 (UI 선택 가능)
1.  **Text2Cypher**: LLM이 자연어 질문을 Cypher 쿼리로 변환. (데이터 탐색용, 유연함)
2.  **Vector-Link**: 문서를 청크 노드로 만들고 벡터로 연결. (일반 RAG, 재현율 우수)
3.  **Template 기반**: 미리 정의된 스키마(기업, 인물 등)에 맞춰 추출. (정확도 높음, SaaS용)
4.  **GraphRAG (Community)**: 노드 그룹을 클러스터링하여 상위 요약 생성. (전체 맥락 파악용)

### E. 파이프라인 및 UI (Streamlit)
*   **UI 기능**:
    *   **Qdrant 설정**: `Chunk Size`, `Overlap` 슬라이더 조정 가능.
    *   **Graph 전략**: 위 4가지 전략 중 선택 (Radio Button).
    *   **Hybrid 옵션**: Vector 검색 + 선택한 Graph 전략 리트리버 결합.
1.  **입력**: PDF 업로드.
2.  **처리**: 선택된 전략에 따라 파싱 및 적재.
3.  **검색**: 하이브리드 검색 수행 및 결과 비교.

## 4. 사용자 검토 필요 사항
> [!IMPORTANT]
> 이 아키텍처는 **Neo4j** (Graph)와 **Qdrant** (Vector)가 실행 중이어야 합니다.
> LLM (Exaone/Ollama)은 추출 과정에서 많이 사용되므로 리소스가 충분해야 합니다.

## 검증 계획
*   샘플 기술 PDF를 적재합니다.
*   Neo4j Browser에서 3계층 구조(Chunk -> Entity -> Community)가 생성되었는지 확인합니다.
*   Qdrant에서 벡터가 정상적으로 조회되는지 확인합니다.


D. 그래프 구축 전략 (UI 선택 가능)
Text2Cypher: LLM이 자연어 질문을 Cypher 쿼리로 변환. (데이터 탐색용, 유연함)
Vector-Link: 문서를 청크 노드로 만들고 벡터로 연결. (일반 RAG, 재현율 우수)
Template 기반: 미리 정의된 스키마(기업, 인물 등)에 맞춰 추출. (정확도 높음, SaaS용)
GraphRAG (Community): 노드 그룹을 클러스터링하여 상위 요약 생성. (전체 맥락 파악용)
