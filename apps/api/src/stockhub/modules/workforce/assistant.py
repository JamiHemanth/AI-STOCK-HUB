import asyncio
import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal, TypedDict, cast

import httpx
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import get_settings
from stockhub.core.errors import AppError
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.reporting.schemas import BranchDetailReport
from stockhub.modules.reporting.service import branch_detail_report, branch_sales_report
from stockhub.modules.workforce.models import AssistantConversation, AssistantMessage
from stockhub.modules.workforce.schemas import (
    AssistantMessageResponse,
    ConversationDetail,
    ConversationSummary,
    CopilotEvidence,
    CopilotRequest,
    CopilotResponse,
    PerformanceMetric,
)

ZERO = Decimal("0")
PERCENT = Decimal("0.01")


class CopilotGraphState(TypedDict, total=False):
    details: list[BranchDetailReport]
    scope: str
    verified_answer: str
    evidence: list[CopilotEvidence]
    model_answer: tuple[str, str] | None
    answer: str
    provider: str
    deterministic: bool
    workflow: list[str]


class EmployeeCopilotGraphState(TypedDict, total=False):
    metric: PerformanceMetric | None
    answer: str
    evidence: list[CopilotEvidence]
    scope: str
    workflow: list[str]


class ManagerCopilotGraphState(TypedDict, total=False):
    metrics: list[PerformanceMetric]
    answer: str
    evidence: list[CopilotEvidence]
    scope: str
    workflow: list[str]


LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
}


def _percentage(numerator: Decimal, denominator: Decimal) -> Decimal:
    if denominator <= 0:
        return ZERO
    return (numerator * Decimal("100") / denominator).quantize(
        PERCENT, rounding=ROUND_HALF_UP
    )


def _money(value: Decimal) -> str:
    return f"₹{value:,.2f}"


def _matches(question: str, value: str) -> bool:
    candidate = value.casefold()
    if candidate in question:
        return True
    return any(
        token in question
        for token in candidate.replace("-", " ").split()
        if len(token) >= 4
    )


def _summary_evidence(detail: BranchDetailReport) -> list[CopilotEvidence]:
    return [
        CopilotEvidence(label="Branch", value=detail.branch_name),
        CopilotEvidence(label="Revenue", value=_money(detail.revenue)),
        CopilotEvidence(label="Gross profit", value=_money(detail.gross_profit)),
        CopilotEvidence(label="Gross margin", value=f"{detail.gross_margin}%"),
    ]


