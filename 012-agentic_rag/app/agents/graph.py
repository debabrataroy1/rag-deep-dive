import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.prompts import (
    EVALUATOR_SYSTEM,
    INTENT_SYSTEM,
    PLAN_SYSTEM,
    RESPONSE_SYSTEM,
)
from app.agents.routing import (
    default_plan_for_intent,
    parse_json_object,
    rule_based_intent,
)
from app.agents.state import AgentState
from app.agents.tools import TOOL_REGISTRY
from app.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.llm.ollama import OllamaChatService
from app.medusa.client import MedusaClient
from app.vectorstore.qdrant import QdrantStore


logger = logging.getLogger(__name__)


class AgentRuntime:

    def __init__(
        self,
        *,
        embeddings: OllamaEmbeddingService,
        qdrant: QdrantStore,
        chat: OllamaChatService,
        medusa_client: MedusaClient,
        authenticated: bool = False,
        confirm_sensitive_action: bool = False,
        principal_role: str | None = None,
    ):
        self.embeddings = embeddings
        self.qdrant = qdrant
        self.chat = chat
        self.medusa_client = medusa_client
        self.authenticated = authenticated
        self.confirm_sensitive_action = confirm_sensitive_action
        self.principal_role = principal_role
        self._plan_context: dict[str, Any] = {}

    async def intent_node(self, state: AgentState) -> dict[str, Any]:

        query = state["query"]
        intent = rule_based_intent(query)

        try:
            raw = await self.chat.generate(
                system_prompt=INTENT_SYSTEM,
                user_prompt=(
                    f"Conversation history:\n{state.get('history_text') or 'None'}\n\n"
                    f"Customer message: {query}"
                ),
            )
            parsed = parse_json_object(raw) or {}
            candidate = parsed.get("intent")
            allowed = {
                "product_search",
                "product_compare",
                "product_detail",
                "recommendation",
                "policy",
                "order_status",
                "order_cancel",
                "mixed",
            }
            if candidate in allowed:
                intent = candidate
        except Exception:
            logger.exception("Intent classification LLM failed; using rules")

        # Prefer mixed when both product and policy cues appear.
        lowered = query.lower()
        history = (state.get("history_text") or "").lower()
        product_cues = (
            "shoe",
            "shirt",
            "pant",
            "jogger",
            "sweat",
            "need",
            "buy",
            "find",
            "them",
            "it",
            "these",
            "those",
        )
        policy_cues = ("return", "refund", "shipping")

        if any(word in lowered for word in policy_cues) and (
            any(word in lowered for word in product_cues)
            or any(
                word in history
                for word in ("shoe", "shirt", "pant", "jogger", "sweat", "product")
            )
        ):
            intent = "mixed"

        return {"intent": intent}

    async def plan_node(self, state: AgentState) -> dict[str, Any]:

        query = state["query"]
        intent = state.get("intent") or rule_based_intent(query)
        plan = default_plan_for_intent(intent, query)

        try:
            raw = await self.chat.generate(
                system_prompt=PLAN_SYSTEM,
                user_prompt=(
                    f"Intent: {intent}\n"
                    f"Conversation history:\n{state.get('history_text') or 'None'}\n"
                    f"Customer message: {query}\n"
                    f"Evaluation feedback: {state.get('evaluation')}"
                ),
            )
            parsed = parse_json_object(raw) or {}

            tools = parsed.get("tools")
            if isinstance(tools, list) and tools:
                valid = [tool for tool in tools if tool in TOOL_REGISTRY]
                if valid:
                    plan["tools"] = valid

            for key in ("product_ids", "search_query", "policy_query", "max_price", "order_id"):
                if key in parsed and parsed[key] not in (None, "", []):
                    plan[key] = parsed[key]

        except Exception:
            logger.exception("Planning LLM failed; using default plan")

        # If evaluator requested next tools, merge them in.
        evaluation = state.get("evaluation") or {}
        next_tools = evaluation.get("next_tools") or []
        for tool in next_tools:
            if tool in TOOL_REGISTRY and tool not in plan["tools"]:
                plan["tools"].append(tool)

        # Follow-ups about returns should always include policy retrieval.
        if intent == "mixed" and "policy_search" not in plan["tools"]:
            plan["tools"].append("policy_search")

        self._plan_context = plan
        return {"plan": plan["tools"]}

    async def tools_node(self, state: AgentState) -> dict[str, Any]:

        plan = self._plan_context or default_plan_for_intent(
            state.get("intent") or "product_search",
            state["query"],
        )

        tool_names = plan.get("tools") or state.get("plan") or []
        results: list[dict[str, Any]] = []
        needs_auth = bool(state.get("needs_auth"))

        # Seed product_ids from prior search results when needed.
        product_ids = list(plan.get("product_ids") or [])
        if not product_ids:
            for prior in state.get("tool_results") or []:
                if prior.get("tool") == "product_search":
                    product_ids.extend(
                        item.get("product_id")
                        for item in prior.get("results") or []
                        if item.get("product_id")
                    )

        executed: set[str] = set()

        for tool_name in tool_names:
            if tool_name in executed:
                continue

            tool = TOOL_REGISTRY.get(tool_name)
            if tool is None:
                results.append({"tool": tool_name, "error": "unknown tool"})
                executed.add(tool_name)
                continue

            query = plan.get("search_query") or state["query"]
            if tool_name == "policy_search":
                query = plan.get("policy_query") or state["query"]

            try:
                result = await tool(
                    query=query,
                    product_ids=product_ids,
                    max_price=plan.get("max_price"),
                    order_id=plan.get("order_id"),
                    authenticated=self.authenticated,
                    intent=state.get("intent"),
                    confirm_sensitive_action=self.confirm_sensitive_action,
                    principal_role=self.principal_role,
                    embeddings=self.embeddings,
                    qdrant=self.qdrant,
                    medusa_client=self.medusa_client,
                )
            except Exception as error:
                logger.exception("Tool failed: %s", tool_name)
                result = {"tool": tool_name, "error": str(error)}

            if result.get("needs_auth"):
                needs_auth = True

            results.append(result)
            executed.add(tool_name)

            if tool_name == "product_search":
                product_ids = [
                    item.get("product_id")
                    for item in result.get("results") or []
                    if item.get("product_id")
                ] or product_ids

        return {
            "tool_results": results,
            "needs_auth": needs_auth,
        }

    async def evaluate_node(self, state: AgentState) -> dict[str, Any]:

        intent = state.get("intent") or "product_search"
        tool_results = state.get("tool_results") or []
        tools_run = {item.get("tool") for item in tool_results}

        missing: list[str] = []
        next_tools: list[str] = []

        if intent in {"product_search", "recommendation", "product_compare", "mixed"}:
            search = next((item for item in tool_results if item.get("tool") == "product_search"), None)
            if not search or not search.get("results"):
                missing.append("product_search_results")
                next_tools.append("product_search")

        if intent in {"policy", "mixed", "order_cancel"}:
            policy = next((item for item in tool_results if item.get("tool") == "policy_search"), None)
            if not policy or not policy.get("results"):
                missing.append("policy_evidence")
                next_tools.append("policy_search")

        if intent in {"order_status", "order_cancel"} and "order_lookup" not in tools_run:
            missing.append("order_lookup")
            next_tools.append("order_lookup")

        complete = not missing

        # Optional LLM evaluation refinement.
        try:
            raw = await self.chat.generate(
                system_prompt=EVALUATOR_SYSTEM,
                user_prompt=(
                    f"Intent: {intent}\n"
                    f"Query: {state['query']}\n"
                    f"Tool results: {tool_results}"
                ),
            )
            parsed = parse_json_object(raw) or {}
            if isinstance(parsed.get("complete"), bool):
                # Never override hard missing evidence with an optimistic LLM.
                complete = complete and parsed["complete"]
            if isinstance(parsed.get("missing"), list):
                missing = list({*missing, *[str(item) for item in parsed["missing"]]})
            if isinstance(parsed.get("next_tools"), list):
                for tool in parsed["next_tools"]:
                    if tool in TOOL_REGISTRY and tool not in next_tools:
                        next_tools.append(tool)
        except Exception:
            logger.exception("Evaluator LLM failed; using heuristic evaluation")

        retries = int(state.get("retries") or 0)
        if not complete:
            retries += 1

        return {
            "evaluation": {
                "complete": complete,
                "missing": missing,
                "next_tools": next_tools,
            },
            "retries": retries,
        }

    async def respond_node(self, state: AgentState) -> dict[str, Any]:

        tool_results = state.get("tool_results") or []
        sources: list[dict[str, Any]] = []
        evidence_blocks: list[str] = []
        citation = 1

        for result in tool_results:
            tool_name = result.get("tool")

            if tool_name == "product_search":
                for item in result.get("results") or []:
                    sid = f"S{citation}"
                    citation += 1
                    sources.append(
                        {
                            "id": sid,
                            "type": "product",
                            "product_id": item.get("product_id"),
                            "title": item.get("title"),
                            "source": item.get("source") or "qdrant",
                            "score": item.get("score"),
                        }
                    )
                    evidence_blocks.append(
                        f"[{sid}] product_search\n"
                        f"title: {item.get('title')}\n"
                        f"product_id: {item.get('product_id')}\n"
                        f"description: {item.get('description')}"
                    )

            elif tool_name == "policy_search":
                for item in result.get("results") or []:
                    sid = f"S{citation}"
                    citation += 1
                    sources.append(
                        {
                            "id": sid,
                            "type": "policy",
                            "title": item.get("title"),
                            "source": item.get("path") or item.get("source"),
                            "score": item.get("score"),
                        }
                    )
                    evidence_blocks.append(
                        f"[{sid}] policy_search\n"
                        f"title: {item.get('title')}\n"
                        f"{item.get('excerpt')}"
                    )

            elif tool_name == "inventory_price":
                for item in result.get("items") or []:
                    sid = f"S{citation}"
                    citation += 1
                    sources.append(
                        {
                            "id": sid,
                            "type": "commerce",
                            "product_id": item.get("product_id"),
                            "title": item.get("title"),
                            "source": "medusa",
                        }
                    )
                    evidence_blocks.append(
                        f"[{sid}] inventory_price\n"
                        f"title: {item.get('title')}\n"
                        f"min_price: {item.get('min_price')} {item.get('currency_code')}\n"
                        f"within_budget: {item.get('within_budget')}\n"
                        f"note: {item.get('availability_note')}"
                    )

            elif tool_name == "order_lookup":
                sid = f"S{citation}"
                citation += 1
                sources.append(
                    {
                        "id": sid,
                        "type": "order",
                        "title": "Order lookup",
                        "source": "medusa",
                    }
                )
                evidence_blocks.append(
                    f"[{sid}] order_lookup\n"
                    f"needs_auth: {result.get('needs_auth')}\n"
                    f"message: {result.get('message') or result.get('error')}"
                )

            elif tool_name == "product_detail":
                for item in result.get("products") or []:
                    sid = f"S{citation}"
                    citation += 1
                    sources.append(
                        {
                            "id": sid,
                            "type": "product_detail",
                            "product_id": item.get("id"),
                            "title": item.get("title"),
                            "source": "medusa",
                        }
                    )
                    evidence_blocks.append(
                        f"[{sid}] product_detail\n"
                        f"title: {item.get('title')}\n"
                        f"description: {item.get('description')}\n"
                        f"variants: {item.get('variants')}"
                    )

        evidence = "\n\n".join(evidence_blocks) or "No tool evidence."

        answer = await self.chat.generate(
            system_prompt=RESPONSE_SYSTEM,
            user_prompt=(
                f"Conversation history:\n{state.get('history_text') or 'None'}\n\n"
                f"Customer question: {state['query']}\n\n"
                f"Intent: {state.get('intent')}\n"
                f"Evaluation: {state.get('evaluation')}\n\n"
                f"Evidence:\n{evidence}\n\n"
                "Write the final grounded answer. Use prior conversation only when relevant."
            ),
        )

        return {
            "answer": answer,
            "sources": sources,
        }


