from pydantic import BaseModel


class User(BaseModel):

    name: str
    email: str
    password: str


class LoginUser(BaseModel):

    email: str
    password: str


class UserProfile(BaseModel):

    age: int
    monthly_income: float
    monthly_expense: float
    investment_amount: float
    investment_type: str
    risk_level: str
    investment_goal: str
    investment_period: int


class SIPCalculator(BaseModel):

    monthly_investment: float
    annual_return: float
    investment_years: int


class RecommendationRequest(BaseModel):

    age: int
    monthly_income: float
    investment_amount: float
    risk_level: str
    investment_goal: str
    investment_period: int
    investment_type: str


class Portfolio(BaseModel):
    fund_name: str
    fund_type: str
    investment_type: str
    amount: float
    duration: int
    purchase_nav: float