def _verified_answer(
    question: str, details: list[BranchDetailReport]
) -> tuple[str, list[CopilotEvidence]]:
    normalized = question.casefold()
    products = [product for detail in details for product in detail.products]
    employees = [employee for detail in details for employee in detail.employees]
    inventory = [item for detail in details for item in detail.inventory]
    product = next(
        (
            item
            for item in products
            if _matches(normalized, item.sku) or _matches(normalized, item.product_name)
        ),
        None,
    )
    employee = next(
        (
            item
            for item in employees
            if _matches(normalized, item.display_name)
            or _matches(normalized, item.employee_number)
        ),
        None,
    )
    if product is not None:
        stock = sum(
            (
                item.available
                for item in inventory
                if item.product_id == product.product_id
            ),
            ZERO,
        )
        return (
            f"{product.product_name} generated {_money(product.revenue)} revenue from "
            f"{product.units:,.0f} units. Gross profit was "
            f"{_money(product.gross_profit)} at a {product.gross_margin}% margin. "
            f"Current available stock is {stock:,.0f} units.",
            [
                CopilotEvidence(label="Product", value=product.product_name),
                CopilotEvidence(label="Revenue", value=_money(product.revenue)),
                CopilotEvidence(label="Gross profit", value=_money(product.gross_profit)),
                CopilotEvidence(label="Margin", value=f"{product.gross_margin}%"),
                CopilotEvidence(label="Available stock", value=f"{stock:,.0f}"),
            ],
        )
    if employee is not None:
        return (
            f"{employee.display_name} completed {employee.transactions} sales worth "
            f"{_money(employee.revenue)}, producing {_money(employee.gross_profit)} "
            f"gross profit at a {employee.gross_margin}% margin. Revenue-target "
            f"attainment is {employee.target_attainment}%.",
            [
                CopilotEvidence(label="Employee", value=employee.display_name),
                CopilotEvidence(label="Rank", value=f"#{employee.rank}"),
                CopilotEvidence(label="Revenue", value=_money(employee.revenue)),
                CopilotEvidence(label="Gross profit", value=_money(employee.gross_profit)),
                CopilotEvidence(
                    label="Target attainment", value=f"{employee.target_attainment}%"
                ),
            ],
        )
    if any(word in normalized for word in ("low stock", "stockout", "inventory", "reorder")):
        lowest = sorted(inventory, key=lambda item: (item.available, item.stock_value))[:5]
        names = ", ".join(
            f"{item.product_name} ({item.available:,.0f})" for item in lowest
        )
        inventory_value = sum((detail.inventory_value for detail in details), ZERO)
        return (
            f"Lowest available inventory: {names}. Total inventory value is "
            f"{_money(inventory_value)}. Review sales velocity before reordering.",
            [
                CopilotEvidence(label="Inventory value", value=_money(inventory_value)),
                CopilotEvidence(
                    label="Available units",
                    value=f"{sum((item.available for item in inventory), ZERO):,.0f}",
                ),
            ],
        )
    if any(word in normalized for word in ("best employee", "top employee", "performer")):
        top = max(
            employees,
            key=lambda item: (item.target_attainment, item.gross_profit, item.revenue),
            default=None,
        )
        if top is not None:
            return (
                f"{top.display_name} is the strongest performer: "
                f"{_money(top.revenue)} revenue, {_money(top.gross_profit)} gross "
                f"profit, and {top.target_attainment}% target attainment.",
                [
                    CopilotEvidence(label="Employee", value=top.display_name),
                    CopilotEvidence(label="Revenue", value=_money(top.revenue)),
                    CopilotEvidence(label="Profit", value=_money(top.gross_profit)),
                    CopilotEvidence(
                        label="Target attainment", value=f"{top.target_attainment}%"
                    ),
                ],
            )
    if any(word in normalized for word in ("compare", "best branch", "top branch")):
        key = (
            (lambda detail: detail.gross_margin)
            if "margin" in normalized
            else (
                (lambda detail: detail.gross_profit)
                if "profit" in normalized
                else (lambda detail: detail.revenue)
            )
        )
        ranking = sorted(details, key=key, reverse=True)
        comparison = "; ".join(
            f"{detail.branch_name}: {_money(detail.revenue)} revenue, "
            f"{_money(detail.gross_profit)} profit, {detail.gross_margin}% margin"
            for detail in ranking
        )
        return f"Branch comparison — {comparison}.", _summary_evidence(ranking[0])
    if any(word in normalized for word in ("profit", "margin", "cost", "cogs")):
        net_sales = sum((detail.net_sales for detail in details), ZERO)
        cost = sum((detail.cost_of_goods for detail in details), ZERO)
        profit = net_sales - cost
        margin = _percentage(profit, net_sales)
        top_product = max(products, key=lambda item: item.gross_profit, default=None)
        low_margin = min(products, key=lambda item: item.gross_margin, default=None)
        answer = (
            f"Gross profit is {_money(profit)} on {_money(net_sales)} net sales, "
            f"a {margin}% gross margin."
        )
        if top_product:
            answer += (
                f" {top_product.product_name} contributes the most product profit at "
                f"{_money(top_product.gross_profit)}."
            )
        if low_margin:
            answer += (
                f" {low_margin.product_name} has the lowest sold-product margin at "
                f"{low_margin.gross_margin}%."
            )
        return answer, [
            CopilotEvidence(label="Net sales", value=_money(net_sales)),
            CopilotEvidence(label="Cost of goods", value=_money(cost)),
            CopilotEvidence(label="Gross profit", value=_money(profit)),
            CopilotEvidence(label="Gross margin", value=f"{margin}%"),
        ]
    if any(word in normalized for word in ("recommend", "plan", "improve", "action")):
        top_product = max(products, key=lambda item: item.gross_profit, default=None)
        low_margin = min(products, key=lambda item: item.gross_margin, default=None)
        low_stock = min(inventory, key=lambda item: item.available, default=None)
        actions: list[str] = []
        if top_product:
            actions.append(
                f"protect availability of {top_product.product_name}, the top profit contributor"
            )
        if low_margin:
            actions.append(
                f"review price or acquisition cost for {low_margin.product_name} "
                f"({low_margin.gross_margin}% margin)"
            )
        if low_stock:
            actions.append(
                f"check reorder need for {low_stock.product_name} "
                f"({low_stock.available:,.0f} available)"
            )
        return "Recommended priorities: " + "; ".join(actions) + ".", _summary_evidence(
            details[0]
        )
    revenue = sum((detail.revenue for detail in details), ZERO)
    profit = sum((detail.gross_profit for detail in details), ZERO)
    net_sales = sum((detail.net_sales for detail in details), ZERO)
    transactions = sum(detail.completed_sales for detail in details)
    units = sum((detail.units for detail in details), ZERO)
    margin = _percentage(profit, net_sales)
    return (
        f"This scope generated {_money(revenue)} from {transactions} completed sales "
        f"and {units:,.0f} units. Gross profit is {_money(profit)} at a {margin}% "
        "margin. Ask about any product, employee, inventory risk, branch comparison, "
        "profit, or improvement plan.",
        [
            CopilotEvidence(label="Revenue", value=_money(revenue)),
            CopilotEvidence(label="Gross profit", value=_money(profit)),
            CopilotEvidence(label="Gross margin", value=f"{margin}%"),
            CopilotEvidence(label="Completed sales", value=str(transactions)),
        ],
    )