def _should_retry(state: AgentState) -> str:

    evaluation = state.get("evaluation") or {}
    retries = int(state.get("retries") or 0)
    max_retries = int(state.get("max_retries") or settings.AGENT_MAX_RETRIES)

    if evaluation.get("complete"):
        return "respond"

    if retries >= max_retries:
        return "respond"

    return "plan"


def build_agent_graph(runtime: AgentRuntime):

    graph = StateGraph(AgentState)

    graph.add_node("intent", runtime.intent_node)
    graph.add_node("plan", runtime.plan_node)
    graph.add_node("tools", runtime.tools_node)
    graph.add_node("evaluate", runtime.evaluate_node)
    graph.add_node("respond", runtime.respond_node)

    graph.add_edge(START, "intent")
    graph.add_edge("intent", "plan")
    graph.add_edge("plan", "tools")
    graph.add_edge("tools", "evaluate")
    graph.add_conditional_edges(
        "evaluate",
        _should_retry,
        {
            "plan": "plan",
            "respond": "respond",
        },
    )
    graph.add_edge("respond", END)

    return graph.compile()


async def run_agent(
    *,
    query: str,
    embeddings: OllamaEmbeddingService,
    qdrant: QdrantStore,
    chat: OllamaChatService,
    medusa_client: MedusaClient,
    authenticated: bool = False,
    confirm_sensitive_action: bool = False,
    principal_role: str | None = None,
    max_retries: int | None = None,
    history_text: str = "No prior conversation.",
    customer_id: str | None = None,
    conversation_id: str | None = None,
) -> dict[str, Any]:

    runtime = AgentRuntime(
        embeddings=embeddings,
        qdrant=qdrant,
        chat=chat,
        medusa_client=medusa_client,
        authenticated=authenticated,
        confirm_sensitive_action=confirm_sensitive_action,
        principal_role=principal_role,
    )
    app = build_agent_graph(runtime)

    final_state = await app.ainvoke(
        {
            "query": query,
            "history_text": history_text,
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "tool_results": [],
            "retries": 0,
            "max_retries": max_retries or settings.AGENT_MAX_RETRIES,
            "needs_auth": False,
            "sources": [],
        }
    )

    needs_approval = any(
        bool(item.get("needs_approval"))
        for item in (final_state.get("tool_results") or [])
    )

    return {
        "query": query,
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "intent": final_state.get("intent"),
        "plan": final_state.get("plan"),
        "answer": final_state.get("answer"),
        "sources": final_state.get("sources") or [],
        "evaluation": final_state.get("evaluation") or {},
        "tool_results": final_state.get("tool_results") or [],
        "needs_auth": bool(final_state.get("needs_auth")),
        "needs_approval": needs_approval,
        "retries": final_state.get("retries") or 0,
    }
