# future-planner/streamlit_app.py

import streamlit as st
import sys
import os
import uuid
import json
import pandas as pd
import plotly.express as px
from datetime import datetime

# 1. 시스템 경로 설정
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

# 2. 관련 모듈 및 에이전트 스키마 로드
from src.graph.workflow import app as planner_app
from src.agents.schemas import MarketAnalysis, TaxStrategy
from src.utils.retriever import create_vector_db

# --- UI 설정 ---
st.set_page_config(page_title="Future Planner: 스마트 은퇴 설계", layout="wide")

# 세션 상태 초기화 (사이드바 및 히스토리 관리)
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "analysis_history" not in st.session_state:
    st.session_state.analysis_history = []

def render_charts(market_res):
    """분석 결과를 바탕으로 Plotly 차트 렌더링"""
    st.markdown("---")
    st.subheader("📊 데이터 기반 자산 분석 리포트")
    
    col1, col2 = st.columns(2)
    with col1:
        etf_data = [item if isinstance(item, dict) else item.model_dump() for item in market_res.etf_list]
        df_pie = pd.DataFrame(etf_data)
        fig_pie = px.pie(
            df_pie, values='weight', names='ticker', 
            title="🎯 추천 포트폴리오 자산 배분",
            hole=0.4, color_discrete_sequence=px.colors.sequential.Tealgrn
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    with col2:
        expected_yield = market_res.expected_yield / 100
        years = list(range(0, 21))
        base_asset = 500000000 
        values = [base_asset * (1 + expected_yield)**y for y in years]
        df_line = pd.DataFrame({"연도": years, "예상자산": values})
        fig_line = px.line(
            df_line, x="연도", y="예상자산",
            title="📈 향후 20년 자산 성장 시나리오", markers=True
        )
        fig_line.update_traces(line_color='#2E7D32', line_width=3)
        fig_line.update_layout(yaxis_tickformat=",.0f")
        st.plotly_chart(fig_line, use_container_width=True)

# --- 사이드바: 설정 및 히스토리 ---
with st.sidebar:
    st.header("👤 은퇴 설계 설정")
    target_income = st.number_input("목표 월 소득 (만원)", min_value=100, max_value=2000, value=200, step=10)
    invest_style = st.selectbox("투자 성향", ["안정형", "안정추구형", "위험중립형", "적극투자형", "공격투자형"])
    
    st.markdown("---")
    
    # [히스토리 UI 반영]
    st.header("📜 최근 분석 히스토리")
    if not st.session_state.analysis_history:
        st.caption("아직 수행된 분석 기록이 없습니다.")
    else:
        for i, hist in enumerate(reversed(st.session_state.analysis_history)):
            with st.expander(f"분석 #{len(st.session_state.analysis_history)-i} ({hist['time']})"):
                st.write(f"**목표:** {hist['target']}만 원")
                st.write(f"**성향:** {hist['style']}")

    st.markdown("---")
    st.header("📂 자료 업로드 (RAG)")
    uploaded_file = st.file_uploader("최신 세법/금융 가이드(PDF)", type="pdf")
    
    if uploaded_file:
        data_dir = os.path.join(current_dir, "data")
        if not os.path.exists(data_dir): os.makedirs(data_dir)
        file_path = os.path.join(data_dir, uploaded_file.name)
        with open(file_path, "wb") as f: f.write(uploaded_file.getbuffer())
        st.success("파일 업로드 완료")
        
        if st.button("🔄 지식 베이스 업데이트"):
            with st.spinner("학습 중..."):
                create_vector_db()
                st.toast("업데이트 성공!", icon="✅")

# --- 메인 화면 ---
st.title("💰 Future Planner: 스마트 은퇴 설계")

if st.button("🚀 분석 시작", use_container_width=True):
    initial_state = {
        "user_info": {"target_income": target_income, "invest_style": invest_style},
        "iteration_count": 0, "messages": []
    }
    # [Thread ID 연결 반영]
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    with st.spinner("전문가들이 협업하여 최적의 전략을 수립 중입니다..."):
        try:
            final_state = planner_app.invoke(initial_state, config=config)
            
            market_res = MarketAnalysis.model_validate_json(final_state['market_analysis'])
            tax_res = TaxStrategy.model_validate_json(final_state['tax_strategy'])
            
            # [히스토리 저장 반영]
            st.session_state.analysis_history.append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "target": target_income,
                "style": invest_style
            })

            st.success("✅ 모든 분석이 완료되었습니다!")

            # 1. 플래너의 최종 검토 의견 (상단 배치로 대화 흐름 강조)
            with st.chat_message("assistant"):
                st.markdown("### 🧐 수석 플래너의 최종 검토 의견")
                st.write(final_state.get("planner_feedback", "분석이 성공적으로 완료되었습니다."))

            # 2. 시각화 리포트
            render_charts(market_res)

            # 3. 상세 리포트 섹션
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"#### 💰 시장 분석 및 종목 추천")
                st.write(f"**예상 연 수익률:** {market_res.expected_yield}%")
                st.write(f"**포트폴리오 전략:** {market_res.analysis_report}")
                st.info(f"**💡 시장 전망:** {market_res.market_view}") 

            with col_b:
                st.markdown("#### 📜 절세 및 계좌 전략")
                st.write(f"**추천 계좌:** {', '.join(tax_res.account_types)}")
                st.metric("세후 예상 월 소득", f"{tax_res.net_income_estimate:,} 원")
                st.write(f"**절세 혜택:** {tax_res.tax_benefit_summary}")

        except Exception as e:
            st.error(f"분석 중 오류 발생: {str(e)}")
else:
    st.info("왼쪽 사이드바에서 조건을 설정한 후 분석 시작 버튼을 눌러주세요.")