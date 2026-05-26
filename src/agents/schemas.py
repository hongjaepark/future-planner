#src/agents/schemas.py

from pydantic import BaseModel, Field
from typing import List, Optional 

# 1. 개별 ETF 정보를 담는 구조 정의
class ETFItem(BaseModel):
    ticker: str = Field(description="ETF 티커 (예: SCHD)")
    weight: int = Field(description="포트폴리오 내 비중 (%)", default=25)
    
class MarketAnalysis(BaseModel):
    market_view: str = Field(description="현재 시장 상황에 대한 요약 의견")
    expected_yield: float = Field(description="포트폴리오 예상 연 수익률 (%)")
    analysis_report: str = Field(description="시장 분석 요약 리포트")
    etf_list: List[ETFItem] = Field(default_factory=list, description="추천 ETF 종목 및 비중 리스트")

class TaxStrategy(BaseModel):
    account_types: List[str] = Field(default_factory=list, description="추천하는 계좌 유형 (ISA, IRP, 연금저축 등)")
    tax_benefit_summary: str = Field(description="절세 혜택 및 세금 절감 효과 요약")
    net_income_estimate: int = Field(description="세후 월 예상 실수령액 (원 단위)")