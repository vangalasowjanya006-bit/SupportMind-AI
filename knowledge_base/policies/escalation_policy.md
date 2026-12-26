# Escalation Policy

**Policy ID:** POL-ESC-001  
**Version:** 2.0  
**Category:** Escalation & Human Review  

## 1. Mandatory Human Escalation
A support case **must** be escalated to a human administrator / support manager in any of the following situations:
- Proposed refund or credit exceeds **$100.00**.
- Policy evidence is missing, unavailable, or contradictory for the customer's request.
- The customer explicitly requests to speak with a human agent or disputes a previous decision.
- Suspected fraud, unauthorized account access, or legal/compliance claims.
- Account is in `suspended` or `closed` status while requesting billing or access exceptions.
- Automated resolution confidence is low or the issue category is `unknown`.

## 2. No Policy Fabrication Rule
If the Knowledge Base does not contain an applicable policy covering the customer's situation, the AI assistant **must not invent company rules or guarantee outcomes**. It must clearly state that policy guidance is unavailable and escalate the case for human review.

## 3. Human Approval Workflow
1. The AI assistant prepares a structured recommendation with supporting transaction and policy evidence.
2. Deterministic business rules validate the proposal and flag `requires_approval = true`.
3. A pending approval record is created and surfaced in the Admin Approval Queue.
4. An authorized administrator reviews the evidence and either **approves** or **rejects** the action with mandatory reviewer notes.
5. Every decision is permanently recorded in the audit trail with reviewer identity and timestamp.
