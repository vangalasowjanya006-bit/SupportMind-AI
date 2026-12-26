"""Compact 5-stage LangGraph support workflow with conditional routing and context awareness."""

import logging
import re
from typing import Any

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.llm_provider import invoke_structured_with_fallback
from app.agents.prompts import INTENT_SYSTEM_PROMPT, REASONING_SYSTEM_PROMPT
from app.agents.state import SupportState
from app.agents.tools import (
    lookup_customer_record,
    lookup_customer_transactions,
    lookup_recent_cases,
    lookup_relevant_policies,
)
from app.core.config import get_settings
from app.core.exceptions import ProviderUnavailableError
from app.schemas.support import IntentResult, ResolutionDecision
from app.services.rules_service import analyze_transactions, validate_resolution

logger = logging.getLogger(__name__)

_INTENT_TO_CATEGORY = {
    "billing_issue": "Billing Issue",
    "refund_request": "Refund Request",
    "technical_issue": "Technical Issue",
    "account_issue": "Account Issue",
    "general_inquiry": "General Inquiry",
    "unknown": "Unknown",
}


def _format_history(history: list[dict[str, str]]) -> str:
    if not history:
        return "No prior messages."
    lines = []
    for item in history[-8:]:
        role = item.get("sender_role", "user").capitalize()
        content = item.get("content", "").strip()
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines) if lines else "No prior messages."


def _fallback_classify_intent(
    message: str,
    previous_context: dict[str, Any],
) -> IntentResult:
    """Deterministic intent fallback used ONLY when the configured LLM provider is unavailable."""
    lower = message.lower()

    # Check if this is a short follow-up confirmation retaining prior intent
    prev_intent = previous_context.get("intent")
    if prev_intent and len(lower.split()) <= 10 and any(
        k in lower for k in ("yes", "yeah", "correct", "that one", "monthly", "annual", "same")
    ):
        return IntentResult(
            intent=prev_intent,
            issue_category=_INTENT_TO_CATEGORY.get(prev_intent, "Unknown"),
            confidence=0.72,
            summary="Follow-up message continuing previous conversation context.",
        )

    amount_match = re.search(r"\$?\s*(\d+(?:\.\d{1,2})?)", message)
    extracted_amount = float(amount_match.group(1)) if amount_match else None
    tx_match = re.search(r"\b(T\d{3,}|TXN-\w+|INV-\w+)\b", message, re.IGNORECASE)
    extracted_ref = tx_match.group(1).upper() if tx_match else None

    if any(k in lower for k in ("refund", "money back", "reimburse", "return my money")):
        intent = "refund_request"
    elif any(k in lower for k in ("charged twice", "double charge", "duplicate", "billing", "invoice", "charge", "payment", "subscription")):
        intent = "billing_issue"
    elif any(k in lower for k in ("bug", "error", "crash", "outage", "broken", "not working", "slow", "technical")):
        intent = "technical_issue"
    elif any(k in lower for k in ("login", "password", "account", "locked", "access", "suspended", "email")):
        intent = "account_issue"
    elif any(k in lower for k in ("how do", "how can", "what is", "question", "info", "help", "plan")):
        intent = "general_inquiry"
    else:
        intent = prev_intent if prev_intent else "unknown"

    return IntentResult(
        intent=intent,
        issue_category=_INTENT_TO_CATEGORY.get(intent, "Unknown"),
        confidence=0.68 if intent != "unknown" else 0.35,
        summary=message[:160],
        extracted_amount=extracted_amount,
        extracted_reference=extracted_ref,
    )


