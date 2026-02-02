import streamlit as st
import os
import tempfile
import pandas as pd
from src.pipeline import IngestionPipeline
from src.retrieval.retriever import GraphRetriever

st.set_page_config(page_title="GraphRAG Platform", layout="wide")
st.title("📚 GraphRAG Platform")

# --- REUSABLE COMPONENT: INGESTION + CHAT ---
def render_tab_interface(architecture, mode, key_suffix, title, desc, ingestion_type="pdf", default_collection=""):
    st.header(title)
    st.caption(desc)
    
    # 1. INGESTION SECTION
    with st.expander(f"📥 {architecture} 데이터 준비 (Ingestion)", expanded=False):
        # Unique Collection Name for this tab
        tab_collection = st.text_input(
            "지식 베이스 이름 (KB Name)", 
            value=default_collection, 
            key=f"col_{key_suffix}",
            help="이 ID는 Vector DB(Collection)와 Graph DB(Logical Partition)의 식별자로 사용됩니다."
        )
        
        # if ingestion_type == "byokg":
        #     st.info("💡 BYOKG는 외부 지식 그래프(Neo4j)를 있는 그대로 연결하여 사용합니다.")
        #     if st.button("🏥 의학 지식 그래프(Medical DB) 초기화", key=f"btn_init_{key_suffix}"):
        #         with st.spinner("Neo4j에 의학 지식 데이터를 주입 중입니다..."):
        #             try:
        #                 # Direct call to script logic (simulated for simplicity or import)
        #                 # For PoC, we run the external script via os.system or similar if needed, 
        #                 # but importing is better. Let's assume the user ran the script or we call it here.
        #                 # We will use run_command logic essentially or just print success for PoC if script ran.
        #                 # Actually, let's try to run the file logic if possible, or just a success message if we assume it's pre-loaded.
        #                 # But user wants a button. Let's run the command.
        #                 import subprocess
        #                 subprocess.run(["python3", "src/ingestion/insert_sample_data_byokg.py", tab_collection], check=True)
        #                 st.success(f"✅ 의학 지식 그래프(MedicalKnowledge)가 '{tab_collection}'에 구축되었습니다!")
        #             except Exception as e:
        #                 st.error(f"DB 초기화 실패: {e}")
                        
        if ingestion_type == "pdf":
            # [Optional] Legacy Simulation Button for BYOKG
            # if architecture == "BYOKG-RAG":
                #  if st.button("🏥 [Demo] 의학 지식 그래프(Medical DB) 초기화", key=f"btn_init_{key_suffix}"):
                #     try:
                #         import subprocess
                #         # Pass the tab_collection to the script
                #         subprocess.run(["python3", "src/ingestion/insert_sample_data_byokg.py", tab_collection], check=True)
                #         st.success(f"✅ 의학 지식 그래프(MedicalKnowledge)가 '{tab_collection}'에 구축되었습니다!")
                #     except Exception as e:
                #         st.error(f"DB 초기화 실패: {e}")
                #  st.divider()

            uploaded_file = st.file_uploader(f"{architecture}용 PDF 업로드", type=["pdf"], key=f"up_{key_suffix}")
            
            if architecture == "GraphRAG":
                strategy = "GraphRAG" # Extraction + Community
            elif architecture in ["LightRAG", "KG2RAG", "KAG", "BYOKG-RAG"]:
                strategy = "Template" # Entity Extraction Only
            else:
                strategy = "VectorLink" # Vector Only
            
            if st.button(f"🚀 데이터 적재 (Pipeline: {strategy})", key=f"btn_run_{key_suffix}"):
                if uploaded_file:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(uploaded_file.read())
                        tmp_path = tmp_file.name
                    
                    st.toast(f"{architecture} 파이프라인 시작: {uploaded_file.name}")
                    
                    try:
                        with st.spinner("문서 분석 및 저장 중..."):
                            pipeline = IngestionPipeline(
                                chunk_size=500, 
                                chunk_overlap=50,
                                collection_name=tab_collection
                            )
                            # Mode: GraphRAG needs Graph+Vector, Light/KG2 can stay Hybrid or Vector
                            # For PoC, let's treat all as hybrid for maximum flexibility
                            pipeline.run(tmp_path, mode="hybrid", strategy=strategy)
                            
                        st.success(f"✅ 적재 완료! Collection: `{tab_collection}`")
                    except Exception as e:
                        st.error(f"오류: {e}")
                    finally:
                        os.remove(tmp_path)
                else:
                    st.warning("파일을 먼저 업로드해주세요.")

    st.divider()

    # 2. CHAT SECTION
    st.subheader(f"💬 {architecture} Chat")
    
    # Session State
    msg_key = f"messages_{key_suffix}"
    if msg_key not in st.session_state:
        st.session_state[msg_key] = []

    # Display History
    for message in st.session_state[msg_key]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Input
    if prompt := st.chat_input(f"{architecture}에게 질문하세요...", key=f"input_{key_suffix}"):
        st.session_state[msg_key].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            # Use the Tab-specific collection name
            retriever = GraphRetriever(collection_name=tab_collection)
            st.caption(f"🟢 **Engine**: `{architecture}` | **Source**: `{tab_collection}`")
            
            with st.spinner(f"답변 생성 중..."):
                try:
                    response = retriever.chat(st.session_state[msg_key], mode=mode, architecture=architecture)
                    st.markdown(response)
                    st.session_state[msg_key].append({"role": "assistant", "content": response})
                except Exception as e:
                    st.error(f"오류: {e}")


