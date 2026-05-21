#src/graph/state.py

from typing import TypedDict, List, Annotated
import operator

class AgentState(TypedDict):
    # 사용자의 기본 입력 정보
    user_info: dict  # {target_income: 200, invest_style: "공격형"}
    
    # 각 에이전트의 결과물 (JSON 문자열로 저장)
    market_analysis: str      # 시장 분석 결과
    tax_strategy: str         # 절세 전략
    portfolio_proposal: dict  # 최종 자산 배분안
    
    # 워크플로우 관리
    planner_feedback: str     # 검수 의견
    iteration_count: int      # 반복 횟수
    is_approved: bool         # 승인 여부
    
    # 대화 기록 (필요 시)
    messages: Annotated[List[str], operator.add]