def _build_default_response(
    *,
    customer: dict[str, Any] | None,
    decision: ResolutionDecision,
    analysis: dict[str, Any],
    policies: list[dict[str, Any]],
    provider_status: str,
) -> tuple[str, list[str]]:
    policy_names = list(dict.fromkeys(p.get("title", "Company Policy") for p in policies if p.get("title")))
    policy_line = (
        f"\n\nPolicy references: {', '.join(policy_names)}."
        if policy_names
        else ""
    )
    sim_note = (
        "\n\n*Note: Financial actions in this demo platform are simulated and do not trigger real bank transfers.*"
        if decision.action == "refund"
        else ""
    )

    if customer is None:
        return (
            "I could not locate a matching customer account for that request. "
            "Please verify your customer ID or email address, or contact a support manager for assistance.",
            ["Verify account details", "Contact support manager"],
        )

    if decision.action == "refund":
        amt = f"${decision.refund_amount:.2f}" if decision.refund_amount else "the verified amount"
        tx_ids = ", ".join(decision.target_transaction_ids) if decision.target_transaction_ids else "your transaction history"
        if decision.requires_approval:
            msg = (
                f"Hi {customer['name']}, I reviewed your account ({customer['customer_id']}) and found "
                f"evidence supporting a refund of **{amt}** (transactions: {tx_ids}). "
                f"Because this request requires human manager approval before execution, I have submitted "
                f"it to our Approval Queue.{policy_line}{sim_note}"
            )
            return msg, ["View case approval status", "Add additional details"]
        msg = (
            f"Hi {customer['name']}, I investigated your account ({customer['customer_id']}) and verified "
            f"duplicate completed charges ({tx_ids}). A **simulated refund of {amt}** has been processed "
            f"automatically under our Refund Policy.{policy_line}{sim_note}"
        )
        return msg, ["View case receipt", "Ask a follow-up question"]

    if decision.action == "explain_billing":
        details = []
        if analysis.get("pending_transactions"):
            ids = ", ".join(t["transaction_id"] for t in analysis["pending_transactions"] if t.get("transaction_id"))
            details.append(f"pending authorization hold(s): {ids}")
        if analysis.get("failed_transactions"):
            ids = ", ".join(t["transaction_id"] for t in analysis["failed_transactions"] if t.get("transaction_id"))
            details.append(f"failed attempt(s): {ids}")
        extra = f" I found {'; '.join(details)}. Pending holds typically release in 3–5 business days, and failed attempts are not settled." if details else ""
        msg = (
            f"Hi {customer['name']}, I reviewed your billing history and did not find duplicate completed charges."
            f"{extra}{policy_line}"
        )
        return msg, ["View transaction history", "Request manual review"]

    if decision.action == "escalate":
        if decision.missing_policy_info:
            msg = (
                f"Hi {customer['name']}, I reviewed your request but could not find a specific company policy "
                f"covering this situation in our Knowledge Base. Rather than guessing or inventing rules, "
                f"I have escalated this case to a human support manager for review."
            )
        else:
            msg = (
                f"Hi {customer['name']}, I have escalated your case to a human support manager for closer review. "
                f"Reason: {decision.reason}{policy_line}"
            )
        return msg, ["Track escalation status", "Provide more context"]

    if decision.action == "request_more_information":
        msg = (
            f"Hi {customer['name']}, I checked your account ({customer['customer_id']}), and I need a bit more "
            f"information to resolve this accurately: {decision.reason}{policy_line}"
        )
        return msg, ["Confirm subscription or charge", "Share transaction date/amount"]

    if decision.action == "troubleshoot":
        msg = (
            f"Hi {customer['name']}, I've logged your technical issue. {decision.reason} "
            f"Try refreshing your session, clearing your browser cache, and retrying. If the issue persists, "
            f"reply here with the exact error message or ask to escalate.{policy_line}"
        )
        return msg, ["Escalate to Tier-2 support", "Share error details"]

    if decision.action == "account_guidance":
        msg = (
            f"Hi {customer['name']}, regarding your account ({customer['customer_id']}, status: {customer['status']}): "
            f"{decision.reason}{policy_line}"
        )
        return msg, ["Escalate account change", "Ask a follow-up question"]

    fallback_note = (
        "\n\n*(Automated deterministic mode was used because the LLM provider is currently unconfigured or unavailable.)*"
        if provider_status != "ok"
        else ""
    )
    return (
        f"Hi {customer['name']}, thanks for reaching out. {decision.reason}{policy_line}{fallback_note}",
        ["Ask a follow-up question", "Request human review"],
    )