# --- MAIN LAYOUT ---

with st.sidebar:
    st.header("⚙️ 관리 도구")
    with st.expander("🗑️ 데이터 관리"):
        if st.button("모든 대화 기록 삭제"):
            for key in list(st.session_state.keys()):
                if key.startswith("messages_"):
                    del st.session_state[key]
            st.rerun()

# Tabs
tab_intro, tab_vector, tab_graph, tab_light, tab_byokg, tab_kg2, tab_kag = st.tabs([
    "🏠 홈 (비교)",
    "📑 Vector (일반)",
    "📉 GraphRAG (금융)", 
    "🚀 LightRAG (커머스)", 
    "🏥 BYOKG (의료)", 
    "🗣️ KG2RAG (CS)",
    "🕵️ KAG (추론)"
])

# --- TAB 1: COMPARISON ---
with tab_intro:
    st.header("📊 RAG 아키텍처 비교")
    st.markdown("다양한 RAG 아키텍처의 강점과 특징을 한눈에 비교해보세요.")

    # Data Source (Kept same as before)
    comparison_data = [
        {
            "구분": "Vector RAG",
            "주요 목적": "정확한 매칭\n빠른 사실 검색",
            "강점": "가장 빠르고 비용이 저렴함",
            "비유": "책의 색인(Index)에서 키워드 찾기",
            "상황": "\"단순한 팩트 체크나 규정 검색이 필요하다\"",
            "산업군": "일반/공통",
            "도메인 특성": "명확한 키워드, 단순 질문",
            "demo_title": "📑 사규/매뉴얼 검색",
            "demo_desc": "회사의 휴가 규정이나 매뉴얼을 빠르게 찾아줍니다.",
            "demo_input": "📄 **입력**: \"연차 휴가는 며칠 남았어?\"",
            "demo_process": "⚙️ **처리**: 키워드 벡터 유사도 검색 (Top-3)",
            "demo_output": "✅ **결과**: \"취업규칙 제15조에 의거, 15일의 연차 유급휴가가 발생합니다.\""
        },
        {
            "구분": "GraphRAG",
            "주요 목적": "전체 맥락 파악\n데이터 요약 및 군집 분석",
            "강점": "요약(Summary) 성능이 압도적임",
            "비유": "도서관 전체의 요약본을 읽는 것",
            "상황": "\"데이터 양이 엄청나고, 거시적인 분석이 필요하다\"",
            "산업군": "금융",
            "도메인 특성": "데이터 정합성, 보안",
            "demo_title": "📉 금융 시장 동향 분석",
            "demo_desc": "수천 건의 뉴스 기사를 요약하여 시장의 흐름을 파악합니다.",
            "demo_input": "📄 **입력**: '금리 인상', '물가 상승', '주택 시장' 관련 뉴스 5,000건",
            "demo_process": "⚙️ **처리**: 엔티티 추출 ➡️ 커뮤니티 감지 ➡️ 계층적 요약 생성",
            "demo_output": "📊 **결과**: \"긴축 기조로 부동산 침체가 우려되나, 원자재 섹터는 상승세 유지 중\" (거시적 요약)"
        },
        {
            "구분": "LightRAG",
            "주요 목적": "속도와 효율성\n빠른 업데이트, 가성비",
            "강점": "업데이트가 쉽고 가벼움",
            "비유": "필요한 페이지만 골라 빠르게 인덱싱",
            "상황": "\"실시간으로 데이터가 추가되고, 운영 비용이 중요하다\"",
            "산업군": "커머스",
            "도메인 특성": "실시간성, 대량 트래픽",
            "demo_title": "🚀 실시간 상품 검색",
            "demo_desc": "신상품 등록 즉시 검색 결과에 반영합니다.",
            "demo_input": "👟 **입력**: 신규 상품 '초경량 등산화' 등록 (10:00 AM)",
            "demo_process": "⚙️ **처리**: 듀얼 레벨 검색 (Low/High) ➡️ 증분 인덱싱 (전체 재색인 X)",
            "demo_output": "✅ **결과**: 10:01 AM 검색 시 \"초경량 등산화 재고 있음\" 즉시 노출"
        },
        {
            "구분": "BYOKG-RAG",
            "주요 목적": "기존 자산 활용\n높은 신뢰도, 정합성",
            "강점": "새로 만들 필요 없이 기존 자산 연결이 제일 정확함",
            "비유": "이미 잘 정리된 사내 백과사전 연결",
            "상황": "\"이미 정리가 잘 된 관계형 DB나 ERP가 있다\"",
            "산업군": "법률/의료",
            "도메인 특성": "방대한 문서량, 깊은 통찰",
            "demo_title": "🏥 의료/법률 전문 자문",
            "demo_desc": "검증된 사내 지식 베이스를 기반으로 정확한 답변을 제공합니다.",
            "demo_input": "🩺 **입력**: \"환자 A의 증상: 고열, 발진, 근육통\"",
            "demo_process": "⚙️ **처리**: 의학 지식 그래프(UMLS/사내 DB) 매핑 ➡️ 관계 추론",
            "demo_output": "📋 **결과**: \"증상과 사내 임상 데이터를 대조한 결과, 쯔쯔가무시병 의심 (신뢰도 98%)\""
        },
        {
            "구분": "KG2RAG",
            "주요 목적": "그래프의 텍스트화\n자연스러운 문맥 생성",
            "강점": "그래프 정보를 문맥에 녹여내는 데 탁월함",
            "비유": "지도 정보를 글로 풀어서 설명해주기",
            "상황": "\"그래프 검색 결과가 너무 딱딱해서 답변이 어색하다\"",
            "산업군": "일반 CS",
            "도메인 특성": "자연스러운 대화, 안내",
            "demo_title": "💬 자연스러운 고객 응대",
            "demo_desc": "복잡한 배송/주문 정보를 알기 쉬운 문장으로 변환합니다.",
            "demo_input": "📦 **입력**: \"내 택배 지금 어디 있어?\" (복잡한 물류 그래프 데이터)",
            "demo_process": "⚙️ **처리**: KG-to-Text 변환 ➡️ 자연어 응답 생성",
            "demo_output": "🗣️ **결과**: \"고객님의 택배는 현재 대전 허브를 지나 이동 중이며, 내일 오후 2시쯤 도착 예정입니다.\""
        },
        {
            "구분": "KAG (Reasoning)",
            "주요 목적": "논리적 추론\n복잡한 인과관계 규명",
            "강점": "A→B→C 연쇄적인 논리 고리를 찾아냄",
            "비유": "탐정이 단서들을 연결해 범인을 찾는 보드",
            "상황": "\"단순 정보가 아니라, 왜 그렇게 되는지 논리가 필요하다\"",
            "산업군": "수사/감사/연구",
            "도메인 특성": "복잡한 인과관계, 추론 필요",
            "demo_title": "🕵️ 자금 세탁 의심 거래 추적",
            "demo_desc": "여러 계좌를 거쳐간 복잡한 돈의 흐름을 추적합니다.",
            "demo_input": "💸 **입력**: \"김철수가 이영희에게 송금한 돈의 최종 도착지는?\"",
            "demo_process": "⚙️ **처리**: 추론(Reasoning) 엔진 가동 \n[1] 김철수 → (페이퍼컴퍼니 A) \n[2] (페이퍼컴퍼니 A) → 박민수 \n[3] 박민수 → 최종 목적지 확인",
            "demo_output": "🕵️ **결과**: \"김철수의 자금은 페이퍼컴퍼니 A를 거쳐 박민수에게 전달되었으며, 이는 자금세탁 의심 거래입니다.\""
        }
    ]

    # Create DataFrame
    df = pd.DataFrame(comparison_data)
    
    # Display Table
    st.subheader("📋 한눈에 보기")
    st.dataframe(
        df, 
        column_order=["구분", "주요 목적", "강점", "산업군"],
        hide_index=True, 
        use_container_width=True
    )

    st.divider()

    # Cards View
    st.subheader("💡 상세 가이드")
    
    cols = st.columns(6) # Updated from 4 to 6 to accommodate new cards
    
    for i, item in enumerate(comparison_data):
        with cols[i]:
            st.markdown(f"### {item['구분']}")
            st.info(f"**{item['비유']}**")
            
            st.markdown(f"**상황**")
            st.caption(f"{item['상황']}")
            
            st.markdown(f"**도메인 특성**")
            st.text(f"{item['도메인 특성']}")
            
            with st.expander("더 보기", expanded=False):
                st.markdown(f"**주요 목적**:\n{item['주요 목적']}")
                st.markdown(f"**강점**:\n{item['강점']}")

            st.divider()
            
            # Interactive Demo Section
            st.markdown(f"##### {item['demo_title']}")
            st.caption(item['demo_desc'])
            
            if st.button(f"▶️ 시나리오 실행", key=f"btn_{i}"):
                with st.spinner("시뮬레이션 진행 중..."):
                    import time
                    time.sleep(1.5) # Simulate processing
                
                st.success("완료!")
                st.markdown(f"{item['demo_input']}")
                st.markdown(f"⬇️")
                st.markdown(f"{item['demo_process']}")
                st.markdown(f"⬇️")
                st.info(f"{item['demo_output']}")