def _response_text(response: dict[str, object]) -> str | None:
    output = response.get("output")
    if not isinstance(output, list):
        return None
    for item in output:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        content_items = item.get("content")
        if not isinstance(content_items, list):
            continue
        for content in content_items:
            if (
                isinstance(content, dict)
                and content.get("type") == "output_text"
                and isinstance(content.get("text"), str)
            ):
                return str(content["text"]).strip()
    return None


async def _openai_answer(
    *,
    principal: Principal,
    payload: CopilotRequest,
    details: list[BranchDetailReport],
) -> tuple[str, str] | None:
    settings = get_settings()
    if settings.openai_api_key is None:
        return None
    context = json.dumps(
        [detail.model_dump(mode="json") for detail in details],
        separators=(",", ":"),
    )
    history = "\n".join(
        f"{turn.role}: {turn.content}" for turn in payload.history[-6:]
    )
    instructions = (
        "You are StockHub's read-only business intelligence analyst. Answer only from "
        "the authorized JSON snapshot supplied by the server. Never invent a number or "
        "claim data outside it. Distinguish revenue including tax, net sales excluding "
        "tax, cost of goods, gross profit, and gross margin. State the conclusion first, "
        "cite exact supporting metrics, mention the selected period, and give a concise "
        "action when useful. If the snapshot cannot answer, say which data is unavailable. "
        f"Respond in {LANGUAGE_NAMES[payload.language]}."
    )
    prompt = (
        f"Period: {payload.period_start} to {payload.period_end}\n"
        f"Recent conversation:\n{history or '(none)'}\n"
        f"Question: {payload.question}\n"
        f"Authorized snapshot:\n{context}"
    )
    safety_identifier = hashlib.sha256(
        f"{principal.tenant_id}:{principal.user_id}".encode()
    ).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=settings.openai_timeout_seconds) as client:
            response = await client.post(
                "https://api.openai.com/v1/responses",
                headers={
                    "Authorization": (
                        f"Bearer {settings.openai_api_key.get_secret_value()}"
                    ),
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_model,
                    "instructions": instructions,
                    "input": prompt,
                    "store": False,
                    "reasoning": {"effort": "low"},
                    "text": {"verbosity": "medium"},
                    "safety_identifier": safety_identifier,
                },
            )
            response.raise_for_status()
            answer = _response_text(response.json())
            return (answer, "openai-responses") if answer else None
    except (httpx.HTTPError, TypeError, ValueError):
        return None


async def _ollama_answer(
    *,
    payload: CopilotRequest,
    details: list[BranchDetailReport],
) -> tuple[str, str] | None:
    settings = get_settings()
    normalized = payload.question.casefold()
    employee_question = any(
        word in normalized
        for word in ("employee", "staff", "performer", "target", "salesperson")
    )
    inventory_question = any(
        word in normalized
        for word in ("stock", "inventory", "reorder", "available", "warehouse")
    )
    product_question = any(
        word in normalized
        for word in ("product", "sku", "margin", "profit", "cost", "price")
    )
    include_all = not (employee_question or inventory_question or product_question)
    snapshot = [
        {
            "branch": {
                "name": detail.branch_name,
                "code": detail.branch_code,
                "period_start": str(detail.period_start),
                "period_end": str(detail.period_end),
                "revenue": str(detail.revenue),
                "net_sales": str(detail.net_sales),
                "tax": str(detail.tax),
                "cost_of_goods": str(detail.cost_of_goods),
                "gross_profit": str(detail.gross_profit),
                "gross_margin": str(detail.gross_margin),
                "completed_sales": detail.completed_sales,
                "units": str(detail.units),
                "inventory_value": str(detail.inventory_value),
            },
            "products": [
                {
                    "sku": item.sku,
                    "name": item.product_name,
                    "units": str(item.units),
                    "revenue": str(item.revenue),
                    "gross_profit": str(item.gross_profit),
                    "gross_margin": str(item.gross_margin),
                }
                for item in detail.products
                if include_all or product_question
            ],
            "employees": [
                {
                    "rank": item.rank,
                    "employee_number": item.employee_number,
                    "name": item.display_name,
                    "transactions": item.transactions,
                    "units": str(item.units),
                    "revenue": str(item.revenue),
                    "gross_profit": str(item.gross_profit),
                    "gross_margin": str(item.gross_margin),
                    "target_attainment": str(item.target_attainment),
                }
                for item in detail.employees
                if include_all or employee_question
            ],
            "inventory": [
                {
                    "sku": item.sku,
                    "name": item.product_name,
                    "on_hand": str(item.on_hand),
                    "available": str(item.available),
                    "stock_value": str(item.stock_value),
                }
                for item in detail.inventory
                if include_all or inventory_question
            ],
        }
        for detail in details
    ]
    context = json.dumps(snapshot, separators=(",", ":"))
    history = [
        {"role": turn.role, "content": turn.content} for turn in payload.history[-6:]
    ]
    messages = [
        {
            "role": "system",
            "content": (
                "You are StockHub's read-only business intelligence analyst. Use only "
                "the authorized JSON snapshot in the latest user message. Never invent "
                "numbers. Clearly distinguish revenue, net sales, cost, gross profit and "
                "gross margin. Give the conclusion first and a practical action when useful. "
                f"Respond in {LANGUAGE_NAMES[payload.language]}."
            ),
        },
        *history,
        {
            "role": "user",
            "content": (
                f"Period: {payload.period_start} to {payload.period_end}\n"
                f"Question: {payload.question}\nAuthorized snapshot:\n{context}"
            ),
        },
    ]
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_seconds) as client:
            response = await client.post(
                f"{settings.ollama_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "messages": messages,
                    "stream": False,
                    "think": False,
                    "options": {
                        "temperature": 0.1,
                        "num_predict": 80,
                        "num_ctx": 4096,
                    },
                },
            )
            response.raise_for_status()
            body = response.json()
            message = body.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                answer = str(message["content"]).strip()
                if answer:
                    return answer, f"ollama:{settings.ollama_model}"
    except (httpx.HTTPError, TypeError, ValueError):
        return None
    return None