def _deterministic_propose_resolution(
    *,
    intent: str,
    customer: dict[str, Any] | None,
    analysis: dict[str, Any],
    policies: list[dict[str, Any]],
    message: str,
) -> ResolutionDecision:
    """Safe deterministic proposal used when LLM provider is unavailable."""
    threshold = float(get_settings().auto_refund_max_amount)
    missing_policy = len(policies) == 0

    if customer is None:
        return ResolutionDecision(
            action="request_more_information",
            reason="Customer account was not found.",
            requires_approval=False,
        )

    lower = message.lower()
    if any(k in lower for k in ("human", "manager", "escalate", "lawyer", "legal", "fraud")):
        return ResolutionDecision(
            action="escalate",
            reason="Customer requested human review or raised a high-priority issue.",
            requires_approval=True,
            missing_policy_info=missing_policy,
        )

    if intent in {"billing_issue", "refund_request"}:
        if analysis["has_duplicate_charges"]:
            amt = analysis["recommended_duplicate_refund_amount"]
            tx_ids = [
                tx_id
                for grp in analysis["duplicate_groups"]
                for tx_id in grp["transaction_ids"]
            ]
            if missing_policy:
                return ResolutionDecision(
                    action="escalate",
                    reason="Potential duplicate charges were detected, but no matching policy document was found.",
                    refund_amount=amt,
                    target_transaction_ids=tx_ids,
                    requires_approval=True,
                    missing_policy_info=True,
                )
            return ResolutionDecision(
                action="refund",
                reason=(
                    f"Verified {len(analysis['duplicate_groups'])} duplicate completed charge group(s) "
                    f"within the {analysis['duplicate_window_hours']}-hour policy window."
                ),
                refund_amount=amt,
                target_transaction_ids=tx_ids,
                requires_approval=(amt > threshold),
            )
        if analysis["pending_count"] > 0 or analysis["failed_count"] > 0:
            return ResolutionDecision(
                action="explain_billing",
                reason="Only pending authorization holds or failed payment attempts were detected alongside completed charges.",
                requires_approval=False,
            )
        if analysis["separated_same_amount_groups"]:
            return ResolutionDecision(
                action="request_more_information",
                reason=(
                    "Charges of the same amount exist outside the duplicate window. "
                    "Please confirm which billing period or subscription charge you are disputing."
                ),
                requires_approval=False,
            )
        if missing_policy:
            return ResolutionDecision(
                action="escalate",
                reason="No applicable policy was found in the Knowledge Base for this request.",
                requires_approval=True,
                missing_policy_info=True,
            )
        return ResolutionDecision(
            action="request_more_information",
            reason="No duplicate completed charges were found. Please share the specific transaction ID, date, or amount.",
            requires_approval=False,
        )

    if intent == "technical_issue":
        return ResolutionDecision(
            action="troubleshoot",
            reason="Captured your technical report and matched it against our Technical Support Policy.",
            requires_approval=False,
        )

    if intent == "account_issue":
        if str(customer.get("status", "active")).lower() != "active":
            return ResolutionDecision(
                action="escalate",
                reason=f"Account status is '{customer['status']}', which requires human specialist verification.",
                requires_approval=True,
            )
        return ResolutionDecision(
            action="account_guidance",
            reason="For account security, password resets and sensitive account changes require verified self-service or human support review.",
            requires_approval=False,
        )

    if missing_policy:
        return ResolutionDecision(
            action="escalate",
            reason="Relevant policy guidance was not found in the Knowledge Base.",
            requires_approval=True,
            missing_policy_info=True,
        )

    return ResolutionDecision(
        action="no_action",
        reason="Provided guidance based on the available company policies.",
        requires_approval=False,
    )


