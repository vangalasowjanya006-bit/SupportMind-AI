"""Deterministic, idempotent seed script for 50 distinct synthetic customers & support cases.

STRICT SAFETY RULES:
- Clearly tags every inserted record with data_source='synthetic'.
- Uses reserved example domains (@example.com / @example.org) and fictional names only.
- NEVER creates fake payment transactions or fake admin approvals claiming a real admin acted.
- Preserves all existing real user accounts, cases, and knowledge-base documents.
- Safe to re-run repeatedly: skips existing IDs and inserts 0 duplicates.
"""

from datetime import datetime, timedelta, timezone
import json
from sqlalchemy import func, select

from app.database.session import get_session_factory
from app.models import (
    AiRecommendation,
    AuditEvent,
    Conversation,
    Customer,
    Message,
    Notification,
    SupportCase,
    User,
    WorkflowEvent,
)

# 50 distinct fictional customer names & plans
_CUSTOMERS = [
    ("Aarav Mehta", "Pro Monthly", "active"),
    ("Hannah Brooks", "Enterprise", "active"),
    ("Liam O'Connor", "Standard", "active"),
    ("Priya Nair", "Pro Annual", "active"),
    ("Diego Morales", "Standard", "active"),
    ("Mei-Ling Zhou", "Pro Monthly", "active"),
    ("Noah Lindqvist", "Enterprise", "active"),
    ("Fatima Al-Mansoor", "Standard", "active"),
    ("Caleb Jenkins", "Pro Annual", "active"),
    ("Ananya Iyer", "Standard", "active"),
    ("Mateo Silva", "Pro Monthly", "active"),
    ("Sofia Rossi", "Enterprise", "active"),
    ("Kofi Mensah", "Standard", "active"),
    ("Chloe Dubois", "Pro Annual", "active"),
    ("Rohan Kulkarni", "Standard", "active"),
    ("Yuki Tanaka", "Pro Monthly", "active"),
    ("Elena Petrova", "Enterprise", "active"),
    ("Samuel Adeyemi", "Standard", "active"),
    ("Nadia Haddad", "Pro Annual", "active"),
    ("Owen Gallagher", "Standard", "inactive"),
    ("Ishita Sharma", "Pro Monthly", "active"),
    ("Lucas Bergstrom", "Enterprise", "active"),
    ("Zara Hussain", "Standard", "active"),
    ("Gabriel Costa", "Pro Annual", "active"),
    ("Grace Kim", "Standard", "active"),
    ("Arjun Verma", "Pro Monthly", "active"),
    ("Claire Bennett", "Enterprise", "active"),
    ("Tariq Rahman", "Standard", "active"),
    ("Maya Patel", "Pro Annual", "active"),
    ("Daniel Novak", "Standard", "active"),
    ("Amara Okafor", "Pro Monthly", "active"),
    ("Ethan Park", "Enterprise", "active"),
    ("Leila Farooq", "Standard", "active"),
    ("Victor Alvarez", "Pro Annual", "active"),
    ("Sneha Reddy", "Standard", "active"),
    ("Benjamin Wright", "Pro Monthly", "active"),
    ("Sora Takahashi", "Enterprise", "active"),
    ("Olivia Carter", "Standard", "inactive"),
    ("Karan Malhotra", "Pro Annual", "active"),
    ("Ines Ferreira", "Standard", "active"),
    ("Jacob Rivera", "Pro Monthly", "active"),
    ("Amina Diallo", "Enterprise", "active"),
    ("Ryan Murphy", "Standard", "active"),
    ("Divya Menon", "Pro Annual", "active"),
    ("Henry Foster", "Standard", "active"),
    ("Tessa Van Dijk", "Pro Monthly", "active"),
    ("Nikhil Joshi", "Enterprise", "active"),
    ("Ruby Thompson", "Standard", "active"),
    ("Omar Siddiqui", "Pro Annual", "active"),
    ("Freya Holm", "Standard", "active"),
]

