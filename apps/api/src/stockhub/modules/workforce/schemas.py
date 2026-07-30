import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


class EmployeeCreate(BaseModel):
    branch_id: uuid.UUID
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=200)
    employee_number: str = Field(min_length=2, max_length=40)
    job_title: str = Field(min_length=2, max_length=120)
    hired_on: date
    temporary_password: str = Field(min_length=12, max_length=128)
    employee_code: str = Field(min_length=12, max_length=128)


class EmployeeResponse(BaseModel):
    profile_id: uuid.UUID
    user_id: uuid.UUID
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    email: str
    display_name: str
    employee_number: str
    job_title: str
    status: str
    hired_on: date
    annual_salary: Decimal


class EmployeeUpdate(BaseModel):
    branch_id: uuid.UUID | None = None
    display_name: str | None = Field(default=None, min_length=2, max_length=200)
    job_title: str | None = Field(default=None, min_length=2, max_length=120)
    status: Literal["active", "suspended", "archived"] | None = None
    annual_salary: Decimal | None = Field(
        default=None, ge=0, max_digits=19, decimal_places=4
    )


class TargetUpsert(BaseModel):
    user_id: uuid.UUID
    period_start: date
    period_end: date
    revenue_target: Decimal = Field(ge=0, max_digits=19, decimal_places=4)
    units_target: Decimal = Field(ge=0, max_digits=20, decimal_places=6)
    transactions_target: int = Field(ge=0, le=1_000_000)

    @model_validator(mode="after")
    def validate_period(self) -> "TargetUpsert":
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        return self


class TargetResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    branch_id: uuid.UUID
    period_start: date
    period_end: date
    revenue_target: Decimal
    units_target: Decimal
    transactions_target: int


class PerformanceMetric(BaseModel):
    rank: int
    user_id: uuid.UUID
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    display_name: str
    email: str
    employee_number: str
    job_title: str
    revenue: Decimal
    transactions: int
    units: Decimal
    revenue_target: Decimal
    units_target: Decimal
    transactions_target: int
    revenue_attainment: Decimal
    units_attainment: Decimal
    transactions_attainment: Decimal
    overall_attainment: Decimal


class PerformanceResponse(BaseModel):
    period_start: date
    period_end: date
    employees: list[PerformanceMetric]
    total_revenue: Decimal
    total_transactions: int
    total_units: Decimal


class CopilotRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    period_start: date
    period_end: date
    branch_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    language: Literal["en", "hi", "te"] = "en"
    history: list["CopilotTurn"] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_period(self) -> "CopilotRequest":
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        return self


class CopilotTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class CopilotEvidence(BaseModel):
    label: str
    value: str


class CopilotResponse(BaseModel):
    conversation_id: uuid.UUID
    answer: str
    evidence: list[CopilotEvidence]
    period_start: date
    period_end: date
    scope: str
    deterministic: bool = True
    provider: str = "verified-analytics"
    branch_count: int = 0
    workflow: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class AssistantMessageResponse(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    evidence: list[CopilotEvidence]
    provider: str | None
    created_at: datetime


class ConversationSummary(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID | None
    title: str
    last_message_at: datetime
    created_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[AssistantMessageResponse]


class TranscriptionResponse(BaseModel):
    text: str
    provider: str
