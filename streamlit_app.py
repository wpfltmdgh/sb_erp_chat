import streamlit as st
import sqlite3
import pandas as pd
import google.generativeai as genai
import os

# ==========================================
# 1. 초기 설정 및 Gemini API 연결
# ==========================================
st.set_page_config(page_title="SB선보 ERP 챗봇", page_icon="🏭", layout="wide")

# Streamlit의 secrets.toml에서 Gemini API 키 가져오기
try:
    gemini_api_key = st.secrets["GEMINI_API_KEY"]
    genai.configure(api_key=gemini_api_key)
    # Gemini 모델 초기화 (가장 빠르고 비용 효율적인 1.5-flash 모델 사용)
    model = genai.GenerativeModel('gemini-1.5-flash')
except FileNotFoundError:
    st.error("⚠️ 설정 오류: .streamlit/secrets.toml 파일이 없습니다.")
    st.stop()
except KeyError:
    st.error("⚠️ 설정 오류: secrets.toml 파일 안에 'GEMINI_API_KEY'가 설정되지 않았습니다.")
    st.stop()
except Exception as e:
    st.error(f"⚠️ Gemini API 설정 중 알 수 없는 오류가 발생했습니다: {e}")
    st.stop()

# ==========================================
# 2. DB 연결 및 AI 로직 (자연어 -> SQL -> 답변)
# ==========================================
def get_db_connection():
    db_path = "erp_database.db"
    if not os.path.exists(db_path):
        st.error(f"데이터베이스 파일({db_path})이 없습니다. 폴더에 복사해주세요.")
        st.stop()
    conn = sqlite3.connect(db_path)
    return conn

def ask_erp_bot(user_question):
    """사용자의 질문을 받아 DB를 조회하고 자연어로 답변을 반환하는 핵심 함수"""
    
    # 스키마 정보 (AI가 어떤 테이블이 있는지 알게 함)
    schema_info = """
    [데이터베이스 스키마]
    1. production_records (생산 실적): id, date, product_code, line_id, quantity, status
    2. material_inventory (원자재 재고): id, material_name, quantity, min_required, location
    3. supplier_delivery (협력사 납품): id, supplier_name, expected_date, actual_date, status, delay_days
    4. sales_orders (수주 관리): id, customer_name, product_code, quantity, due_date, status
    5. employees (직원 정보): id, name, department, role
    6. product_cost (제품 원가): id, product_code, material_cost, labor_cost, total_cost
    7. equipment_operation (설비 가동률): id, equipment_id, line_id, operation_rate, date
    
    제품코드: MU-A100(냉장고), MU-B200(세탁기), MU-C300(에어컨), MU-D400(건조기)
    협력사: 한국철강, 삼성전기, LG이노텍, 금강고무, 한화케미칼
    """

    # 1. 자연어를 SQL로 변환하는 프롬프트
    sql_prompt = f"""
    당신은 SB선보 그룹의 ERP 데이터베이스 관리자입니다.
    아래 스키마를 참고하여 사용자의 질문에 답하기 위한 정확한 SQLite SQL 쿼리문만 작성하세요.
    SQL 쿼리문 외에 다른 텍스트, 마크다운 기호(```sql 등)는 절대 포함하지 마세요.
    
    {schema_info}
    사용자 질문: {user_question}
    """

    try:
        # Gemini API로 SQL 생성
        response_sql = model.generate_content(sql_prompt)
        sql_query = response_sql.text.strip()
        
        # 간혹 마크다운이 붙어 나올 경우를 대비한 제거 처리
        sql_query = sql_query.replace("```sql", "").replace("```", "").strip()
        
        # 2. 생성된 SQL을 실제 DB에서 실행
        conn = get_db_connection()
        df = pd.read_sql_query(sql_query, conn)
        conn.close()

        # 3. 조회 결과를 바탕으로 최종 자연어 답변 생성
        data_string = df.to_string(index=False)
        summary_prompt = f"""
        사용자 질문: "{user_question}"
        
        데이터베이스 조회 결과:
        {data_string}
        
        위 조회 결과를 바탕으로 사용자에게 친절하고 명확하게 한국어로 요약해서 답변해주세요.
        만약 데이터가 비어있다면 "해당하는 조건의 데이터가 없습니다."라고 답변하세요.
        """
        
        response_summary = model.generate_content(summary_prompt)
        answer = response_summary.text
        
        return answer, df

    except Exception as e:
        return f"데이터를 처리하는 중 오류가 발생했습니다. (상세: {str(e)})", pd.DataFrame()

# ==========================================
# 3. Streamlit 화면 UI 구성
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- 사이드바 ---
with st.sidebar:
    st.title("🏭 SB선보 ERP 메뉴")
    
    st.subheader("💡 빠른 질문")
    quick_questions = [
        "이번 주 냉장고 모듈 생산량 알려줘",
        "재고 부족한 원자재 리스트",
        "납품 지연된 협력사 어디야?",
        "가동률 낮은 설비 보여줘"
    ]
    
    for q in quick_questions:
        if st.button(q):
            st.session_state.current_quick_question = q
            st.rerun()

    st.divider()
    
    st.subheader("📊 테이블 직접 조회")
    tables = [
        "production_records", "material_inventory", "supplier_delivery", 
        "sales_orders", "employees", "product_cost", "equipment_operation"
    ]
    selected_table = st.selectbox("테이블 선택", tables)
    if st.button("조회하기"):
        conn = get_db_connection()
        table_df = pd.read_sql_query(f"SELECT * FROM {selected_table} LIMIT 100", conn)
        conn.close()
        st.dataframe(table_df, use_container_width=True)

# --- 메인 채팅 화면 ---
st.header("🤖 SB선보 AI ERP 챗봇 (Gemini 버전)")
st.caption("궁금한 ERP 데이터를 자연어로 질문해보세요.")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "data" in msg and not msg["data"].empty:
            st.dataframe(msg["data"], use_container_width=True)

# 사용자 입력 처리
user_input = st.chat_input("ERP 데이터를 물어보세요...")
quick_input = st.session_state.pop("current_quick_question", None)
query = quick_input if quick_input else user_input

if query:
    st.session_state.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    with st.chat_message("assistant"):
        with st.spinner("DB에서 데이터를 찾고 분석 중입니다... 🔍"):
            answer, result_df = ask_erp_bot(query)
            
            st.markdown(answer)
            if not result_df.empty:
                st.dataframe(result_df, use_container_width=True)
                
                # 데이터가 있으면 차트도 시도
                numeric_cols = result_df.select_dtypes(include=['number']).columns
                if len(numeric_cols) > 0 and len(result_df.columns) > 1:
                    try:
                        text_col = result_df.select_dtypes(include=['object']).columns[0]
                        chart_data = result_df.set_index(text_col)[numeric_cols[0]]
                        st.bar_chart(chart_data)
                    except:
                        pass 

    st.session_state.messages.append({
        "role": "assistant", 
        "content": answer,
        "data": result_df
    })