# 50 distinct realistic support cases across all 11 required categories:
# (category, issue_type, title, description, priority, status, root_cause, rec_type, rec_action, policy_ref, risk_list, uncertainty)
_CASE_TEMPLATES = [
    # Account access (5)
    ("Account Access", "Role Permission Issue", "Team workspace hidden after role update", "After our manager moved me from Viewer to Editor, the shared workspace tab disappeared completely and I see a 403 notice when opening bookmarked reports.", "high", "open", "Session JWT claims may not have refreshed after role assignment change.", "request_more_information", "account_guidance", "Account Policy", ["Delayed team productivity"], "Requires verifying last sign-out timestamp and role propagation logs."),
    ("Account Access", "Account Locked", "Account locked after switching office VPN", "My account was automatically locked with a suspicious activity warning right after I connected via our corporate VPN in Frankfurt.", "urgent", "in_progress", "Automated geo-velocity rule likely flagged the VPN exit IP.", "escalate_for_human_review", "escalate", "Account Policy", ["Potential false positive lockout", "Security verification required"], "Needs identity check before lifting security lock."),
    ("Account Access", "MFA Recovery", "Lost authenticator device after phone upgrade", "I replaced my phone and no longer have access to the authenticator app codes. I still have access to my registered email and backup phone number.", "high", "awaiting_approval", "Device migration without exporting TOTP recovery seeds.", "escalate_for_human_review", "escalate", "Account Policy", ["Account takeover risk if reset without verification"], "MFA reset strictly requires admin verification under Account Policy."),
    ("Account Access", "SSO Configuration", "SAML login loops back to sign-in screen", "Users from our Okta tenant are redirected back to the login page immediately after completing SAML assertion verification.", "high", "open", "Possible clock skew or mismatched ACS callback URL in tenant settings.", "request_more_information", "troubleshoot", "Technical Support Policy", ["Multiple tenant users affected"], "Need exact SAML error code or timestamp from an affected login attempt."),
    ("Account Access", "Deactivated Account", "Request to reactivate paused seasonal account", "Our team paused our Standard account over the summer and now needs it reactivated with our previous saved tickets intact.", "normal", "resolved", "Planned account suspension pending manual reactivation.", "recommend_approval", "account_guidance", "Account Policy", [], "Low risk; verify account owner identity before reactivation."),

    # Login problems (5)
    ("Login Problems", "Invalid Credentials", "Keep getting invalid password error after updating", "I updated my password twenty minutes ago, cleared cookies, and still receive invalid credentials when signing in via Chrome on Windows.", "normal", "open", "Browser autofill may be submitting the previously cached password.", "no_action_required", "troubleshoot", "Account Policy", [], "Confirm whether incognito login succeeds without autofill."),
    ("Login Problems", "Session Timeout", "Logged out repeatedly every five minutes", "While reviewing support tickets, my session expires roughly every five minutes and forces me to sign in again mid-reply.", "high", "in_progress", "Token refresh check or local clock drift interrupting session persistence.", "request_more_information", "troubleshoot", "Technical Support Policy", ["Interrupted agent workflow"], "Need browser version and console network status for refresh request."),
    ("Login Problems", "Browser Compatibility", "Sign-in button unresponsive on Safari 18", "Clicking Sign In on Safari 18 produces no spinner and no network call, though the same account logs in cleanly on Firefox.", "normal", "waiting_for_customer", "Client-side validation or Safari strict storage policy conflict.", "request_more_information", "troubleshoot", "Technical Support Policy", [], "Awaiting Safari console error screenshot from customer."),
    ("Login Problems", "Email Case Sensitivity", "Cannot log in with capitalized email address", "On mobile, the keyboard auto-capitalizes the first letter of my email address and the portal rejects my login attempt.", "low", "resolved", "Input normalization missing lowercase trim on client/server edge.", "no_action_required", "troubleshoot", "Account Policy", [], "Workaround available; recommend lowercase normalization patch."),
    ("Login Problems", "Corporate Firewall", "Login fails only on office Wi-Fi network", "From home broadband the portal loads fine, but at the office the authentication request times out after 10 seconds.", "normal", "open", "Corporate proxy or firewall rule blocking API endpoint or WebSocket path.", "no_action_required", "troubleshoot", "Technical Support Policy", [], "Provide outbound allowlist domain requirements to customer IT."),

    # Password reset (4)
    ("Password Reset", "Reset Email Missing", "Password reset link never arrives in inbox", "I requested a password reset three times over the past hour and checked spam/junk folders, yet no email has arrived.", "high", "open", "Corporate mail filter quarantine or outbound SMTP bounce.", "request_more_information", "account_guidance", "Account Policy", ["Blocked account access"], "Verify exact registered email spelling and mail server bounce logs."),
    ("Password Reset", "Expired Link", "Reset token immediately reports expired", "The password reset link arrives within seconds, but clicking it always displays 'Link expired or already used'.", "normal", "in_progress", "Email link-scanner prefetching may be consuming single-use reset tokens.", "recommend_approval", "troubleshoot", "Account Policy", [], "Advise copying URL into incognito or switching to POST-confirmed reset."),
    ("Password Reset", "Policy Rejection", "New strong password rejected without reason", "I entered a 16-character passphrase with numbers and symbols, and the reset form displays a generic validation failure.", "low", "resolved", "Undocumented special character restriction or client validation bug.", "no_action_required", "troubleshoot", "Account Policy", [], "Clear password criteria displayed in reset instructions."),
    ("Password Reset", "Wrong Reset Email", "Need reset sent to updated work email", "I left my previous company and can no longer open the old inbox tied to my account, so I cannot complete self-service password reset.", "high", "awaiting_approval", "Email address change required without active session.", "escalate_for_human_review", "escalate", "Account Policy", ["Identity verification required"], "Requires manual ownership verification before updating recovery email."),

    # Technical issues (6)
    ("Technical Issues", "Export Failure", "CSV case export truncates rows after 50 entries", "Whenever I export our team's case history to CSV, the file cuts off cleanly at row 50 instead of including all matching records.", "normal", "open", "Export query likely inherits default pagination limit.", "recommend_approval", "troubleshoot", "Technical Support Policy", [], "Engineering review needed for streaming export endpoint."),
    ("Technical Issues", "Slow Performance", "Case list takes over 8 seconds to load", "Opening the My Support Cases screen has slowed noticeably since Monday and sometimes shows a blank card before rows appear.", "high", "in_progress", "Missing index or uncached aggregate query under higher load.", "request_more_information", "troubleshoot", "Technical Support Policy", ["Degraded user experience"], "Need approximate time window and browser network timings."),
    ("Technical Issues", "Notification Bug", "Read notifications reappear as unread after refresh", "I clicked Mark all as read, saw the badge disappear, and after reloading the tab the same notifications showed unread again.", "normal", "resolved", "Frontend optimistic update may not await API confirmation before refresh.", "no_action_required", "troubleshoot", "Technical Support Policy", [], "Verify API response status for mark-all-read endpoint."),
    ("Technical Issues", "Mobile Layout", "Reply composer overlaps footer on small phones", "On an iPhone SE viewport, the reply text box extends slightly past the right edge of the case details card.", "low", "open", "Missing responsive wrapping or min-width constraint on flex child.", "no_action_required", "troubleshoot", "Technical Support Policy", [], "Log minor UI defect for next responsive polish pass."),
    ("Technical Issues", "Search Accuracy", "Exact case ID search returns unrelated tickets", "Typing an exact case ID into the search bar returns three tickets instead of jumping directly to the matching record.", "normal", "waiting_for_customer", "Substring matching against message bodies includes referenced ticket IDs.", "no_action_required", "troubleshoot", "Technical Support Policy", [], "Confirm whether customer expects exact-ID match prioritization."),
    ("Technical Issues", "API Integration", "Webhook retries fail with TLS handshake warning", "Our internal monitoring endpoint sees repeated TLS reset alerts whenever your status notification fires.", "high", "open", "TLS version mismatch or intermediate certificate chain missing on target host.", "request_more_information", "troubleshoot", "Technical Support Policy", ["Missed automated status alerts"], "Request endpoint TLS version and certificate chain summary."),

    # Subscription enquiries (4)
    ("Subscription Enquiries", "Plan Upgrade", "Difference between Pro Monthly and Pro Annual", "We want to move twelve agents from Standard to Pro but need to confirm whether annual plans include priority SLA handling and rollover seats.", "normal", "resolved", "Customer evaluating commercial plan options.", "no_action_required", "account_guidance", "Billing Policy", [], "Standard policy guidance answers the inquiry."),
    ("Subscription Enquiries", "Seat Expansion", "Adding 5 temporary seats for seasonal support", "During Q1 peak volume we need five extra agent seats for two months without committing to a full-year seat increase.", "normal", "open", "Flexible seat licensing enquiry.", "recommend_approval", "account_guidance", "Billing Policy", [], "Requires confirming monthly add-on seat terms."),
    ("Subscription Enquiries", "Renewal Date", "Clarification on upcoming renewal date", "Our finance team noticed two different renewal dates in internal notes and wants confirmation of the official renewal schedule for our account.", "low", "resolved", "Internal confusion between trial end and annual cycle start.", "no_action_required", "explain_billing", "Billing Policy", [], "Provide verified account cycle dates from record."),
    ("Subscription Enquiries", "Downgrade Impact", "Will downgrading delete historical support threads?", "If we switch from Enterprise back to Standard next cycle, will we lose access to archived cases and AI analysis summaries?", "normal", "open", "Data retention policy question before plan change.", "no_action_required", "account_guidance", "Account Policy", [], "Clarify retention rules clearly; no account mutation needed."),

    # Billing support (5)
    ("Billing Support", "Invoice Formatting", "Need company tax ID added to monthly invoices", "Our accounting department requires our VAT registration number printed on all future invoices before releasing approval.", "normal", "open", "Missing optional tax metadata field on billing profile.", "request_more_information", "explain_billing", "Billing Policy", [], "Request exact legal entity name and tax ID number."),
    ("Billing Support", "Duplicate Statement Line", "Why does one pending hold appear alongside a charge?", "I noticed one settled line and one pending line for the same plan fee in my banking app this morning and want to verify whether both will settle.", "high", "in_progress", "Temporary authorization hold pending bank clearance (not automatically a duplicate).", "no_action_required", "explain_billing", "Billing Policy", ["Customer concern over double charge"], "No payment transaction stored locally; explain hold policy clearly and request statement reference if settled."),
    ("Billing Support", "Billing Contact Change", "Send future statements to accounts payable alias", "Please update our invoice recipient to our accounts payable group address rather than the individual project lead.", "low", "resolved", "Administrative contact routing update.", "no_action_required", "account_guidance", "Billing Policy", [], "Confirm new email address belongs to authorized organization domain."),
    ("Billing Support", "Quote Request", "Formal quote needed for university procurement", "Our campus IT procurement portal requires a written PDF quotation referencing Pro Annual pricing before issuing a purchase order.", "normal", "awaiting_approval", "Procurement documentation request outside self-service flow.", "escalate_for_human_review", "escalate", "Billing Policy", [], "Route to admin for official quotation approval."),
    ("Billing Support", "Unexpected Fee Query", "Explanation of plan tier adjustment notice", "We received a notice referencing an adjusted renewal tier next quarter and would like a clear breakdown of what triggered the change.", "high", "open", "Tier threshold change or legacy plan sunset communication.", "request_more_information", "explain_billing", "Billing Policy", ["Churn risk if unexplained"], "Retrieve notice reference ID from customer."),

    # Refund-related complaints (5)
    ("Refund-Related Complaints", "Renewal Refund Request", "Requested refund after forgetting to cancel renewal", "Our team stopped using the sandbox environment three days before renewal, forgot to disable auto-renewal, and is asking for policy review.", "high", "awaiting_approval", "Renewal processed before cancellation notice.", "escalate_for_human_review", "escalate", "Refund Policy", ["No local payment record to verify charge", "Discretionary exception requires admin review"], "Human admin decision required; do not auto-approve."),
    ("Refund-Related Complaints", "Duplicate Charge Claim", "Claiming double subscription charge on monthly plan", "I believe I was charged twice on the same afternoon for my monthly subscription and want confirmation of refund eligibility.", "high", "awaiting_approval", "Unverified duplicate-billing claim requiring evidence check.", "request_more_information", "request_more_information", "Refund Policy", ["Zero matching local transactions stored"], "Clearly state that claim is unverified and request receipt/reference."),
    ("Refund-Related Complaints", "Service Outage Credit", "Requesting partial credit for Tuesday downtime", "Our team could not access the admin inbox for roughly four hours on Tuesday and wants to know if SLA service credits apply.", "normal", "open", "Potential SLA breach eligibility review.", "escalate_for_human_review", "escalate", "Escalation Policy", ["Potential SLA credit obligation"], "Confirm incident logs duration before recommending credit."),
    ("Refund-Related Complaints", "Cancelled Plan Follow-Up", "Status check on previously discussed cancellation credit", "Last week an agent mentioned checking refund eligibility for our cancelled pilot; I have not received a status update yet.", "normal", "waiting_for_customer", "Follow-up enquiry without linked reference number.", "request_more_information", "request_more_information", "Refund Policy", [], "Request prior ticket reference or written confirmation date."),
    ("Refund-Related Complaints", "Annual Plan Withdrawal", "Considering early exit within first 14 days", "We purchased the annual tier ten days ago, realized a key feature is missing, and want to understand our refund eligibility window.", "high", "open", "Potential cooling-off window eligibility under Refund Policy.", "escalate_for_human_review", "escalate", "Refund Policy", ["High-value annual plan retention risk"], "Admin must verify exact purchase date and policy cutoff."),

    # Product or service complaints (4)
    ("Product or Service Complaints", "AI Quality Feedback", "AI Assistant gave overly generic answer for SSO", "When I asked the AI Assistant about SAML setup steps, it replied with general login advice instead of citing our technical guide.", "normal", "open", "Knowledge base lacks detailed SSO configuration section for RAG retrieval.", "no_action_required", "troubleshoot", "Technical Support Policy", ["Knowledge gap affecting self-service quality"], "Recommend uploading an SSO troubleshooting guide to Knowledge Base."),
    ("Product or Service Complaints", "Response Delay", "Waited three business days without ticket reply", "I submitted a high-priority ticket on Wednesday and have only received automated status text with no human follow-up.", "high", "in_progress", "SLA routing delay or unassigned queue backlog.", "escalate_for_human_review", "escalate", "Escalation Policy", ["SLA breach risk", "Dissatisfied customer"], "Escalate to team lead for immediate assignment and apology."),
    ("Product or Service Complaints", "Feature Gap", "Missing bulk assignment action in Support Inbox", "Triaging twenty morning tickets one by one takes too long without checkboxes for bulk status or agent assignment.", "low", "closed", "Product enhancement suggestion rather than defect.", "no_action_required", "no_action", "General Policy", [], "Acknowledge feedback and log in product backlog."),
    ("Product or Service Complaints", "Documentation Mismatch", "Help center mentions button that was renamed", "The onboarding guide tells customers to click 'Open Ticket', whereas the dashboard button now reads 'Create Support Case'.", "low", "resolved", "Outdated UI label reference inside uploaded FAQ document.", "recommend_approval", "no_action", "Technical Support Policy", [], "Update FAQ document and re-index in pgvector."),

    # Delivery or service delays (4)
    ("Delivery or Service Delays", "Onboarding Delay", "Scheduled onboarding walkthrough link never sent", "Our implementation kickoff was booked for Thursday morning, yet we still have not received the calendar invite or prep checklist.", "high", "in_progress", "Manual onboarding scheduling handoff gap.", "escalate_for_human_review", "escalate", "Escalation Policy", ["Delayed enterprise onboarding"], "Assign onboarding lead and send updated schedule immediately."),
    ("Delivery or Service Delays", "Report Generation Delay", "Monthly analytics PDF stuck in queued state", "I requested our quarterly summary export yesterday afternoon and the status still indicates generating with no download link.", "normal", "open", "Background export worker timeout or stuck job flag.", "request_more_information", "troubleshoot", "Technical Support Policy", [], "Collect job timestamp and report filter parameters."),
    ("Delivery or Service Delays", "Verification Turnaround", "Document review taking longer than stated 24 hours", "We uploaded our business verification packet 48 hours ago and our workspace still shows pending verification.", "high", "awaiting_approval", "Backlog in manual verification queue.", "escalate_for_human_review", "escalate", "Account Policy", ["Delayed go-live milestone"], "Prioritize admin review of verification packet."),
    ("Delivery or Service Delays", "Webhook Delivery Lag", "Case update alerts arriving 40 minutes late", "Automated email and webhook notifications for resolved tickets started arriving roughly forty minutes after status changes.", "normal", "waiting_for_customer", "Queue backlog or downstream mail relay throttling.", "request_more_information", "troubleshoot", "Technical Support Policy", [], "Need two example case IDs and exact UTC timestamps."),

    # Account verification (4)
    ("Account Verification", "Domain Verification", "DNS TXT record added but portal still unverified", "We added the requested TXT verification record to our DNS zone three hours ago and dig confirms it resolves publicly.", "normal", "open", "TTL caching delay or subdomain mismatch.", "no_action_required", "troubleshoot", "Account Policy", [], "Confirm record host name matches root domain precisely."),
    ("Account Verification", "Student/Academic Status", "Submitting university email for academic discount", "I registered with a personal address and would like to verify my `.edu` university email for final-year project access.", "low", "resolved", "Standard academic verification workflow.", "recommend_approval", "account_guidance", "Account Policy", [], "Confirm verification link sent to institutional domain."),
    ("Account Verification", "Name Change Request", "Updating legal name on account after marriage", "I need my profile display name and verification records updated cleanly without disrupting my existing ticket history.", "normal", "in_progress", "Standard identity metadata update.", "recommend_approval", "account_guidance", "Account Policy", [], "Apply display name change and record audit entry."),
    ("Account Verification", "Duplicate Profile Merge", "Created two accounts by mistake with work emails", "I accidentally signed up under both an alias and my primary email and want older tickets linked to my main profile.", "normal", "awaiting_approval", "Account consolidation request requiring admin review.", "escalate_for_human_review", "escalate", "Account Policy", ["Data integrity risk if merged incorrectly"], "Verify ownership of both emails before manual merge."),

    # General enquiries (4)
    ("General Enquiries", "Security Compliance", "Where can we find your data handling summary?", "Before piloting this tool with our student club, our faculty advisor asked for a summary of how messages and embeddings are stored.", "normal", "resolved", "Information request about privacy and storage architecture.", "no_action_required", "account_guidance", "Account Policy", [], "Provide documentation summary on PostgreSQL & secret isolation."),
    ("General Enquiries", "Operating Hours", "What are live support hours during holidays?", "We are launching a campus event over the weekend and want to know how quickly urgent cases are reviewed outside business hours.", "low", "resolved", "General support SLA timing question.", "no_action_required", "account_guidance", "Escalation Policy", [], "Share standard escalation window from policy."),
    ("General Enquiries", "API Rate Limits", "Are there rate limits on AI Assistant messages?", "We expect around 40 concurrent testers during our demo day and want to check whether Gemini fallback handles bursts safely.", "normal", "open", "Capacity and fallback enquiry.", "no_action_required", "troubleshoot", "Technical Support Policy", [], "Explain configured timeout and fallback model behavior."),
    ("General Enquiries", "Demo Walkthrough", "How do admins approve vs override AI insights?", "I am preparing training notes for new reviewers and want confirmation of what happens when an admin rejects an AI recommendation.", "low", "closed", "Product workflow explanation request.", "no_action_required", "no_action", "Escalation Policy", [], "Share decision workflow steps clearly."),
]