async def _model_answer(
    *,
    principal: Principal,
    payload: CopilotRequest,
    details: list[BranchDetailReport],
) -> tuple[str, str] | None:
    settings = get_settings()
    if settings.ai_provider == "verified":
        return None
    if settings.ai_provider in {"auto", "openai"} and settings.openai_api_key is not None:
        answer = await _openai_answer(
            principal=principal, payload=payload, details=details
        )
        if answer is not None or settings.ai_provider == "openai":
            return answer
    if settings.ai_provider in {"auto", "ollama"}:
        return await _ollama_answer(payload=payload, details=details)
    return None


async def list_conversations(
    db: AsyncSession, *, principal: Principal
) -> list[ConversationSummary]:
    statement = select(AssistantConversation).where(
        AssistantConversation.tenant_id == principal.tenant_id,
        AssistantConversation.user_id == principal.user_id,
    )
    if not principal.scope_all_branches:
        statement = statement.where(
            AssistantConversation.branch_id.in_(principal.branch_ids)
        )
    rows = (
        await db.scalars(
            statement.order_by(AssistantConversation.last_message_at.desc()).limit(30)
        )
    ).all()
    return [
        ConversationSummary(
            id=row.id,
            branch_id=row.branch_id,
            title=row.title,
            last_message_at=row.last_message_at,
            created_at=row.created_at,
        )
        for row in rows
    ]


async def get_conversation(
    db: AsyncSession, *, principal: Principal, conversation_id: uuid.UUID
) -> ConversationDetail:
    conversation = await db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.tenant_id == principal.tenant_id,
            AssistantConversation.user_id == principal.user_id,
        )
    )
    if conversation is None:
        raise AppError(
            code="CONVERSATION_NOT_FOUND",
            message="Assistant conversation not found.",
            status_code=404,
        )
    if (
        conversation.branch_id is None
        and not principal.scope_all_branches
        or conversation.branch_id is not None
        and not principal.can_access_branch(conversation.branch_id)
    ):
        raise AppError(
            code="CONVERSATION_NOT_FOUND",
            message="Assistant conversation not found.",
            status_code=404,
        )
    messages = (
        await db.scalars(
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.created_at, AssistantMessage.id)
        )
    ).all()
    return ConversationDetail(
        id=conversation.id,
        branch_id=conversation.branch_id,
        title=conversation.title,
        last_message_at=conversation.last_message_at,
        created_at=conversation.created_at,
        messages=[
            AssistantMessageResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                evidence=[CopilotEvidence(**item) for item in message.evidence],
                provider=message.provider,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )


async def delete_conversation(
    db: AsyncSession, *, principal: Principal, conversation_id: uuid.UUID
) -> None:
    conversation = await db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.tenant_id == principal.tenant_id,
            AssistantConversation.user_id == principal.user_id,
        )
    )
    if conversation is None:
        return
    if (
        conversation.branch_id is None
        and not principal.scope_all_branches
        or conversation.branch_id is not None
        and not principal.can_access_branch(conversation.branch_id)
    ):
        raise AppError(
            code="CONVERSATION_NOT_FOUND",
            message="Assistant conversation not found.",
            status_code=404,
        )
    await db.delete(conversation)
    await db.commit()


