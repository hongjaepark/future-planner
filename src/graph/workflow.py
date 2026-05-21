# src/graph/workflow.py

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver 
from langgraph.prebuilt import ToolNode, tools_condition # [핵심] 추가된 라이브러리

from src.graph.state import AgentState
from src.agents.experts import (
    market_analyzer, 
    tax_expert, 
    tax_finalizer,        # [추가] 최종 결과 정리 노드
    planner_inspector, 
    search_retirement_knowledge # [추가] 도구 객체
)

# --- [1] 플래너 조건부 로직 (기존 유지) ---
def should_continue(state: AgentState):
    feedback = state.get("planner_feedback", "")
    iterations = state.get("iteration_count", 0)
    
    if "REVISE" in str(feedback).upper() and iterations < 2:
        print(f"\n[!] 피드백 발생: 재분석 루프 가동 (현재 횟수: {iterations})")
        return "continue"
    return "end"

def create_future_planner_graph():
    # 1. 그래프 초기화
    workflow = StateGraph(AgentState)

    # 2. 노드(Node) 등록
    workflow.add_node("market_analyzer", market_analyzer)
    workflow.add_node("tax_expert", tax_expert)
    
    # [평가포인트 반영] 에이전틱한 도구 실행을 전담하는 ToolNode 추가
    # tax_expert가 'search_retirement_knowledge'를 호출하면 이 노드가 실제 실행을 담당합니다.
    workflow.add_node("tools", ToolNode([search_retirement_knowledge]))
    
    # [추가] 도구 실행 결과들을 모아 최종 JSON(Pydantic)으로 변환하는 노드
    workflow.add_node("tax_finalizer", tax_finalizer)
    
    workflow.add_node("planner_inspector", planner_inspector)

    # 3. 엣지(Edge) 및 자율적 흐름 설계
    workflow.set_entry_point("market_analyzer")
    workflow.add_edge("market_analyzer", "tax_expert")

    # [핵심 반영] 1단계 자율 루프: Tax Expert와 ToolNode 사이의 Orchestration
    # 도구 호출이 있으면 "tools"로, 없으면 "tax_finalizer"로 자동 분기합니다.
    workflow.add_conditional_edges(
        "tax_expert",
        tools_condition, # LangGraph 제공 표준 도구 조건 함수
        {
            "tools": "tools",          # 도구 호출 발생 시
            "__end__": "tax_finalizer" # 도구 호출이 완료되었거나 없을 시
        }
    )

    # 도구 실행 후에는 다시 tax_expert로 돌아가 결과를 확인하게 합니다. (ReAct 루프)
    workflow.add_edge("tools", "tax_expert")
    
    # 세무 전략이 최종 확정되면 플래너 검수로 이동
    workflow.add_edge("tax_finalizer", "planner_inspector")

    # 4. 2단계 조건부 엣지: 플래너의 재분석 루프 (기존 유지)
    workflow.add_conditional_edges(
        "planner_inspector",
        should_continue,
        {
            "continue": "market_analyzer",
            "end": END
        }
    )

    # 5. 체크포인터 설정 및 컴파일
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)

# 글로벌 앱 객체 생성
app = create_future_planner_graph()