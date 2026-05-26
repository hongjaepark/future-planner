# src/agents/experts.py 

import os
import json
from dotenv import load_dotenv

# [1] 환경 변수 및 경로 설정
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../"))
env_path = os.path.join(project_root, ".env")
load_dotenv(env_path)

# LangChain 및 LangGraph 관련 라이브러리
from langchain.tools import tool
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

# 경로 문제 해결 및 스키마/프롬프트 로드
from src.agents.schemas import MarketAnalysis, TaxStrategy
from src.agents.prompts import MARKET_ANALYZER_PROMPT, TAX_EXPERT_PROMPT, PLANNER_PROMPT
from src.utils.finance import calculate_retirement_income, verify_portfolio_risk
from src.utils.retriever import get_retriever

# [2] 모델 초기화
model = AzureChatOpenAI(
    azure_deployment=os.getenv("AOAI_DEPLOY_GPT4O"),
    azure_endpoint=os.getenv("AOAI_ENDPOINT"),
    api_key=os.getenv("AOAI_API_KEY"),
    openai_api_version=os.getenv("AOAI_API_VERSION", "2024-02-15-preview"),
    temperature=0.2
)

# [3] RAG 검색 도구 정의
@tool
def search_retirement_knowledge(query: str) -> str:
    """
    최신 세법, 절세 계좌(ISA, IRP), 은퇴 설계 지식 베이스를 검색합니다.
    """
    retriever = get_retriever()
    if retriever is None:
        return "지식 베이스 사용 불가"

    docs = retriever.invoke(query)
    results = [f"[{os.path.basename(d.metadata.get('source', '금융가이드'))}] {d.page_content}" for d in docs]
    return "\n\n".join(results)

# [4] 에이전트 노드 정의

def market_analyzer(state):
    user_info = state.get('user_info', {})
    feedback = state.get('planner_feedback', '')

    prompt_text = MARKET_ANALYZER_PROMPT.format(
        invest_style=user_info.get('invest_style', '안정형'),
        target_income=user_info.get('target_income', 200)
    )
    if feedback:
        prompt_text += f"\n\n[수정 사항]: {feedback}"

    structured_llm = model.with_structured_output(MarketAnalysis, method="function_calling")
    result = structured_llm.invoke(prompt_text)
    return {"market_analysis": result.model_dump_json()}

def tax_expert(state):
    """
    [자율적 Tool Orchestration]
    직접 도구를 실행하지 않고, LangGraph ToolNode가 처리할 수 있도록 메시지 형태를 반환합니다.
    """
    # 1. 도구 바인딩
    tools = [search_retirement_knowledge]
    model_with_tools = model.bind_tools(tools)

    market_analysis_raw = state.get('market_analysis', '{}')
    
    # 2. 메시지 구성 (기존 메시지가 있다면 유지)
    messages = state.get("messages", [])
    if not messages:
        system_prompt = f"""당신은 세무 전문가입니다. 시장 분석 결과를 바탕으로 절세 전략을 수립하세요.
필요하다면 'search_retirement_knowledge' 도구를 호출하여 지식을 검색할 수 있습니다.
최종 답변은 반드시 한국어로 작성하세요.

시장 분석 데이터: {market_analysis_raw}"""
        messages = [SystemMessage(content=system_prompt)]

    # 3. 모델 호출 (여기서 모델이 도구를 쓸지 말지 결정)
    response = model_with_tools.invoke(messages)
    
    # 4. 'messages' 키로 반환해야 ToolNode 및 tools_condition이 인식함
    return {"messages": [response]}


def tax_finalizer(state):
    """
    [도메인 로직 강화 및 중복 제거 완료]
    도구 실행 결과(messages)를 취합하고, LLM의 한계를 보완하기 위해
    금융 특화 규칙 엔진을 가동하여 결괏값을 강제 주입 후 최종 JSON으로 변환합니다.
    """
    # 1. 앞선 시장 분석 결과에서 수익률(expected_yield) 추출
    market_data = json.loads(state.get('market_analysis', '{}'))
    expected_yield = market_data.get('expected_yield', 5.0)
    user_info = state.get('user_info', {})
    invest_style = user_info.get('invest_style', '안정형')

    # 2. [금융 규칙 엔진 가동] 파이썬 코드로 정확한 수식 계산 (가드레일 역할)
    finance_results = calculate_retirement_income(expected_yield)
    is_ok, limit = verify_portfolio_risk(invest_style, expected_yield)

    # 3. 규칙 엔진의 정밀 검증 결과를 결합한 프롬프트 작성
    prompt = TAX_EXPERT_PROMPT.format(
        context="앞서 검색된 지식 베이스 내용 참조",
        portfolio_data=state.get('market_analysis', '{}')
    )
    
    verification_guide = f"""\n\n당신은 금융 검증 전문가입니다. 
앞서 수집된 세무 지식과 함께, 아래의 '금융 규칙 엔진 검증 결과'를 바탕으로 최종 절세 전략서(TaxStrategy)를 작성하세요.

[금융 규칙 엔진 검증 결과]
- 규칙 엔진 계산 세후 실제 월 소득: {finance_results['net_monthly_income']:,}원
- 종합소득세 주의 필요 (2천만원 초과 여부): {"예" if finance_results['is_tax_heavy'] else "아니오"}
- 투자 성향 적합성 검증: {"적합" if is_ok else f"주의 (목표 수익률이 {invest_style} 제한선인 {limit}%를 초과함)"}

위 검증 데이터를 절대적으로 반영하여 리포트 요약과 가이드를 완성하세요."""

    # 4. 구조화된 출력을 보장하는 LLM 호출
    structured_llm = model.with_structured_output(TaxStrategy, method="function_calling")
    response = structured_llm.invoke(state["messages"] + [HumanMessage(content=prompt + verification_guide)])
    
    # 5. [할루시네이션 방지] LLM 응답을 딕셔너리로 변환 후 규칙 엔진의 수치를 강제 주입
    response_dict = response.model_dump() if hasattr(response, 'model_dump') else response.dict()
    response_dict['net_income_estimate'] = finance_results['net_monthly_income']
    
    # 투자 위험 부적합 시 경고 메시지 추가 레이어 구현
    if not is_ok:
        response_dict['tax_benefit_summary'] = f"[⚠️투자성향 대비 고위험 경고] {response_dict.get('tax_benefit_summary', '')}"

    print(f"[*] 금융 규칙 엔진 최종 검증 완료 -> 세후 소득: {finance_results['net_monthly_income']:,}원 (성향 적합: {is_ok})")
    
    return {"tax_strategy": json.dumps(response_dict, ensure_ascii=False)}


def planner_inspector(state):
    prompt = PLANNER_PROMPT.format(
        market_analysis=state.get('market_analysis', ''),
        tax_strategy=state.get('tax_strategy', '')
    )
    response = model.invoke(prompt)
    return {
        "planner_feedback": response.content,
        "iteration_count": state.get('iteration_count', 0) + 1
    }