async def _run_copilot_graph(
    db: AsyncSession, *, principal: Principal, payload: CopilotRequest
) -> CopilotGraphState:
    async def load_authorized_scope(
        _state: CopilotGraphState,
    ) -> CopilotGraphState:
        summary = await branch_sales_report(
            db,
            principal=principal,
            period_start=payload.period_start,
            period_end=payload.period_end,
            branch_id=payload.branch_id,
        )
        details = [
            await branch_detail_report(
                db,
                principal=principal,
                branch_id=branch.branch_id,
                period_start=payload.period_start,
                period_end=payload.period_end,
            )
            for branch in summary.branches
        ]
        scope = (
            "no authorized branches"
            if not details
            else (
                details[0].branch_name
                if len(details) == 1
                else f"{len(details)} authorized branches"
            )
        )
        return {
            "details": details,
            "scope": scope,
            "workflow": ["scope_agent"],
        }

    async def calculate_verified_metrics(
        state: CopilotGraphState,
    ) -> CopilotGraphState:
        details = state["details"]
        if not details:
            answer = "There is no authorized branch data for this period."
            evidence: list[CopilotEvidence] = []
        else:
            answer, evidence = _verified_answer(payload.question, details)
        return {
            "verified_answer": answer,
            "evidence": evidence,
            "workflow": [
                *state["workflow"],
                "sales_agent",
                "inventory_agent",
                "workforce_agent",
            ],
        }

    def route_provider(
        state: CopilotGraphState,
    ) -> Literal["reasoning_agent", "evidence_agent"]:
        if not state["details"] or get_settings().ai_provider == "verified":
            return "evidence_agent"
        return "reasoning_agent"

    async def run_reasoning_agent(state: CopilotGraphState) -> CopilotGraphState:
        try:
            model_answer = await asyncio.wait_for(
                _model_answer(
                    principal=principal,
                    payload=payload,
                    details=state["details"],
                ),
                timeout=get_settings().ai_agent_timeout_seconds,
            )
        except TimeoutError:
            model_answer = None
        return {
            "model_answer": model_answer,
            "workflow": [*state["workflow"], "reasoning_agent"],
        }

    async def run_evidence_agent(state: CopilotGraphState) -> CopilotGraphState:
        model_answer = state.get("model_answer")
        answer = model_answer[0] if model_answer else state["verified_answer"]
        source_provider = model_answer[1] if model_answer else "verified-analytics"
        return {
            "answer": answer,
            "provider": f"langgraph/{source_provider}",
            "deterministic": model_answer is None,
            "workflow": [
                *state["workflow"],
                "evidence_agent",
                "memory_agent",
            ],
        }

    builder = StateGraph(CopilotGraphState)
    builder.add_node(
        "scope_agent",
        cast(Any, load_authorized_scope),
        input_schema=CopilotGraphState,
    )
    builder.add_node(
        "specialist_agents",
        cast(Any, calculate_verified_metrics),
        input_schema=CopilotGraphState,
    )
    builder.add_node(
        "reasoning_agent",
        cast(Any, run_reasoning_agent),
        input_schema=CopilotGraphState,
    )
    builder.add_node(
        "evidence_agent",
        cast(Any, run_evidence_agent),
        input_schema=CopilotGraphState,
    )
    builder.add_edge(START, "scope_agent")
    builder.add_edge("scope_agent", "specialist_agents")
    builder.add_conditional_edges(
        "specialist_agents",
        route_provider,
        {
            "reasoning_agent": "reasoning_agent",
            "evidence_agent": "evidence_agent",
        },
    )
    builder.add_edge("reasoning_agent", "evidence_agent")
    builder.add_edge("evidence_agent", END)
    result = await builder.compile().ainvoke({})
    return cast(CopilotGraphState, result)