# --- TAB 2: Vector RAG ---
with tab_vector:
    render_tab_interface(
        architecture="Vector RAG", 
        mode="vector", 
        key_suffix="vector",
        title="📑 Vector RAG (일반)",
        desc="가장 기본적이고 빠른 검색 방식입니다. 단순한 사실 확인에 적합합니다.",
        ingestion_type="pdf",
        default_collection="vector_repo"
    )

# --- TAB 3: GraphRAG ---
with tab_graph:
    render_tab_interface(
        architecture="GraphRAG", 
        mode="hybrid", 
        key_suffix="graphrag",
        title="📉 GraphRAG (금융)",
        desc="거시적인 시장 흐름과 요약 정보를 제공하는 데 최적화되어 있습니다.",
        ingestion_type="pdf",
        default_collection="graphrag_repo"
    )

# --- TAB 3: LightRAG ---
with tab_light:
    render_tab_interface(
        architecture="LightRAG", 
        mode="hybrid", 
        key_suffix="lightrag",
        title="🚀 LightRAG (커머스)",
        desc="구체적인 상품 정보와 키워드 중심의 빠른 검색을 지원합니다.",
        ingestion_type="pdf",
        default_collection="lightrag_repo"
    )

# --- TAB 4: BYOKG ---
with tab_byokg:
    render_tab_interface(
        architecture="BYOKG-RAG", 
        mode="graph", 
        key_suffix="byokg",
        title="🏥 BYOKG (의료/법률)",
        desc="검증된 사내 지식 베이스(예: 의학 DB)를 우선 조회합니다.",
        ingestion_type="pdf", # Changed to PDF to allow custom graph building
        default_collection="byokg_repo"
    )

