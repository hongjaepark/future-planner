# src/utils/finance.py

def calculate_retirement_income(expected_yield, base_asset=500000000):
    """
    [금융 규칙 엔진] 
    1. 배당 소득세(15.4%) 반영 세후 월 소득 계산
    2. 건강보험료 및 종합소득세 임계치 체크
    """
    # 세전 연 소득
    annual_income = base_asset * (expected_yield / 100)
    
    # 1. 일반 계좌 시뮬레이션 (세전 -> 세후 15.4% 공제)
    tax_rate = 0.154
    net_annual_income = annual_income * (1 - tax_rate)
    net_monthly_income = net_annual_income / 12
    
    # 2. 금융소득종합과세 체크 (2천만원 초과 여부)
    is_tax_heavy = annual_income > 20000000
    
    return {
        "net_monthly_income": int(net_monthly_income),
        "is_tax_heavy": is_tax_heavy,
        "tax_amount": int(annual_income * tax_rate)
    }

def verify_portfolio_risk(invest_style, expected_yield):
    """
    [도메인 특화 로직] 투자 성향 대비 수익률 적합성 검증
    """
    risk_map = {
        "안정형": 4,
        "안정추구형": 6,
        "위험중립형": 10,
        "적극투자형": 15,
        "공격투자형": 25
    }
    max_yield = risk_map.get(invest_style, 5)
    
    # 목표 수익률이 성향 대비 너무 높으면 경고
    is_appropriate = expected_yield <= max_yield
    return is_appropriate, max_yield