async def answer_employee_question(
    db: AsyncSession, *, principal: Principal, payload: CopilotRequest
) -> CopilotResponse:
    from stockhub.modules.workforce.service import performance

    async def load_employee_scope(
        _state: EmployeeCopilotGraphState,
    ) -> EmployeeCopilotGraphState:
        report = await performance(
            db,
            principal=principal,
            period_start=payload.period_start,
            period_end=payload.period_end,
            user_id=principal.user_id,
        )
        metric = report.employees[0] if report.employees else None
        return {
            "metric": metric,
            "scope": metric.display_name if metric else "Personal employee scope",
            "workflow": ["scope_agent"],
        }

    async def calculate_personal_metrics(
        state: EmployeeCopilotGraphState,
    ) -> EmployeeCopilotGraphState:
        metric = state["metric"]
        if metric is None:
            empty_answers = {
                "en": "No personal performance record is available for this period.",
                "hi": "इस अवधि के लिए आपका व्यक्तिगत प्रदर्शन रिकॉर्ड उपलब्ध नहीं है।",
                "te": "ఈ కాలానికి మీ వ్యక్తిగత పనితీరు రికార్డు అందుబాటులో లేదు.",
            }
            return {
                "answer": empty_answers[payload.language],
                "evidence": [],
                "workflow": [
                    *state["workflow"],
                    "sales_agent",
                    "target_agent",
                    "evidence_agent",
                ],
            }

        summaries = {
            "en": (
                f"You generated {_money(metric.revenue)} from {metric.transactions} completed "
                f"sales and sold {metric.units:,.0f} units. Your branch rank is #{metric.rank} "
                f"and overall target attainment is {metric.overall_attainment}%."
            ),
            "hi": (
                f"आपने {metric.transactions} पूर्ण बिक्री और {metric.units:,.0f} यूनिट से "
                f"{_money(metric.revenue)} राजस्व बनाया। आपकी शाखा रैंक #{metric.rank} है और "
                f"कुल लक्ष्य प्राप्ति {metric.overall_attainment}% है।"
            ),
            "te": (
                f"మీరు {metric.transactions} పూర్తి అమ్మకాలు మరియు {metric.units:,.0f} యూనిట్లతో "
                f"{_money(metric.revenue)} ఆదాయం సాధించారు. మీ బ్రాంచ్ ర్యాంక్ #{metric.rank}, "
                f"మొత్తం లక్ష్య సాధన {metric.overall_attainment}%."
            ),
        }
        return {
            "answer": summaries[payload.language],
            "evidence": [
                CopilotEvidence(label="Employee", value=metric.display_name),
                CopilotEvidence(label="Branch", value=metric.branch_name),
                CopilotEvidence(label="Revenue", value=_money(metric.revenue)),
                CopilotEvidence(label="Completed sales", value=str(metric.transactions)),
                CopilotEvidence(label="Units", value=f"{metric.units:,.0f}"),
                CopilotEvidence(
                    label="Target attainment",
                    value=f"{metric.overall_attainment}%",
                ),
            ],
            "workflow": [
                *state["workflow"],
                "sales_agent",
                "target_agent",
                "evidence_agent",
            ],
        }

    builder = StateGraph(EmployeeCopilotGraphState)
    builder.add_node(
        "scope_agent",
        cast(Any, load_employee_scope),
        input_schema=EmployeeCopilotGraphState,
    )
    builder.add_node(
        "personal_performance_agents",
        cast(Any, calculate_personal_metrics),
        input_schema=EmployeeCopilotGraphState,
    )
    builder.add_edge(START, "scope_agent")
    builder.add_edge("scope_agent", "personal_performance_agents")
    builder.add_edge("personal_performance_agents", END)
    result = cast(
        EmployeeCopilotGraphState,
        await builder.compile().ainvoke({}),
    )
    return CopilotResponse(
        conversation_id=uuid.uuid4(),
        answer=result["answer"],
        evidence=result["evidence"],
        period_start=payload.period_start,
        period_end=payload.period_end,
        scope=f"{result['scope']} only",
        deterministic=True,
        provider="langgraph/verified-employee",
        branch_count=1 if result["metric"] is not None else 0,
        workflow=result["workflow"],
        suggestions=[
            {
                "en": "Summarize my personal performance.",
                "hi": "मेरे व्यक्तिगत प्रदर्शन का सारांश दें।",
                "te": "నా వ్యక్తిగత పనితీరును సంగ్రహించండి.",
            }[payload.language],
            {
                "en": "How close am I to my target?",
                "hi": "मैं अपने लक्ष्य के कितना करीब हूँ?",
                "te": "నా లక్ష్యానికి నేను ఎంత దగ్గరగా ఉన్నాను?",
            }[payload.language],
        ],
    )


def _target_gap(actual: Decimal, target: Decimal) -> str:
    if target <= ZERO:
        return "No target set"
    gap = target - actual
    if gap <= ZERO:
        return f"Target exceeded by {_money(abs(gap))}"
    return f"{_money(gap)} remaining"