def build_support_graph(db: Session):
    """Build and compile the 5-stage LangGraph support workflow bound to a DB session."""

    # Stage 1: Intent Understanding
    def understand_intent_node(state: SupportState) -> dict[str, Any]:
        message = state["message"]
        history = state.get("conversation_history", [])
        prev_ctx = state.get("previous_context", {})
        provider_status = state.get("provider_status", "ok")
        events = list(state.get("workflow_events", []))

        model_used = "deterministic_fallback"
        try:
            prompt = (
                f"Prior conversation history:\n{_format_history(history)}\n\n"
                f"Previous tracked intent/category: {prev_ctx.get('intent', 'none')} / {prev_ctx.get('issue_category', 'none')}\n\n"
                f"Latest customer message:\n{message}"
            )
            result, model_used = invoke_structured_with_fallback(
                IntentResult,
                [("system", INTENT_SYSTEM_PROMPT), ("human", prompt)],
                temperature=0.0,
            )
        except ProviderUnavailableError as exc:
            logger.warning("LLM provider unconfigured during intent classification: %s", exc)
            provider_status = "provider_unavailable"
            result = _fallback_classify_intent(message, prev_ctx)
        except Exception as exc:
            logger.warning("LLM intent classification failed (%s); using fallback.", exc)
            provider_status = "provider_error"
            result = _fallback_classify_intent(message, prev_ctx)

        events.append(
            {
                "stage": "intent_understanding",
                "status": "completed",
                "summary": f"Classified as {result.issue_category} ({int(result.confidence * 100)}% confidence).",
                "details": {
                    "intent": result.intent,
                    "issue_category": result.issue_category,
                    "confidence": result.confidence,
                    "provider_status": provider_status,
                    "model_used": model_used,
                },
            }
        )
        return {
            "intent": result.intent,
            "issue_category": result.issue_category,
            "intent_confidence": result.confidence,
            "intent_summary": result.summary,
            "extracted_amount": result.extracted_amount,
            "extracted_reference": result.extracted_reference,
            "needs_clarification": result.needs_clarification,
            "clarification_question": result.clarification_question,
            "provider_status": provider_status,
            "workflow_events": events,
        }

    # Stage 2: Customer & Transaction Investigation
    def investigate_customer_node(state: SupportState) -> dict[str, Any]:
        customer_id = state["customer_id"]
        events = list(state.get("workflow_events", []))

        customer = lookup_customer_record(db, customer_id)
        if customer is None:
            events.append(
                {
                    "stage": "investigation",
                    "status": "failed",
                    "summary": f"No customer record found for ID '{customer_id}'.",
                    "details": {"customer_id": customer_id},
                }
            )
            return {
                "customer": None,
                "transactions": [],
                "prior_cases": [],
                "investigation_findings": {"customer_found": False},
                "investigation_summary": f"Customer '{customer_id}' was not found.",
                "error": "Customer not found",
                "workflow_events": events,
            }

        intent = (state.get("intent") or "unknown").lower()
        is_billing = intent in {"billing_issue", "refund_request"}
        transactions = lookup_customer_transactions(db, customer_id) if is_billing else []
        prior_cases = lookup_recent_cases(db, customer_id, limit=5)
        analysis = analyze_transactions(transactions)
        analysis["customer_found"] = True
        analysis["customer_status"] = customer["status"]

        summary_parts = [
            f"Customer {customer['name']} (status: {customer['status']}, plan: {customer['plan']}).",
        ]
        if is_billing:
            summary_parts.append(
                f"Reviewed {analysis['total_transactions']} billing record(s) ({analysis['completed_count']} completed, {analysis['pending_count']} pending, {analysis['failed_count']} failed)."
            )
            if analysis["has_duplicate_charges"]:
                summary_parts.append(
                    f"Detected {len(analysis['duplicate_groups'])} potential duplicate charge group(s) totaling ${analysis['recommended_duplicate_refund_amount']:.2f}."
                )
            elif analysis["separated_same_amount_groups"]:
                summary_parts.append(
                    "Found same-amount charges separated outside the duplicate window (likely separate cycles)."
                )
            else:
                summary_parts.append("No duplicate completed charges detected.")
        else:
            summary_parts.append(
                f"Account has {len(prior_cases)} prior support case(s). Evaluated context relevant to '{state.get('issue_category') or intent}'."
            )

        investigation_summary = " ".join(summary_parts)
        events.append(
            {
                "stage": "investigation",
                "status": "completed",
                "summary": investigation_summary,
                "details": {
                    "transaction_count": len(transactions),
                    "has_duplicate_charges": analysis["has_duplicate_charges"],
                    "recommended_refund_amount": analysis["recommended_duplicate_refund_amount"],
                },
            }
        )
        return {
            "customer": customer,
            "transactions": transactions,
            "prior_cases": prior_cases,
            "investigation_findings": analysis,
            "investigation_summary": investigation_summary,
            "error": None,
            "workflow_events": events,
        }

    # Stage 3: Policy Retrieval (RAG)
    def retrieve_policies_node(state: SupportState) -> dict[str, Any]:
        events = list(state.get("workflow_events", []))
        history_text = " ".join(
            m.get("content", "") for m in state.get("conversation_history", [])[-3:]
        )
        query = f"{state.get('issue_category', '')} {state.get('intent', '')} {state['message']} {history_text}".strip()
        policies = lookup_relevant_policies(db, query, limit=4)
        missing_policy_info = len(policies) == 0

        events.append(
            {
                "stage": "policy_retrieval",
                "status": "completed" if policies else "no_evidence",
                "summary": (
                    f"Retrieved {len(policies)} relevant policy chunk(s) from the Knowledge Base."
                    if policies
                    else "No matching policy documents found in the Knowledge Base."
                ),
                "details": {
                    "policy_titles": [p["title"] for p in policies],
                    "scores": [p["score"] for p in policies],
                },
            }
        )
        return {
            "policies": policies,
            "missing_policy_info": missing_policy_info,
            "workflow_events": events,
        }

    # Stage 4: Resolution Reasoning
    def reason_resolution_node(state: SupportState) -> dict[str, Any]:
        events = list(state.get("workflow_events", []))
        provider_status = state.get("provider_status", "ok")
        customer = state.get("customer")
        transactions = state.get("transactions", [])
        policies = state.get("policies", [])
        analysis = state.get("investigation_findings", {})
        history = state.get("conversation_history", [])

        policy_text = (
            "\n\n".join(
                f"[{p['title']} - {p.get('section') or p['category']} (score={p['score']})]\n{p['content']}"
                for p in policies
            )
            if policies
            else "NO APPLICABLE POLICY FOUND IN KNOWLEDGE BASE."
        )

        decision: ResolutionDecision
        model_used = "deterministic_fallback"
        if provider_status == "ok":
            try:
                prompt = (
                    f"Conversation history:\n{_format_history(history)}\n\n"
                    f"Latest customer message: {state['message']}\n"
                    f"Classified intent: {state.get('intent')} ({state.get('issue_category')})\n\n"
                    f"Customer record: {customer}\n\n"
                    f"Transaction history ({len(transactions)} total): {transactions[:15]}\n\n"
                    f"Deterministic duplicate/eligibility analysis: {analysis}\n\n"
                    f"Auto-refund threshold: ${get_settings().auto_refund_max_amount:.2f}\n\n"
                    f"Retrieved Policy Evidence:\n{policy_text}"
                )
                decision, model_used = invoke_structured_with_fallback(
                    ResolutionDecision,
                    [("system", REASONING_SYSTEM_PROMPT), ("human", prompt)],
                    temperature=0.0,
                )
            except ProviderUnavailableError:
                provider_status = "provider_unavailable"
                decision = _deterministic_propose_resolution(
                    intent=state.get("intent", "unknown"),
                    customer=customer,
                    analysis=analysis,
                    policies=policies,
                    message=state["message"],
                )
            except Exception as exc:
                logger.warning("LLM reasoning failed (%s); using deterministic proposal.", exc)
                provider_status = "provider_error"
                decision = _deterministic_propose_resolution(
                    intent=state.get("intent", "unknown"),
                    customer=customer,
                    analysis=analysis,
                    policies=policies,
                    message=state["message"],
                )
        else:
            decision = _deterministic_propose_resolution(
                intent=state.get("intent", "unknown"),
                customer=customer,
                analysis=analysis,
                policies=policies,
                message=state["message"],
            )

        events.append(
            {
                "stage": "resolution_reasoning",
                "status": "completed",
                "summary": f"Proposed action '{decision.action}' (requires_approval={decision.requires_approval}).",
                "details": {
                    "proposed_action": decision.action,
                    "proposed_refund_amount": decision.refund_amount,
                    "proposed_requires_approval": decision.requires_approval,
                    "provider_status": provider_status,
                    "model_used": model_used,
                },
            }
        )
        return {
            "proposed_action": decision.action,
            "proposed_reason": decision.reason,
            "proposed_refund_amount": decision.refund_amount,
            "proposed_target_tx_ids": decision.target_transaction_ids,
            "proposed_requires_approval": decision.requires_approval,
            "response_draft": decision.customer_response_draft,
            "suggested_actions": decision.suggested_actions,
            "missing_policy_info": decision.missing_policy_info or state.get("missing_policy_info", False),
            "provider_status": provider_status,
            "workflow_events": events,
        }

    # Stage 5: Deterministic Validation & Response Generation
    def validate_and_respond_node(state: SupportState) -> dict[str, Any]:
        events = list(state.get("workflow_events", []))
        customer = state.get("customer")
        transactions = state.get("transactions", [])
        policies = state.get("policies", [])
        analysis = state.get("investigation_findings", {})
        provider_status = state.get("provider_status", "ok")

        if customer is None:
            response_text, suggestions = _build_default_response(
                customer=None,
                decision=ResolutionDecision(
                    action="request_more_information",
                    reason="Customer record not found.",
                    requires_approval=False,
                ),
                analysis={},
                policies=[],
                provider_status=provider_status,
            )
            events.append(
                {
                    "stage": "validation_and_response",
                    "status": "completed",
                    "summary": "Case could not proceed because the customer record was not found.",
                    "details": {"final_status": "escalated"},
                }
            )
            return {
                "action": "request_more_information",
                "reason": "Customer record not found.",
                "refund_amount": None,
                "requires_approval": False,
                "status": "escalated",
                "final_response": response_text,
                "suggested_actions": suggestions,
                "execute_simulated_action": False,
                "workflow_events": events,
            }

        proposal = ResolutionDecision(
            action=state.get("proposed_action", "request_more_information"),
            reason=state.get("proposed_reason", ""),
            refund_amount=state.get("proposed_refund_amount"),
            target_transaction_ids=state.get("proposed_target_tx_ids", []),
            requires_approval=bool(state.get("proposed_requires_approval", False)),
            customer_response_draft=state.get("response_draft", ""),
            suggested_actions=state.get("suggested_actions", []),
            missing_policy_info=bool(state.get("missing_policy_info", False)),
        )
        validated = validate_resolution(
            proposal,
            customer=customer,
            transactions=transactions,
            policies=policies,
            analysis=analysis,
        )

        execute_simulated = False
        sim_details: dict[str, Any] | None = None

        if validated.action == "refund" and validated.requires_approval:
            case_status = "awaiting_approval"
        elif validated.action == "refund" and not validated.requires_approval:
            case_status = "resolved"
            execute_simulated = True
            sim_details = {
                "mode": "simulated",
                "action_type": "refund",
                "amount": validated.refund_amount,
                "transaction_ids": validated.target_transaction_ids,
                "note": "Simulated auto-approved refund; no real financial transaction occurred.",
            }
        elif validated.action == "escalate":
            case_status = "awaiting_approval" if validated.requires_approval else "escalated"
        elif validated.action in {"explain_billing", "no_action", "troubleshoot", "account_guidance"}:
            case_status = "resolved"
        else:
            case_status = "in_progress"

        # Prefer grounded LLM draft only when validated outcome matches proposed action
        if (
            validated.customer_response_draft
            and validated.action == proposal.action
            and validated.requires_approval == proposal.requires_approval
            and provider_status == "ok"
        ):
            final_response = validated.customer_response_draft
            if validated.action == "refund" and "simulated" not in final_response.lower():
                final_response += (
                    "\n\n*Note: Financial actions in this demo platform are simulated and "
                    "do not initiate real payment transfers.*"
                )
            suggestions = validated.suggested_actions or ["View case details", "Ask a follow-up question"]
        else:
            final_response, suggestions = _build_default_response(
                customer=customer,
                decision=validated,
                analysis=analysis,
                policies=policies,
                provider_status=provider_status,
            )

        events.append(
            {
                "stage": "validation_and_response",
                "status": "completed",
                "summary": (
                    f"Validated action='{validated.action}', status='{case_status}', "
                    f"requires_approval={validated.requires_approval}."
                ),
                "details": {
                    "action": validated.action,
                    "refund_amount": validated.refund_amount,
                    "requires_approval": validated.requires_approval,
                    "case_status": case_status,
                    "execute_simulated": execute_simulated,
                },
            }
        )

        return {
            "action": validated.action,
            "reason": validated.reason,
            "refund_amount": validated.refund_amount,
            "requires_approval": validated.requires_approval,
            "status": case_status,
            "final_response": final_response,
            "suggested_actions": suggestions,
            "execute_simulated_action": execute_simulated,
            "simulated_action_details": sim_details,
            "workflow_events": events,
        }

    def route_after_investigation(state: SupportState) -> str:
        return "validate_and_respond" if state.get("customer") is None else "retrieve_policies"

    builder = StateGraph(SupportState)
    builder.add_node("understand_intent", understand_intent_node)
    builder.add_node("investigate_customer", investigate_customer_node)
    builder.add_node("retrieve_policies", retrieve_policies_node)
    builder.add_node("reason_resolution", reason_resolution_node)
    builder.add_node("validate_and_respond", validate_and_respond_node)

    builder.add_edge(START, "understand_intent")
    builder.add_edge("understand_intent", "investigate_customer")
    builder.add_conditional_edges(
        "investigate_customer",
        route_after_investigation,
        {
            "validate_and_respond": "validate_and_respond",
            "retrieve_policies": "retrieve_policies",
        },
    )
    builder.add_edge("retrieve_policies", "reason_resolution")
    builder.add_edge("reason_resolution", "validate_and_respond")
    builder.add_edge("validate_and_respond", END)

    return builder.compile()