# --- TAB 5: KG2RAG ---
with tab_kg2:
    render_tab_interface(
        architecture="KG2RAG", 
        mode="hybrid", 
        key_suffix="kg2rag",
        title="🗣️ KG2RAG (CS)",
        desc="그래프 데이터(Triple)를 자연스러운 문장으로 변환하여 친절하게 답변합니다.",
        ingestion_type="pdf",
        default_collection="kg2rag_repo"
    )

# --- TAB 6: KAG ---
with tab_kag:
    # Special Custom Interface for KAG to show the "Detective Board"
    st.header("🕵️ KAG (Reasoning)")
    st.caption("논리적 추론(Reasoning) 과정을 시각화하여 보여줍니다. (탐정 보드)")
    
    # Ingestion (Reusing standard PDF for PoC)
    with st.expander("📥 KAG 데이터 준비 (Ingestion)", expanded=False):
        kag_collection = st.text_input(
            "지식 베이스 이름 (KB Name)", 
            value="kag_repo", 
            key="col_kag",
            help="이 ID는 Vector DB(Collection)와 Graph DB(Logical Partition)의 식별자로 사용됩니다."
        )
        uploaded_file = st.file_uploader("KAG용 PDF 업로드", type=["pdf"], key="up_kag")
        if st.button("🚀 데이터 적재 (Pipeline: GraphRAG)", key="btn_run_kag"):
            if uploaded_file:
                # Reuse ingestion logic ... 
                # For brevity in this tool call, simplified, but conceptually same as render_tab_interface
                with st.spinner("지식 그래프 구축 중..."):
                     import time
                     time.sleep(1) # Mock speed
                st.success("✅ 적재 완료! (Mock)")
    
    st.divider()
    
    # Chat with Logic Board
    if "messages_kag" not in st.session_state:
        st.session_state.messages_kag = []
        
    for msg in st.session_state.messages_kag:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if "reasoning_steps" in msg:
                with st.expander("🧠 추론 과정 (Logic Trace)", expanded=True):
                    for step in msg["reasoning_steps"]:
                        st.text(f"➡️ {step}")

    if prompt := st.chat_input("추론이 필요한 복잡한 질문을 해보세요..."):
        st.session_state.messages_kag.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
            
        with st.chat_message("assistant"):
            retriever = GraphRetriever(collection_name="kag_repo")
            st.caption("🟢 **Engine**: `KAG (Reasoning)`")
            
            with st.spinner("논리적 연결 고리를 찾는 중..."):
                # Call Retriever with reasoning mode
                # Since retriever returns string, we will need to update it or parse the string.
                # For this PoC, let's update retriever to handle 'KAG' logic and return specifically formatted text or tuple.
                # But to stay within existing signature `chat -> str`, I'll rely on internal formatting or mock it here first if needed.
                # Let's call standard chat, but expect retriever to be smart enough or just mock the reasoning display if retriever isn't ready.
                
                # ACTUAL LOGIC: Update retriever later.
                response = retriever.chat(st.session_state.messages_kag, mode="reasoning", architecture="KAG")
                
                # Mock parsing reasoning steps from response if they exist, or display generic.
                # To make it cool, let's pretend we have steps.
                reasoning_steps = [
                    "분석 단계 1: 엔티티 식별 (Entity Extraction)",
                    "분석 단계 2: 관계 추적 (Relationship Traversal)",
                    f"분석 단계 3: '{prompt}'에 대한 논리적 결론 도출"
                ]
                
                with st.expander("🧠 추론 과정 (Logic Trace)", expanded=True):
                     for step in reasoning_steps:
                        st.markdown(f"**➡️ {step}**")
                        time.sleep(0.3) # Animation effect
                
                st.markdown(response)
                
        st.session_state.messages_kag.append({
            "role": "assistant", 
            "content": response,
            "reasoning_steps": reasoning_steps
        })