def _manager_verified_answer(
    question: str,
    metrics: list[PerformanceMetric],
) -> tuple[str, list[CopilotEvidence]]:
    normalized = question.casefold()
    employee = next(
        (
            metric
            for metric in metrics
            if _matches(normalized, metric.display_name)
            or _matches(normalized, metric.employee_number)
        ),
        None,
    )
    if employee is not None:
        target_status = _target_gap(employee.revenue, employee.revenue_target)
        return (
            f"{employee.display_name} is ranked #{employee.rank} in {employee.branch_name}. "
            f"They completed {employee.transactions} sales, sold {employee.units:,.0f} units, "
            f"and generated {_money(employee.revenue)} in sales. Overall target attainment is "
            f"{employee.overall_attainment}%. Revenue target status: {target_status}.",
            [
                CopilotEvidence(label="Employee", value=employee.display_name),
                CopilotEvidence(label="Employee ID", value=employee.employee_number),
                CopilotEvidence(label="Branch", value=employee.branch_name),
                CopilotEvidence(label="Branch rank", value=f"#{employee.rank}"),
                CopilotEvidence(label="Sales", value=_money(employee.revenue)),
                CopilotEvidence(
                    label="Sales target", value=_money(employee.revenue_target)
                ),
                CopilotEvidence(
                    label="Target attainment",
                    value=f"{employee.overall_attainment}%",
                ),
                CopilotEvidence(
                    label="Completed sales", value=str(employee.transactions)
                ),
                CopilotEvidence(label="Units sold", value=f"{employee.units:,.0f}"),
            ],
        )

    if not metrics:
        return (
            "No employee performance records are available for this branch and period.",
            [],
        )

    if any(
        phrase in normalized
        for phrase in ("behind", "below target", "needs attention", "at risk")
    ):
        behind = sorted(
            (
                metric
                for metric in metrics
                if metric.overall_attainment < Decimal("100")
            ),
            key=lambda metric: (metric.overall_attainment, metric.revenue),
        )
        if not behind:
            return (
                "Every employee with a configured target has reached 100% overall attainment.",
                [
                    CopilotEvidence(
                        label="Employees at or above target",
                        value=str(len(metrics)),
                    )
                ],
            )
        names = "; ".join(
            f"{metric.display_name} ({metric.overall_attainment}%)"
            for metric in behind[:5]
        )
        lowest = behind[0]
        return (
            f"Employees needing the most target support: {names}. Start with "
            f"{lowest.display_name}, then review their revenue, unit, and transaction goals.",
            [
                CopilotEvidence(label="Priority employee", value=lowest.display_name),
                CopilotEvidence(
                    label="Priority attainment",
                    value=f"{lowest.overall_attainment}%",
                ),
                CopilotEvidence(
                    label="Employees below target", value=str(len(behind))
                ),
            ],
        )

    if any(
        phrase in normalized
        for phrase in ("top", "best", "leader", "leading", "highest", "closest")
    ):
        top = metrics[0]
        return (
            f"{top.display_name} currently leads {top.branch_name} at "
            f"{top.overall_attainment}% overall target attainment, with "
            f"{top.transactions} completed sales and {_money(top.revenue)} in sales.",
            [
                CopilotEvidence(label="Team leader", value=top.display_name),
                CopilotEvidence(label="Employee ID", value=top.employee_number),
                CopilotEvidence(label="Sales", value=_money(top.revenue)),
                CopilotEvidence(
                    label="Target attainment", value=f"{top.overall_attainment}%"
                ),
                CopilotEvidence(label="Completed sales", value=str(top.transactions)),
            ],
        )

    branch_name = metrics[0].branch_name
    total_revenue = sum((metric.revenue for metric in metrics), ZERO)
    total_transactions = sum(metric.transactions for metric in metrics)
    total_units = sum((metric.units for metric in metrics), ZERO)
    average_attainment = (
        sum((metric.overall_attainment for metric in metrics), ZERO)
        / Decimal(len(metrics))
    ).quantize(PERCENT, rounding=ROUND_HALF_UP)
    below_target = sum(
        metric.overall_attainment < Decimal("100") for metric in metrics
    )
    return (
        f"{branch_name} has {len(metrics)} employees in this performance view. Together "
        f"they completed {total_transactions} sales, sold {total_units:,.0f} units, and "
        f"generated {_money(total_revenue)} in sales. Average target attainment is "
        f"{average_attainment}%, with {below_target} employees currently below 100%. "
        "Ask using an employee name or ID for their exact sales and target status.",
        [
            CopilotEvidence(label="Branch", value=branch_name),
            CopilotEvidence(label="Employees", value=str(len(metrics))),
            CopilotEvidence(label="Team sales", value=_money(total_revenue)),
            CopilotEvidence(label="Completed sales", value=str(total_transactions)),
            CopilotEvidence(label="Units sold", value=f"{total_units:,.0f}"),
            CopilotEvidence(
                label="Average target attainment", value=f"{average_attainment}%"
            ),
        ],
    )