def seed_synthetic_data() -> dict:
    SessionLocal = get_session_factory()
    now = datetime.now(timezone.utc)
    created = {
        "customers": 0,
        "support_cases": 0,
        "conversations": 0,
        "messages": 0,
        "ai_recommendations": 0,
        "notifications": 0,
        "workflow_events": 0,
        "audit_events": 0,
    }

    with SessionLocal() as db:
        admin_user = db.scalar(select(User).where(User.role == "admin").order_by(User.id.asc()))
        admin_user_id = admin_user.user_id if admin_user else None

        # 1. Insert 50 synthetic customers
        cust_ids: list[str] = []
        for idx, (name, plan, status) in enumerate(_CUSTOMERS, start=1):
            cid = f"SYN-C{idx:03d}"
            cust_ids.append(cid)
            if db.scalar(select(Customer).where(Customer.customer_id == cid)) is not None:
                continue
            domain = "example.com" if idx % 2 == 1 else "example.org"
            slug = name.lower().replace(" ", ".").replace("'", "").replace("-", "")
            email = f"{slug}.{idx:02d}@{domain}"
            created_at = now - timedelta(days=92 - idx, hours=(idx * 3) % 24)
            db.add(
                Customer(
                    customer_id=cid,
                    name=name,
                    email=email,
                    plan=plan,
                    status=status,
                    data_source="synthetic",
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
            created["customers"] += 1
        db.flush()

        # 2. Insert 50 distinct support cases, conversations, messages, AI recommendations, events
        for idx, tpl in enumerate(_CASE_TEMPLATES, start=1):
            (
                category,
                issue_type,
                title,
                description,
                priority,
                status,
                root_cause,
                rec_type,
                rec_action,
                policy_ref,
                risks,
                uncertainty,
            ) = tpl
            cid = cust_ids[idx - 1]
            case_id = f"SYN-CASE-{idx:03d}"
            conv_id = f"SYN-CONV-{idx:03d}"
            rec_id = f"SYN-REC-{idx:03d}"

            case_created = now - timedelta(days=max(1, 78 - int(idx * 1.4)), hours=(idx * 5) % 24)
            case_updated = case_created + timedelta(hours=2 + (idx % 18))
            resolved_at = (
                case_created + timedelta(hours=4 + (idx % 40))
                if status in {"resolved", "closed"}
                else None
            )

            # Conversation (45 linked to cases for realistic mix inside 30-50 range)
            has_conv = idx <= 45
            if has_conv and db.scalar(select(Conversation).where(Conversation.conversation_id == conv_id)) is None:
                db.add(
                    Conversation(
                        conversation_id=conv_id,
                        customer_id=cid,
                        title=title,
                        status="active" if status not in {"resolved", "closed"} else "closed",
                        data_source="synthetic",
                        context_json=json.dumps({"issue_category": category, "synthetic_demo": True}),
                        created_at=case_created,
                        updated_at=case_updated,
                    )
                )
                created["conversations"] += 1
                db.flush()

            # Support case
            if db.scalar(select(SupportCase).where(SupportCase.case_id == case_id)) is None:
                db.add(
                    SupportCase(
                        case_id=case_id,
                        customer_id=cid,
                        conversation_id=conv_id if has_conv else None,
                        title=title,
                        message=description,
                        status=status,
                        priority=priority,
                        issue_category=category,
                        issue_type=issue_type,
                        data_source="synthetic",
                        intent=category.lower().replace(" ", "_").replace("-", "_"),
                        intent_confidence=round(0.76 + (idx % 20) * 0.01, 2),
                        action=rec_action,
                        reason=root_cause,
                        investigation_summary=f"[Synthetic Demo Analysis] {root_cause}",
                        policy_sources_json=json.dumps([{"title": policy_ref, "category": category, "snippet": f"Referenced {policy_ref} for demo evaluation."}]),
                        evidence_json=json.dumps({"synthetic_demo": True, "policy_checked": policy_ref}),
                        requires_approval=(status == "awaiting_approval"),
                        resolution_note=(
                            f"Synthetic demo resolution summary: {root_cause} Policy guidance ({policy_ref}) shared with customer."
                            if status in {"resolved", "closed"}
                            else None
                        ),
                        resolved_at=resolved_at,
                        created_at=case_created,
                        updated_at=case_updated,
                    )
                )
                created["support_cases"] += 1
                db.flush()

            # Messages (3–4 messages per conversation → ~145–160 total)
            if has_conv:
                m1 = f"SYN-MSG-{idx:03d}-1"
                if db.scalar(select(Message).where(Message.message_id == m1)) is None:
                    db.add(
                        Message(
                            message_id=m1,
                            conversation_id=conv_id,
                            case_id=case_id,
                            sender_role="customer",
                            content=description,
                            data_source="synthetic",
                            metadata_json=json.dumps({"synthetic_demo": True}),
                            created_at=case_created,
                        )
                    )
                    created["messages"] += 1

                m2 = f"SYN-MSG-{idx:03d}-2"
                if db.scalar(select(Message).where(Message.message_id == m2)) is None:
                    db.add(
                        Message(
                            message_id=m2,
                            conversation_id=conv_id,
                            case_id=case_id,
                            sender_role="assistant",
                            content=(
                                f"Thank you for sharing these details about **{issue_type}**. "
                                f"I have logged your report under **{category}** and referenced our **{policy_ref}**. "
                                f"Preliminary assessment: {root_cause}"
                            ),
                            data_source="synthetic",
                            metadata_json=json.dumps({"synthetic_demo": True, "mode": "case_assistant"}),
                            created_at=case_created + timedelta(minutes=2),
                        )
                    )
                    created["messages"] += 1

                m3 = f"SYN-MSG-{idx:03d}-3"
                if db.scalar(select(Message).where(Message.message_id == m3)) is None:
                    follow = (
                        "Appreciate the quick check — please let me know what information you need next."
                        if status in {"open", "in_progress", "waiting_for_customer", "awaiting_approval"}
                        else "That explains the issue clearly, thank you for resolving this!"
                    )
                    db.add(
                        Message(
                            message_id=m3,
                            conversation_id=conv_id,
                            case_id=case_id,
                            sender_role="customer",
                            content=follow,
                            data_source="synthetic",
                            metadata_json=json.dumps({"synthetic_demo": True}),
                            created_at=case_created + timedelta(hours=1),
                        )
                    )
                    created["messages"] += 1

                if idx % 3 == 0:
                    m4 = f"SYN-MSG-{idx:03d}-4"
                    if db.scalar(select(Message).where(Message.message_id == m4)) is None:
                        db.add(
                            Message(
                                message_id=m4,
                                conversation_id=conv_id,
                                case_id=case_id,
                                sender_role="system",
                                content=f"Synthetic demo ticket status set to '{status}'.",
                                data_source="synthetic",
                                metadata_json=json.dumps({"synthetic_demo": True}),
                                created_at=case_updated,
                            )
                        )
                        created["messages"] += 1

            # AI Recommendation (50 distinct structured analyses, ALL marked pending_review & data_source='synthetic' — NO fake admin approvals!)
            if db.scalar(select(AiRecommendation).where(AiRecommendation.recommendation_id == rec_id)) is None:
                verified_facts = [
                    f"Synthetic customer profile {cid} exists in PostgreSQL.",
                    f"Case {case_id} categorized as {category} ({issue_type}).",
                    f"Referenced policy guide: {policy_ref}.",
                ]
                claims = [f"Customer reports: \"{description[:180]}\""]
                missing = (
                    ["Supporting logs, screenshot, or verification artifact not yet attached."]
                    if rec_type in {"request_more_information", "escalate_for_human_review"}
                    else []
                )
                db.add(
                    AiRecommendation(
                        recommendation_id=rec_id,
                        case_id=case_id,
                        recommendation_type=rec_type,
                        recommended_action=rec_action,
                        complaint_summary=title,
                        predicted_category=category,
                        priority_classification=priority,
                        root_cause_analysis=root_cause,
                        risk_indicators_json=json.dumps(risks),
                        uncertainty_note=uncertainty,
                        confidence=round(0.72 + (idx % 24) * 0.01, 2),
                        reasoning=f"{root_cause} Recommended action '{rec_action}' grounded in {policy_ref}. (Synthetic demo analysis — requires admin review.)",
                        verified_facts_json=json.dumps(verified_facts),
                        customer_claims_json=json.dumps(claims),
                        missing_information_json=json.dumps(missing),
                        policy_sources_json=json.dumps([{"title": policy_ref, "category": category}]),
                        suggested_reply=(
                            f"Hello, we reviewed your {category.lower()} request regarding '{title}'. "
                            f"Based on our {policy_ref}, our team notes: {root_cause}"
                        ),
                        model_used="synthetic_seed:demo_v1",
                        status="pending_review",
                        data_source="synthetic",
                        created_at=case_created + timedelta(minutes=3),
                    )
                )
                created["ai_recommendations"] += 1

            # Workflow event (1 per case)
            wf_exists = db.scalar(
                select(WorkflowEvent).where(
                    WorkflowEvent.case_id == case_id,
                    WorkflowEvent.stage == "synthetic_case_analysis",
                )
            )
            if wf_exists is None:
                db.add(
                    WorkflowEvent(
                        case_id=case_id,
                        stage="synthetic_case_analysis",
                        status="completed",
                        summary=f"Synthetic demo analysis generated recommendation ({rec_type}).",
                        details_json=json.dumps({"data_source": "synthetic", "recommendation_id": rec_id}),
                        created_at=case_created + timedelta(minutes=3),
                    )
                )
                created["workflow_events"] += 1

            # Audit event (1 per case)
            aud_exists = db.scalar(
                select(AuditEvent).where(
                    AuditEvent.case_id == case_id,
                    AuditEvent.event_type == "synthetic_demo_seeded",
                )
            )
            if aud_exists is None:
                db.add(
                    AuditEvent(
                        case_id=case_id,
                        actor="seed_synthetic_script",
                        actor_role="system",
                        event_type="synthetic_demo_seeded",
                        details_json=json.dumps({"data_source": "synthetic", "category": category, "priority": priority}),
                        created_at=case_created,
                    )
                )
                created["audit_events"] += 1

            # Notification (linked to admin user for awaiting_approval / high / urgent or every case)
            if admin_user_id:
                ntf_id = f"SYN-NTF-{idx:03d}"
                if db.scalar(select(Notification).where(Notification.notification_id == ntf_id)) is None:
                    db.add(
                        Notification(
                            notification_id=ntf_id,
                            user_id=admin_user_id,
                            customer_id=cid,
                            case_id=case_id,
                            title=f"[Demo] {priority.upper()} case: {title[:60]}",
                            message=f"Synthetic demo case {case_id} ({category}) has AI recommendation {rec_id} ready for review.",
                            notification_type="ai_recommendation" if status == "awaiting_approval" else "case_update",
                            data_source="synthetic",
                            is_read=(status in {"resolved", "closed"}),
                            created_at=case_created + timedelta(minutes=4),
                        )
                    )
                    created["notifications"] += 1

        db.commit()

        totals = {
            "customers_synthetic": db.scalar(select(func.count(Customer.id)).where(Customer.data_source == "synthetic")),
            "cases_synthetic": db.scalar(select(func.count(SupportCase.id)).where(SupportCase.data_source == "synthetic")),
            "conversations_synthetic": db.scalar(select(func.count(Conversation.id)).where(Conversation.data_source == "synthetic")),
            "messages_synthetic": db.scalar(select(func.count(Message.id)).where(Message.data_source == "synthetic")),
            "recommendations_synthetic": db.scalar(select(func.count(AiRecommendation.id)).where(AiRecommendation.data_source == "synthetic")),
            "notifications_synthetic": db.scalar(select(func.count(Notification.id)).where(Notification.data_source == "synthetic")),
        }

    return {"inserted": created, "totals": totals}


if __name__ == "__main__":
    result = seed_synthetic_data()
    print(json.dumps(result, indent=2))
