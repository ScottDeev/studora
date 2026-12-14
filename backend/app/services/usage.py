"""Turn finished model calls into usage records, and sum records up into a report."""
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime

from pydantic import BaseModel

from app.core.auth import CurrentUser
from app.evaluation.generation_metrics import estimate_cost
from app.llm.client import LLMResponse
from app.llm.routing import prices_for, route_for
from app.repositories.ids import new_id
from app.repositories.usage import UsageRecord, UsageRepository


def usage_recorder(user: CurrentUser, request_type: str, usage: UsageRepository) -> Callable[[LLMResponse], None]:
    """A callback for LLMClient(on_response=...) that saves one record per call this request makes.

    Every call counts, including a follow-up's question rewrite and a learning tool's second attempt: they're billed too.
    """
    route = route_for(user.tier)

    def record(response: LLMResponse) -> None:
        # Our configured prices for the model that answered (the fallback's, when it stood in); LiteLLM's otherwise.
        input_price, output_price = prices_for(response.model, user.tier)
        cost = estimate_cost(response.prompt_tokens, response.completion_tokens, input_price, output_price)
        usage.add(UsageRecord(
            id=new_id(),
            user_id=user.id,
            model_tier=route.tier,
            provider=response.model.split("/", 1)[0],
            model=response.model,
            request_type=request_type,
            input_tokens=response.prompt_tokens,
            output_tokens=response.completion_tokens,
            latency_ms=round(response.latency_seconds * 1000),
            estimated_cost=cost if cost is not None else response.cost_usd,
            created_at=datetime.now(UTC),
        ))

    return record


class UsageLine(BaseModel):
    """Totals for one tier and request type."""

    model_tier: str
    request_type: str
    calls: int
    users: int
    input_tokens: int
    output_tokens: int
    median_latency_ms: int
    estimated_cost: float          # USD, over the calls whose cost is known
    calls_without_cost: int


def summarize_usage(records: list[UsageRecord]) -> list[UsageLine]:
    """Totals per tier and request type, most expensive first."""
    groups: dict[tuple[str, str], list[UsageRecord]] = defaultdict(list)
    for record in records:
        groups[(record.model_tier, record.request_type)].append(record)
    lines = []
    for (tier, request_type), group in groups.items():
        latencies = sorted(r.latency_ms for r in group)
        costs = [r.estimated_cost for r in group if r.estimated_cost is not None]
        lines.append(UsageLine(
            model_tier=tier,
            request_type=request_type,
            calls=len(group),
            users=len({r.user_id for r in group}),
            input_tokens=sum(r.input_tokens or 0 for r in group),
            output_tokens=sum(r.output_tokens or 0 for r in group),
            median_latency_ms=latencies[len(latencies) // 2],
            estimated_cost=sum(costs),
            calls_without_cost=len(group) - len(costs),
        ))
    return sorted(lines, key=lambda line: line.estimated_cost, reverse=True)