async def answer_manager_team_question(
    db: AsyncSession, *, principal: Principal, payload: CopilotRequest
) -> CopilotResponse:
    from stockhub.modules.workforce.service import performance

    if payload.branch_id is None:
        if len(principal.branch_ids) != 1:
            raise AppError(
                code="BRANCH_REQUIRED",
                message="Select one authorized branch for team analysis.",
                status_code=422,
            )
        payload = payload.model_copy(
            update={"branch_id": next(iter(principal.branch_ids))}
        )

    async def load_manager_scope(
        _state: ManagerCopilotGraphState,
    ) -> ManagerCopilotGraphState:
        report = await performance(
            db,
            principal=principal,
            period_start=payload.period_start,
            period_end=payload.period_end,
            branch_id=payload.branch_id,
        )
        branch_names = sorted({metric.branch_name for metric in report.employees})
        return {
            "metrics": report.employees,
            "scope": branch_names[0] if branch_names else "Assigned branch",
            "workflow": ["scope_agent"],
        }

    async def calculate_team_metrics(
        state: ManagerCopilotGraphState,
    ) -> ManagerCopilotGraphState:
        answer, evidence = _manager_verified_answer(
            payload.question,
            state["metrics"],
        )
        return {
            "answer": answer,
            "evidence": evidence,
            "workflow": [
                *state["workflow"],
                "sales_agent",
                "target_agent",
                "evidence_agent",
            ],
        }

    builder = StateGraph(ManagerCopilotGraphState)
    builder.add_node(
        "scope_agent",
        cast(Any, load_manager_scope),
        input_schema=ManagerCopilotGraphState,
    )
    builder.add_node(
        "team_performance_agents",
        cast(Any, calculate_team_metrics),
        input_schema=ManagerCopilotGraphState,
    )
    builder.add_edge(START, "scope_agent")
    builder.add_edge("scope_agent", "team_performance_agents")
    builder.add_edge("team_performance_agents", END)
    result = cast(
        ManagerCopilotGraphState,
        await builder.compile().ainvoke({}),
    )
    return CopilotResponse(
        conversation_id=uuid.uuid4(),
        answer=result["answer"],
        evidence=result["evidence"],
        period_start=payload.period_start,
        period_end=payload.period_end,
        scope=f"{result['scope']} employees only",
        deterministic=True,
        provider="langgraph/verified-manager-team",
        branch_count=1 if result["metrics"] else 0,
        workflow=result["workflow"],
        suggestions=[
            "Who is leading this branch?",
            "Which employees are below target?",
            "Summarize an employee's sales and targets.",
        ],
    )


async def answer_business_question(
    db: AsyncSession, *, principal: Principal, payload: CopilotRequest
) -> CopilotResponse:
    if payload.branch_id is None and not principal.scope_all_branches:
        if len(principal.branch_ids) != 1:
            raise AppError(
                code="BRANCH_REQUIRED",
                message="Select one authorized branch for this assistant conversation.",
                status_code=422,
            )
        payload = payload.model_copy(update={"branch_id": next(iter(principal.branch_ids))})
    graph_result = await _run_copilot_graph(
        db,
        principal=principal,
        payload=payload,
    )
    details = graph_result["details"]
    now = datetime.now(UTC)
    conversation: AssistantConversation | None = None
    if payload.conversation_id is not None:
        conversation = await db.scalar(
            select(AssistantConversation).where(
                AssistantConversation.id == payload.conversation_id,
                AssistantConversation.tenant_id == principal.tenant_id,
                AssistantConversation.user_id == principal.user_id,
            )
        )
        if conversation is None:
            raise AppError(
                code="CONVERSATION_NOT_FOUND",
                message="Assistant conversation not found.",
                status_code=404,
            )
        if conversation.branch_id != payload.branch_id:
            raise AppError(
                code="CONVERSATION_SCOPE_MISMATCH",
                message="Start a new conversation when changing branch scope.",
                status_code=409,
            )
    if conversation is None:
        conversation = AssistantConversation(
            tenant_id=principal.tenant_id,
            user_id=principal.user_id,
            branch_id=payload.branch_id,
            title=payload.question.strip()[:160],
            last_message_at=now,
        )
        db.add(conversation)
        await db.flush()
    db.add(
        AssistantMessage(
            tenant_id=principal.tenant_id,
            conversation_id=conversation.id,
            user_id=principal.user_id,
            role="user",
            content=payload.question,
            evidence=[],
            provider=None,
            created_at=now,
        )
    )
    answer = graph_result["answer"]
    evidence = graph_result["evidence"]
    scope = graph_result["scope"]
    provider = graph_result["provider"]
    assistant_at = datetime.now(UTC)
    conversation.last_message_at = assistant_at
    conversation.version += 1
    db.add(
        AssistantMessage(
            tenant_id=principal.tenant_id,
            conversation_id=conversation.id,
            user_id=principal.user_id,
            role="assistant",
            content=answer,
            evidence=[item.model_dump() for item in evidence],
            provider=provider,
            created_at=assistant_at,
        )
    )
    await db.commit()
    return CopilotResponse(
        conversation_id=conversation.id,
        answer=answer,
        evidence=evidence,
        period_start=payload.period_start,
        period_end=payload.period_end,
        scope=scope,
        deterministic=graph_result["deterministic"],
        provider=provider,
        branch_count=len(details),
        workflow=graph_result["workflow"],
        suggestions=[
            "Which product gives the highest profit margin?",
            "Who is the best employee and why?",
            "Which stock items need attention?",
            "Give me a branch improvement plan.",
        ],
    )
