# ============================================================
# database.py - 데이터베이스 연결 및 쿼리 처리 모듈
# SQLite DB와 연결하고, SQL 실행 결과를 반환합니다.
# ============================================================

import sqlite3
import pandas as pd
import os

# DB 파일 경로 설정
DB_PATH = "erp_data.db"

# ────────────────────────────────────────────────
# 테이블 한글 이름 매핑 (UI 표시용)
# ────────────────────────────────────────────────
TABLE_NAMES_KR = {
    "production_records":   "📦 생산 실적",
    "material_inventory":   "🧱 원자재 재고",
    "supplier_delivery":    "🚚 협력사 납품",
    "sales_orders":         "📋 수주 관리",
    "employees":            "👤 직원 정보",
    "product_cost":         "💰 제품 원가",
    "equipment_operation":  "⚙️ 설비 가동률",
}

# ────────────────────────────────────────────────
# 테이블별 스키마 설명 (AI가 SQL을 생성할 때 참고)
# ────────────────────────────────────────────────
TABLE_SCHEMAS = """
[테이블 스키마 정보]

1. production_records (생산 실적)
   - id: INTEGER PRIMARY KEY
   - product_code: TEXT (제품코드: MU-A100=냉장고, MU-B200=세탁기, MU-C300=에어컨, MU-D400=건조기)
   - product_name: TEXT (제품명)
   - production_date: DATE (생산일자, YYYY-MM-DD)
   - quantity: INTEGER (생산수량)
   - defect_count: INTEGER (불량수량)
   - line_id: TEXT (라인ID: LINE-01~LINE-04)
   - worker_id: TEXT (작업자ID)
   - shift: TEXT (교대: 주간/야간)

2. material_inventory (원자재 재고)
   - id: INTEGER PRIMARY KEY
   - material_code: TEXT (자재코드)
   - material_name: TEXT (자재명)
   - category: TEXT (분류: 금속/전자부품/고무/화학)
   - current_stock: INTEGER (현재재고)
   - min_stock: INTEGER (최소재고기준)
   - unit: TEXT (단위)
   - unit_price: REAL (단가)
   - supplier_name: TEXT (공급업체명)
   - last_updated: DATE (최종업데이트일)

3. supplier_delivery (협력사 납품)
   - id: INTEGER PRIMARY KEY
   - supplier_name: TEXT (협력사명: 한국철강/삼성전기/LG이노텍/금강고무/한화케미칼)
   - material_code: TEXT (자재코드)
   - order_date: DATE (발주일)
   - expected_date: DATE (납기예정일)
   - actual_date: DATE (실제납품일, NULL이면 미납품)
   - quantity: INTEGER (납품수량)
   - status: TEXT (상태: 완료/진행중/지연)
   - delay_days: INTEGER (지연일수)

4. sales_orders (수주 관리)
   - id: INTEGER PRIMARY KEY
   - order_number: TEXT (수주번호)
   - customer_name: TEXT (고객사명: 삼성전자/LG전자/대우전자/위니아)
   - product_code: TEXT (제품코드)
   - product_name: TEXT (제품명)
   - order_date: DATE (수주일)
   - delivery_date: DATE (납기일)
   - quantity: INTEGER (수주수량)
   - unit_price: REAL (단가)
   - total_amount: REAL (총금액)
   - status: TEXT (상태: 진행중/완료/취소)

5. employees (직원 정보)
   - id: INTEGER PRIMARY KEY
   - employee_id: TEXT (직원ID)
   - name: TEXT (이름)
   - department: TEXT (부서: 생산/품질/기획/영업/구매)
   - position: TEXT (직급)
   - hire_date: DATE (입사일)
   - line_id: TEXT (담당라인)
   - phone: TEXT (연락처)

6. product_cost (제품 원가)
   - id: INTEGER PRIMARY KEY
   - product_code: TEXT (제품코드)
   - product_name: TEXT (제품명)
   - material_cost: REAL (재료비)
   - labor_cost: REAL (인건비)
   - overhead_cost: REAL (제조간접비)
   - total_cost: REAL (총원가)
   - selling_price: REAL (판매가)
   - profit_margin: REAL (이익률%)
   - cost_date: DATE (원가기준일)

7. equipment_operation (설비 가동률)
   - id: INTEGER PRIMARY KEY
   - equipment_id: TEXT (설비ID: EQ-LINE-01~EQ-LINE-04)
   - line_id: TEXT (라인ID)
   - operation_date: DATE (가동일자)
   - planned_hours: REAL (계획가동시간)
   - actual_hours: REAL (실제가동시간)
   - operation_rate: REAL (가동률%)
   - downtime_reason: TEXT (비가동사유)
   - maintenance_flag: INTEGER (정비여부: 0/1)
"""


def get_connection():
    """
    SQLite 데이터베이스 연결 객체를 반환합니다.
    DB 파일이 없으면 자동 생성됩니다.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # 딕셔너리 형태로 결과 반환
    return conn


def execute_query(sql: str) -> pd.DataFrame:
    """
    SQL 쿼리를 실행하고 결과를 pandas DataFrame으로 반환합니다.
    
    Args:
        sql: 실행할 SQL 쿼리 문자열
    
    Returns:
        결과 DataFrame (오류 시 빈 DataFrame)
    """
    try:
        conn = get_connection()
        df = pd.read_sql_query(sql, conn)
        conn.close()
        return df
    except Exception as e:
        raise Exception(f"SQL 실행 오류: {str(e)}\n실행된 SQL: {sql}")


def get_table_data(table_name: str, limit: int = 100) -> pd.DataFrame:
    """
    특정 테이블의 데이터를 전체 조회합니다.
    
    Args:
        table_name: 조회할 테이블명
        limit: 최대 조회 행 수 (기본 100)
    
    Returns:
        결과 DataFrame
    """
    # 테이블명 화이트리스트 검증 (SQL 인젝션 방지)
    allowed_tables = list(TABLE_NAMES_KR.keys())
    if table_name not in allowed_tables:
        raise ValueError(f"허용되지 않은 테이블명: {table_name}")
    
    sql = f"SELECT * FROM {table_name} LIMIT {limit}"
    return execute_query(sql)


def get_table_list() -> list:
    """
    DB에 존재하는 테이블 목록을 반환합니다.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tables
    except Exception as e:
        return []


def check_db_exists() -> bool:
    """
    DB 파일과 테이블이 존재하는지 확인합니다.
    """
    if not os.path.exists(DB_PATH):
        return False
    tables = get_table_list()
    return len(tables) >= 7
