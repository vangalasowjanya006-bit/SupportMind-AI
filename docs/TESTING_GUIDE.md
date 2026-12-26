# SupportMindAI — Financial Customer Support Testing Guide

A step-by-step, beginner-friendly guide for manually testing the **SupportMindAI Financial Customer Support Platform** using the actual synthetic financial records currently seeded in PostgreSQL (`supportmind_ai`).

---

## 1. Platform Overview

SupportMindAI is an AI-powered **Financial Customer Support & Decision Assistance Platform** built around one core workflow:

**Customer raises a financial support issue → AI analyzes evidence & policies → Admin reviews the recommendation inside the same case → Admin makes the final decision → Case updates or resolves → Customer receives important notifications.**

> **Important Safety Note:** This guide uses **synthetic demonstration records only** (`FIN-C001`–`FIN-C050`, `FIN-ACC-*`, `FIN-TX-*`, `FIN-LN-*`, `FIN-CASE-*`). No real personal data, real bank accounts, or live payment rails are involved.

---

## 2. Quick Access & Environment Setup

| Item | Value / Location |
| --- | --- |
| **Local Application URL** | `http://localhost:3000` |
| **Login Page** | `http://localhost:3000/login` |
| **Customer Portal (5 sections)** | Dashboard (`/dashboard`), My Support Cases (`/cases`), AI Assistant (`/assistant`), Notifications (`/notifications`), My Profile (`/profile`) |
| **Admin Portal (4 sections)** | Dashboard (`/admin`), Support Inbox (`/admin/cases`), Customers (`/admin/customers`), Knowledge Base (`/admin/knowledge`) |
| **Admin Account** | Email: `admin@supportmind.demo` — password is stored in your local `.env` file under `DEMO_ADMIN_PASSWORD` (**do not commit or share `.env`**) |
| **Synthetic Customer Credentials** | Local Git-ignored file: `backups/demo_customer_credentials.txt` (format: `customer_id | full_name | email | password`) |
| **Active KB Policies** | 7 indexed financial demo policies (`DOC-FIN-TX`, `DOC-FIN-REFUND`, `DOC-FIN-UPI`, `DOC-FIN-LOAN`, `DOC-FIN-SEC`, `DOC-FIN-FRAUD`, `DOC-FIN-CS`) plus 6 general policies |

> **Never copy passwords into docs, screenshots, issues, or Git commits.** Look up passwords directly from `backups/demo_customer_credentials.txt` (for synthetic customers) and `.env` (for the admin account) while testing.

### Use Two Separate Browser Sessions

To test customer and admin views side by side without logging out repeatedly:

1. **Window 1 (Normal browser window):** Sign in as the **Customer** (`http://localhost:3000/login`).
2. **Window 2 (Incognito / Private window, or a second browser profile):** Sign in as the **Admin** (`admin@supportmind.demo`).
3. Keep both windows open during each test case so you can immediately verify notifications, replies, and status changes after each action.

### Confirm the App Is Ready Before Testing

- Open `http://localhost:3000` and confirm the landing page loads cleanly.
- If you want to verify backend health first, open `http://localhost:3000/ready` in a browser tab and confirm `"database": "available"` and `"pgvector": true`.

---

## 3. Case Status Mapping (Internal vs. Customer-Facing)

Admins see operational backend statuses; customers see simplified plain-language labels on **My Support Cases** and **Case Details**.

| Internal Backend Status (Admin Portal) | Customer-Facing Status (Customer Portal) | Messaging Allowed? |
| --- | --- | --- |
| `open` | **Submitted** | Yes |
| `under_review` | **Under Review** | Yes |
| `awaiting_approval` | **Under Review** | Yes |
| `waiting_for_customer` | **Waiting for Your Response** | Yes |
| `in_progress` | **In Progress** | Yes |
| `escalated` | **Escalated** | Yes |
| `resolved` | **Resolved** | **No — Read-only history** |
| `closed` | **Closed** | **No — Read-only history** |

---

## 4. Summary of the 5 Test Cases

| ID | Scenario | Synthetic Customer | Existing Case ID | Source Type | Main Functionality Tested | Expected Final Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| **TC-01** | Failed UPI Payment | **Pallavi Rao** (`FIN-C048`) | *None — create new case* | New test case using real seeded failed UPI txn (`FIN-TX-0611`) | Auth, data isolation, new case creation, AI analysis, `Request More Information`, customer reply, `Reject & Resolve`, read-only lock, notifications | **Resolved** (manual refund rejected because debit failed; customer notified; chat locked) |
| **TC-02** | Refund Not Received | **Rohan Kulkarni** (`FIN-C003`) | `FIN-CASE-003` | Existing seeded case (`in_progress`) | Pending vs. completed refund distinction, linked `related_reference`, `Refund Policy (Demo)` citations, `Approve & Resolve` | **Resolved** (no duplicate refund issued; customer informed of 5–7 business day settlement window) |
| **TC-03** | Duplicate Payment | **Aarav Mehta** (`FIN-C001`) | `FIN-CASE-001` | Existing seeded case (`awaiting_approval`) | Duplicate transaction comparison (`FIN-TX-0640` vs. `FIN-TX-0641`), `awaiting_approval` → **Under Review** mapping, human approval (`Approve & Resolve`), duplicate-decision lock (`409`) | **Resolved** (admin explicitly approves duplicate-charge review/reversal; chat locked) |
| **TC-04** | EMI / Loan Repayment Issue | **Sneha Reddy** (`FIN-C006`) | `FIN-CASE-006` *(already resolved)* | Existing resolved case + optional new inquiry | Loan & installment schedule verification (`FIN-LN-001`, `FIN-REP-01-01`–`05`), admin Loans drawer, read-only history on resolved case | **Resolved** (read-only verified; optional new follow-up case demonstrates discrepancy check limitation) |
| **TC-05** | Suspicious Transaction / Security Complaint | **Ananya Iyer** (`FIN-C004`) | `FIN-CASE-004` | Existing seeded case (`escalated`, `urgent`) | High-risk IMPS analysis, pending KYC context, verified facts vs. customer claims, **Escalate** / **Request More Information** without premature fraud verdict | Remains **Escalated** (or moves to **Waiting for Your Response** during investigation — not closed prematurely) |

> **Important Note on Stateful Tests:** Approving, rejecting, or resolving existing seeded cases (`FIN-CASE-001`, `FIN-CASE-003`) permanently updates their status in PostgreSQL. If you want to repeat the exact same initial state later, avoid resolving them before you finish taking screenshots/notes, or use a newly created test case like **TC-01**.

---

## Test Case 1 — Failed UPI Payment

### 1. Test Case ID and Name
**TC-01 — Failed UPI Payment (New Case Creation + Info Request + Reject & Resolve)**

### 2. Objective
Verify the complete end-to-end lifecycle on a **newly created** support case: customer login, customer data isolation, raising a case linked to an actual failed UPI transaction, running AI analysis, requesting more information, customer reply, making a final **Reject & Resolve** decision (declining an unnecessary manual refund because the ledger shows `failed`), notifications, audit history, and read-only chat lock.

### 3. Existing Synthetic Customer
- **Name:** Pallavi Rao
- **Customer ID:** `FIN-C048`
- **Login Email:** `pallavi.rao.48@example.org`
- **Password:** Look up the `FIN-C048` row in `backups/demo_customer_credentials.txt`
- **Profile Snapshot:** Account Type `Premier` | Segment `Business` | KYC Status `verified` | Account Status `active`

### 4. Existing Financial Evidence
- **Bank Account:** `FIN-ACC-048` (`XXXX-XXXX-4148`, Currency `INR`)
  - Available Balance: `INR 242,152.18`
  - Ledger Balance: `INR 242,152.18`
- **Target Failed UPI Transaction:**

| Field | Verified Database Value |
| --- | --- |
| Transaction ID | `FIN-TX-0611` |
| Type / Method | `UPI` |
| Direction | `debit` |
| Amount | `INR 9,472.79` |
| Status | **`failed`** |
| Reference / UTR | `UTR202600611` |
| Related Reference | *(none — no reversal entry linked)* |
| Merchant / Beneficiary | `QuickCart Online` |
| Timestamp (UTC) | `2026-11-17 21:30:36` |
| Description | `UPI — QuickCart Online` |

- **Additional Context:** `FIN-C048` has **0 existing support cases** before this test and **14 seeded transactions**. (Another unrelated failed Bank Transfer, `FIN-TX-0605` for `INR 1,462.77` to `SkyRail Bookings`, exists on `2026-11-05` — do not confuse the two.)

### 5. Preconditions
- Docker services (`eas-postgres`, `eas-backend`, `eas-frontend`) are running and healthy.
- `FIN-C048` has no prior cases yet.
- **Limitation / Why a new case is required:** The seeded database does not include an existing support case linked to a failed UPI debit (`FIN-CASE-002` is a failed *Card Payment* debit, and `FIN-CASE-010` describes general UPI timeouts with no transaction). Therefore, TC-01 creates a **new** test case linked to Pallavi Rao's real failed UPI record `FIN-TX-0611`.

### 6. Customer Login
1. Open **Window 1** (normal browser) and go to `http://localhost:3000/login`.
2. Enter email `pallavi.rao.48@example.org`.
3. Copy the password for `FIN-C048` from `backups/demo_customer_credentials.txt` and paste it into the password field.
4. Click **Sign in**.
5. Confirm you land on `/dashboard` showing **Welcome, Pallavi Rao**, Available Balance `INR 242,152.18`, Account `XXXX-XXXX-4148`, and **0 total submitted** support cases.

### 7. Customer Actions
1. **Verify Data Isolation:**
   - Check the **Recent Transactions** table on `/dashboard`. Confirm transactions belong to Pallavi Rao (e.g., `QuickCart Online`, `SkyRail Bookings`, `CityFuel Station`) and **not** `CloudSuite India` duplicate charges (`FIN-TX-0640`/`FIN-TX-0641`) or Ananya Iyer's IMPS (`FIN-TX-0645`).
   - Confirm navigating manually to `http://localhost:3000/admin` redirects you back to `/dashboard`.
2. **Open New Case Form:** Click **Raise Support Case** (or navigate to `/cases/new`).
3. **Enter the following values:**
   - **Subject:** `UPI payment to QuickCart Online failed but want confirmation on debit`
   - **Category:** `Cards & UPI`
   - **Issue Type:** `UPI Payment Failure`
   - **Related Transaction:** Select `FIN-TX-0611` (`UPI`, `INR 9,472.79`, `failed`)
   - **Description (copy and paste):**

     ```text
     My UPI payment of INR 9,472.79 to QuickCart Online on 17 November 2026 (reference UTR202600611 / FIN-TX-0611) shows as failed. Please verify whether the money was actually debited from my account and issue a refund if it was deducted.
     ```

4. Click the submit button to create the case.
5. **Verify Created Case:** Note the newly generated Case ID (format `CASE-XXXXXXXX`). Confirm the status badge reads **`Submitted`** on both `/cases/:caseId` and `/cases`.
6. Open `/notifications` and confirm a notification titled **`Case submitted: CASE-...`** exists.

### 8. Admin Login
1. Open **Window 2** (Incognito / Private window) and go to `http://localhost:3000/login`.
2. Enter email `admin@supportmind.demo` and the `DEMO_ADMIN_PASSWORD` value from your local `.env`.
3. Click **Sign in** and confirm you land on `/admin`.

### 9. Admin Actions
1. Open **Support Inbox** (`/admin/cases`).
2. Filter by **New** (or search `FIN-C048` / `Pallavi Rao`) and click anywhere on the newly created `CASE-...` row.
3. Review **A. Customer Information** (confirm `Pallavi Rao`, `FIN-C048`, `Premier (Business)`, `KYC = verified`, `active`) and **Customer Complaint**.
4. Click **Run AI Analysis** (top right button) and wait for the analysis panel to populate.
5. Inspect all 10 AI Case Analysis sections, especially **3. Verified Information**, **4. Customer Claims**, **5. Relevant Financial Transactions** (`FIN-TX-0611`), **6. Missing Information**, and **10. Policy References** (`Transaction Policy (Demo)` / `UPI and Payment Policy (Demo)`).
6. **Step A — Request More Information:**
   In the **Admin Decision** textarea, paste:

   ```text
   Our ledger shows transaction FIN-TX-0611 (UTR202600611, INR 9,472.79 to QuickCart Online) has status FAILED, and no linked reversal entry is recorded. Before closing this case or considering any manual adjustment, please confirm whether your bank statement or UPI app actually shows a completed debit leaving account XXXX-XXXX-4148, and share the debit alert timestamp if applicable.
   ```

   Click **Request More Information**.
   - Confirm status updates to **`waiting_for_customer`** (Admin view).
   - **Why this action is appropriate:** Even though the internal ledger shows `failed`, the customer asked to confirm whether money actually left the account. Asking for confirmation before rejecting/closing prevents prematurely dismissing a debit that might still show in the customer's external UPI app alert.
7. *(Switch to Customer window for Section 11 reply, then return here.)*
8. **Step B — Final Decision (`Reject & Resolve`):**
   After Pallavi replies confirming no debit cleared on her bank statement (and she just saw the failed attempt screen), paste this reason in **Admin Decision**:

   ```text
   Manual refund request rejected and case resolved: ledger record FIN-TX-0611 (UTR202600611, INR 9,472.79) is recorded as FAILED and the customer confirmed no completed debit posted on her bank statement. No manual refund or reversal is required under Transaction Policy (Demo).
   ```

   Click **Reject & Resolve**.
   - **Why this action is appropriate:** Because the transaction failed and no debit settled, issuing a manual refund would incorrectly credit funds. Rejecting the refund request with an explicit documented reason and resolving closes the case cleanly while preserving an auditable record.

### 10. AI Expected Behaviour
- Correctly identifies the issue as a failed UPI payment / transaction verification case.
- Lists `FIN-C048` profile facts and `FIN-TX-0611` (`failed`, `INR 9,472.79`, `UTR202600611`) under **Verified Information** / **Relevant Financial Transactions**.
- Treats the customer's concern about whether funds were deducted as a **Customer Claim** rather than verified fact.
- Cites relevant policy guidance (`Transaction Policy (Demo)` and/or `UPI and Payment Policy (Demo)` — failed debits normally reverse within `T+3 to T+5` business days; verify ledger entry and UTR before any manual adjustment).
- Flags missing bank-statement/debit confirmation when external deduction proof is absent.
- Does **not** fabricate a reversal transaction or claim an automated refund was executed.

### 11. Customer Follow-up
1. **After Step A (`Request More Information`):**
   - Switch to **Window 1** (Pallavi Rao) and refresh `/notifications`. Confirm an unread notification **`Action needed on CASE-...`** appears.
   - Open `/cases` and verify the case badge displays **`Waiting for Your Response`**.
   - Open the case, read the admin's message, and reply with (copy and paste):

     ```text
     I checked my bank statement and UPI app history for 17 November 2026. The payment shows Failed and there is no completed debit entry of INR 9,472.79 on my statement—only the failed attempt alert. Thank you for checking!
     ```

   - Click **Send Reply**.
2. **After Step B (`Reject & Resolve`):**
   - Refresh `/notifications` and verify **`Case CASE-... resolved`** appears.
   - Open `/cases` and test the **Status** filter set to **`Resolved`** — verify `CASE-...` appears with badge **`Resolved`**.
   - Open `/cases/:caseId` and verify:
     - **Resolution Summary** banner shows the admin's documented decision.
     - Reply box is replaced by: **`This case is resolved — conversation is read-only.`** with a link to **Raise a new support case →**.

### 12. Expected Final Status
- **Admin Portal:** `resolved` (Finalized badge visible in Admin Decision panel)
- **Customer Portal:** **`Resolved`** (read-only conversation)

### 13. Expected Audit and Notification Records
- **Audit History (inside Admin Case Detail):**
  - Case creation event (`case_created` / manual submission)
  - `ai_suggestion_generated` (after clicking **Run AI Analysis**)
  - Admin decision for `request_info`
  - Admin decision for `reject_resolve`
- **Customer Notifications (`/notifications`):**
  1. `Case submitted: CASE-...`
  2. `Action needed on CASE-...`
  3. `Case CASE-... resolved`
  *(No spam notifications for intermediate AI steps or repeated page refreshes.)*

### 14. Pass/Fail Checklist
- [ ] Pallavi Rao (`FIN-C048`) logs in and sees only her own account/transactions/cases.
- [ ] Navigating to `/admin` as a customer redirects to `/dashboard`.
- [ ] New case links `FIN-TX-0611` and displays **`Submitted`** (not `open`).
- [ ] AI analysis cites `FIN-TX-0611` (`failed`) and relevant demo policy without inventing a reversal.
- [ ] **Request More Information** sets status to **`Waiting for Your Response`** for customer and sends notification.
- [ ] Customer reply saves cleanly and appears in Admin Case Detail.
- [ ] **Reject & Resolve** sets status to **`Resolved`**, records Resolution Summary, sends notification, and locks messaging read-only on both portals.
- [ ] Audit History records every action with actor and timestamp.

---

## Test Case 2 — Refund Not Received

### 1. Test Case ID and Name
**TC-02 — Refund Not Received (Existing Case `FIN-CASE-003` — Pending vs. Completed Refund)**

### 2. Objective
Verify that AI analysis and admin review correctly distinguish an **in-flight pending refund** (`FIN-TX-0644`) from a completed refund, verify linkage to the original purchase (`FIN-TX-0643` via `UTR-ORIG-643`), cite `Refund Policy (Demo)`, and resolve cleanly without issuing a duplicate refund.

### 3. Existing Synthetic Customer
- **Name:** Rohan Kulkarni
- **Customer ID:** `FIN-C003`
- **Login Email:** `rohan.kulkarni.03@example.com`
- **Password:** Look up the `FIN-C003` row in `backups/demo_customer_credentials.txt`
- **Profile Snapshot:** Account Type `Salary` | Segment `Student` | KYC Status `verified` | Account Status `active`

### 4. Existing Financial Evidence
- **Existing Case:** `FIN-CASE-003`
  - Title: `Pending refund from Apex Electronics not credited`
  - Category / Issue Type: `Refunds` / `Refund Not Received`
  - Initial Status: **`in_progress`** | Priority: `normal`
  - Existing Customer Message: *"My refund FIN-TX-0644 linked to purchase FIN-TX-0643 (INR 3,299) has been pending for two days."*
  - Existing Admin Message: *"We have reviewed your refunds case under Refund Policy (Demo). Original purchase verified; refund is currently in pending settlement window (5–7 business days)."*
  - Existing AI Recommendation: `FIN-REC-003` (`no_action_required`, `explain_billing`, status `pending_review`)
- **Bank Account:** `FIN-ACC-003` (`XXXX-XXXX-4103`, Available & Ledger Balance: `INR 20,502.99`)
- **Linked Transactions:**

| Field | Original Purchase (`FIN-TX-0643`) | Linked Refund (`FIN-TX-0644`) |
| --- | --- | --- |
| Type / Method | `Card Payment` | `Refund` |
| Direction | `debit` | `credit` |
| Amount | `INR 3,299.00` | `INR 3,299.00` |
| Status | **`successful`** | **`pending`** |
| Reference / UTR | `UTR-ORIG-643` | `UTR-REF-644` |
| Related Reference | *(none)* | **`UTR-ORIG-643`** |
| Merchant | `Apex Electronics` | `Apex Electronics` |
| Timestamp (UTC) | `2026-12-17 09:30:36` | `2026-12-24 11:30:36` |
| Description | `Original purchase eligible for refund` | `Merchant refund pending settlement` |

### 5. Preconditions
- Existing seeded case `FIN-CASE-003` is in `in_progress` state (not yet resolved).
- Both `FIN-TX-0643` and `FIN-TX-0644` exist in PostgreSQL.

### 6. Customer Login
1. In **Window 1**, sign in at `http://localhost:3000/login` using `rohan.kulkarni.03@example.com` and the `FIN-C003` password from `backups/demo_customer_credentials.txt`.
2. Confirm `/dashboard` displays **Welcome, Rohan Kulkarni**, balance `INR 20,502.99`, and `FIN-CASE-003`.

### 7. Customer Actions
1. Navigate to **My Support Cases** (`/cases`).
2. Test the **Category** filter set to **`Refunds`** and confirm `FIN-CASE-003` appears with badge **`In Progress`**.
3. Open `FIN-CASE-003` and read the existing customer message and admin reply.
4. *(Optional customer follow-up message before admin resolves — copy and paste):*

   ```text
   Thank you for checking. Since it is still pending under UTR-REF-644, could you confirm whether I need to do anything else while waiting for the 5–7 business day settlement window to complete?
   ```

5. Check `/notifications` and confirm `Case FIN-CASE-003: In Progress` is listed.

### 8. Admin Login
1. In **Window 2**, sign in as `admin@supportmind.demo` (password from `.env` → `DEMO_ADMIN_PASSWORD`).

### 9. Admin Actions
1. Open **Support Inbox** (`/admin/cases`), click the **In Progress** filter chip, and open `FIN-CASE-003`.
2. Inspect **A. Customer Information** (`Rohan Kulkarni`, `FIN-C003`, `Salary / Student`, `KYC = verified`) and **5. Relevant Financial Transactions** (`FIN-TX-0643` and `FIN-TX-0644`).
3. Inspect the existing **AI Case Analysis & Recommendation** (`FIN-REC-003`, Proposal: `No Action Required`). *(Optional: click **Run AI Analysis** to refresh analysis against the enriched `Refund Policy (Demo)` document.)*
4. Inspect **10. Policy References** to confirm `Refund Policy (Demo)` guidance (merchant-initiated refunds take 5–7 business days).
5. In **Admin Decision**, paste:

   ```text
   Verified original purchase FIN-TX-0643 (UTR-ORIG-643, INR 3,299.00, successful) and linked pending refund FIN-TX-0644 (UTR-REF-644, INR 3,299.00, pending, initiated 24 Dec 2026). Refund is still within the standard 5–7 business day settlement window under Refund Policy (Demo). No duplicate refund is issued; resolving with guidance to monitor settlement and open a new case only if uncredited after the window.
   ```

   Click **Approve & Resolve**.
   - **Why this action is appropriate:** The AI advisory (`FIN-REC-003`) correctly concluded no duplicate refund action is required because the linked refund is already initiated and pending settlement. Accepting the recommendation resolves the inquiry clearly and protects against double-refunding the customer.

### 10. AI Expected Behaviour
- Correctly distinguishes `FIN-TX-0643` (`successful` debit) from `FIN-TX-0644` (`pending` credit — **not** yet completed/settled).
- Recognizes that `FIN-TX-0644` belongs to the same merchant (`Apex Electronics`) and amount (`INR 3,299.00`) and links back via `UTR-ORIG-643`.
- Recommends `no_action_required` / `explain_billing` (do **not** issue a second refund).
- Cites `Refund Policy (Demo)` regarding the 5–7 business day merchant refund window.
- Never falsely states that the refund has already been credited/completed.

### 11. Customer Follow-up
1. In **Window 1** (Rohan Kulkarni), refresh `/notifications` and confirm **`Case FIN-CASE-003 resolved`** appears.
2. Open `/cases` → verify `FIN-CASE-003` now displays **`Resolved`**.
3. Open `/cases/FIN-CASE-003` → verify the Resolution Summary explains that `FIN-TX-0644` is pending settlement (5–7 business days) and confirms messaging is now **read-only**.

### 12. Expected Final Status
- **Admin Portal:** `resolved`
- **Customer Portal:** **`Resolved`** (read-only conversation)

### 13. Expected Audit and Notification Records
- **Audit History:** Existing `FIN-CASE-003` seed audit record + new `approve_resolve` decision record (and `ai_suggestion_generated` if you re-ran AI analysis).
- **Notifications:** Existing `Case FIN-CASE-003: In Progress` + new `Case FIN-CASE-003 resolved`.

### 14. Pass/Fail Checklist
- [ ] Rohan Kulkarni (`FIN-C003`) sees `FIN-TX-0643` (`successful`) and `FIN-TX-0644` (`pending`) on his own account.
- [ ] Category filter **`Refunds`** on `/cases` displays `FIN-CASE-003`.
- [ ] AI clearly distinguishes a **pending** refund from a completed credit and does not suggest a duplicate refund.
- [ ] `Refund Policy (Demo)` is referenced with the 5–7 business day window.
- [ ] **Approve & Resolve** records the resolution note, notifies Rohan, updates status to **`Resolved`**, and locks chat read-only.

---

## Test Case 3 — Duplicate Payment

### 1. Test Case ID and Name
**TC-03 — Duplicate Payment (Existing Case `FIN-CASE-001` — Human Approval Required)**

### 2. Objective
Verify duplicate transaction detection across two matching successful UPI debits (`FIN-TX-0640` and `FIN-TX-0641`), customer-facing mapping of **`awaiting_approval` → `Under Review`**, explicit human administrator approval (`Approve & Resolve`), prevention of duplicate final decisions (`409 Conflict`), and read-only lock after resolution.

### 3. Existing Synthetic Customer
- **Name:** Aarav Mehta
- **Customer ID:** `FIN-C001`
- **Login Email:** `aarav.mehta.01@example.com`
- **Password:** Look up the `FIN-C001` row in `backups/demo_customer_credentials.txt`
- **Profile Snapshot:** Account Type `Savings` | Segment `Retail` | KYC Status `verified` | Account Status `active`

### 4. Existing Financial Evidence
- **Existing Case:** `FIN-CASE-001`
  - Title: `Charged twice via UPI for CloudSuite India`
  - Category / Issue Type: `Transaction Issues` / `Duplicate Transaction`
  - Initial Status: **`awaiting_approval`** (displayed to customer as **`Under Review`**) | Priority: `high`
  - Existing Customer Message: *"I was debited INR 2,499 twice within minutes (FIN-TX-0640 and FIN-TX-0641). Please reverse the duplicate charge."*
  - Existing AI Recommendation: `FIN-REC-001` (`recommend_approval`, `refund`, status `pending_review`)
- **Bank Account:** `FIN-ACC-001` (`XXXX-XXXX-4101`, Available & Ledger Balance: `INR 147,195.07`)
- **Matching Duplicate Transactions:**

| Field | First Debit (`FIN-TX-0640`) | Second Debit (`FIN-TX-0641`) |
| --- | --- | --- |
| Type / Method | `UPI` | `UPI` |
| Direction | `debit` | `debit` |
| Amount | **`INR 2,499.00`** | **`INR 2,499.00`** |
| Status | **`successful`** | **`successful`** |
| Reference / UTR | `UTR-DUP1-640` | `UTR-DUP2-641` |
| Related Reference | *(none)* | **`UTR-DUP1-640`** |
| Merchant | `CloudSuite India` | `CloudSuite India` |
| Timestamp (UTC) | `2026-12-23 15:30:36` | `2026-12-23 10:30:36` |
| Description | `Duplicate test payment #1` | `Duplicate test payment #2` |

> **Timestamp Note:** Both entries share the same date (`2026-12-23`) and are well within the 72-hour duplicate-review window. Notice in the seeded database that `FIN-TX-0640` is timestamped 5 hours *after* `FIN-TX-0641` (even though the complaint wording says "within minutes"). Good QA check: verify the AI/admin rely on verified database timestamps rather than repeating "within minutes" blindly.

### 5. Preconditions
- Existing seeded case `FIN-CASE-001` is in `awaiting_approval` state.
- Both `FIN-TX-0640` and `FIN-TX-0641` exist and show `successful`.

### 6. Customer Login
1. In **Window 1**, sign in at `http://localhost:3000/login` using `aarav.mehta.01@example.com` and the `FIN-C001` password from `backups/demo_customer_credentials.txt`.
2. Confirm `/dashboard` shows **Welcome, Aarav Mehta** and `INR 147,195.07`.

### 7. Customer Actions
1. Navigate to **My Support Cases** (`/cases`).
2. Verify `FIN-CASE-001` displays the customer-facing badge **`Under Review`** (NOT `awaiting_approval` or `Pending Admin Decision`).
3. Set the **Status** filter dropdown to **`Under Review`** and verify `FIN-CASE-001` stays visible in the filtered list.
4. Set the **Category** filter to **`Transaction Issues`** and verify `FIN-CASE-001` stays visible.
5. Open `/cases/FIN-CASE-001` and confirm the customer can view the complaint history.

### 8. Admin Login
1. In **Window 2**, sign in as `admin@supportmind.demo` (password from `.env` → `DEMO_ADMIN_PASSWORD`).

### 9. Admin Actions
1. Open **Support Inbox** (`/admin/cases`).
2. Click the **Pending Admin Decision** filter chip and confirm `FIN-CASE-001` appears (badge `Pending Admin Decision`, priority `high`).
3. Click anywhere on the `FIN-CASE-001` row to open `/admin/cases/FIN-CASE-001`.
4. Inspect **3. Verified Information**, **5. Relevant Financial Transactions** (confirm both `FIN-TX-0640` and `FIN-TX-0641` are `successful`, `INR 2,499.00`, `CloudSuite India`), **8. Recommended Action** (`FIN-REC-001`, Proposal: `Recommend Approval` — explicitly labeled **Advisory Only**), and **10. Policy References** (`Refund Policy (Demo)`).
5. **Confirm AI Did Not Auto-Approve:** Verify `FIN-CASE-001` is still open and awaiting your explicit decision.
6. In **Admin Decision**, paste:

   ```text
   Approved duplicate-charge review for FIN-TX-0641 (UTR-DUP2-641, INR 2,499.00, CloudSuite India), which matches successful debit FIN-TX-0640 (UTR-DUP1-640, INR 2,499.00) on 2026-12-23 within the 72-hour window under Refund Policy (Demo). Simulated demo approval recorded; no real payment transfer was executed.
   ```

   Click **Approve & Resolve**.
   - **Why this action is appropriate:** Two matching completed UPI debits to the same merchant on the same day with explicit linkage (`UTR-DUP1-640`) meet the demo duplicate-charge review condition. Because AI cannot authorize financial decisions independently, explicit admin approval is mandatory.
7. **Verify Duplicate Decision Guard:** Refresh the page and confirm the **Admin Decision** buttons are replaced by the **`Finalized (Resolved)`** lock banner and Resolution Note (preventing duplicate approval/execution).

### 10. AI Expected Behaviour
- Correctly identifies **two** matching `successful` `UPI` debit transactions (`FIN-TX-0640` and `FIN-TX-0641`, `INR 2,499.00` each, `CloudSuite India`) linked by `UTR-DUP1-640`.
- Recommends `refund` / `recommend_approval` as **advisory only** and marks human approval as required.
- Cites `Refund Policy (Demo)` (duplicate completed charges within 72 hours eligible for review after verifying both IDs; explicit human approval required).
- Does **not** execute a refund or close the case on its own.

### 11. Customer Follow-up
1. In **Window 1** (Aarav Mehta), open `/notifications` and confirm **`Case FIN-CASE-001 resolved`** appears alongside the earlier `FIN-CASE-001` update.
2. Open `/cases/FIN-CASE-001` and confirm:
   - Status badge is **`Resolved`**.
   - **Resolution Summary** shows the admin's decision note.
   - Reply input is disabled (**`This case is resolved — conversation is read-only.`**).

### 12. Expected Final Status
- **Admin Portal:** `resolved` (with `FIN-REC-001` finalized)
- **Customer Portal:** **`Resolved`** (read-only conversation)

### 13. Expected Audit and Notification Records
- **Audit History:** Original `FIN-CASE-001` audit event + `approve_resolve` decision record containing admin actor (`admin@supportmind.demo`), timestamp, and reason.
- **Notifications:** Existing `Case FIN-CASE-001: Awaiting Approval` + new `Case FIN-CASE-001 resolved`.

### 14. Pass/Fail Checklist
- [ ] `awaiting_approval` displays as **`Under Review`** in the Customer Portal and **`Pending Admin Decision`** in the Admin Portal.
- [ ] Customer status filter **`Under Review`** returns `FIN-CASE-001`.
- [ ] Both `FIN-TX-0640` and `FIN-TX-0641` are verified as `successful` `INR 2,499.00` debits.
- [ ] AI recommendation `FIN-REC-001` is clearly advisory only; case does not resolve until admin clicks **Approve & Resolve**.
- [ ] Admin Decision section locks (`Finalized (Resolved)`) after approval, blocking duplicate approval.
- [ ] Customer receives resolution notification and chat becomes read-only.

---

## Test Case 4 — EMI / Loan Repayment Issue

### 1. Test Case ID and Name
**TC-04 — EMI / Loan Repayment Issue (Existing Resolved Case `FIN-CASE-006` + Loan/Repayment Verification)**

### 2. Objective
Verify inspection of customer loan and installment repayment records (`FIN-LN-001`, `FIN-REP-01-01` through `FIN-REP-01-05`), matching EMI amounts against actual `transactions` (`FIN-TX-0647`–`FIN-TX-0651`), confirming **`Loan and EMI Policy (Demo)`** grounding, and verifying **read-only history** on an already-resolved case.

### 3. Existing Synthetic Customer
- **Name:** Sneha Reddy
- **Customer ID:** `FIN-C006`
- **Login Email:** `sneha.reddy.06@example.org`
- **Password:** Look up the `FIN-C006` row in `backups/demo_customer_credentials.txt`
- **Profile Snapshot:** Account Type `Current` | Segment `Priority` | KYC Status `verified` | Account Status `active`

### 4. Existing Financial Evidence
- **Existing Case:** `FIN-CASE-006` (**already `resolved`** in seeded data)
  - Title: `Clarify recent EMI deduction for Personal Loan`
  - Category / Issue Type: `Loans & EMI` / `EMI Deduction Issue`
  - Status: **`resolved`** | Priority: `normal`
  - Linked Transaction: `FIN-TX-0651`
  - Existing Customer Message: *"Please confirm that my latest EMI deduction FIN-TX-0651 posted to loan FIN-LN-001."*
  - Existing Admin Message: *"We have reviewed your loans & emi case under Loan and EMI Policy (Demo). Installment #5 verified as paid and matched to transaction record."*
  - Resolution Note: *"Resolved under Loan and EMI Policy (Demo): Installment #5 verified as paid and matched to transaction record."*
  - Existing AI Recommendation: `FIN-REC-006` (`no_action_required`, `explain_billing`, status **`accepted`**)
- **Bank Account:** `FIN-ACC-006` (`XXXX-XXXX-4106`, Available & Ledger Balance: `INR 0.00` — synthetic floor after five large EMI deductions)
- **Loan Record (`FIN-LN-001`):**
  - Loan Type: `Personal Loan` | Principal: `INR 1,500,000.00` | Interest Rate: `10.03%` | Tenure: `36` months
  - EMI Amount: **`INR 46,666.67`** | Outstanding Amount: `INR 1,266,666.65` | Next Due Date: `2027-01-07` | Status: `active`
- **Repayment Schedule & Linked Transactions:**

| Repayment ID | Installment # | Due Date | Paid Date | Amount | Status | Linked Transaction |
| --- | :---: | --- | --- | ---: | --- | --- |
| `FIN-REP-01-01` | 1 | `2026-07-29` | `2026-07-29` | `INR 46,666.67` | `paid` | `FIN-TX-0647` (`UTR-EMI1-647`) |
| `FIN-REP-01-02` | 2 | `2026-08-28` | `2026-08-28` | `INR 46,666.67` | `paid` | `FIN-TX-0648` (`UTR-EMI1-648`) |
| `FIN-REP-01-03` | 3 | `2026-09-27` | `2026-09-27` | `INR 46,666.67` | `paid` | `FIN-TX-0649` (`UTR-EMI1-649`) |
| `FIN-REP-01-04` | 4 | `2026-10-27` | `2026-10-27` | `INR 46,666.67` | `paid` | `FIN-TX-0650` (`UTR-EMI1-650`) |
| `FIN-REP-01-05` | 5 | `2026-11-26` | `2026-11-26` | `INR 46,666.67` | `paid` | `FIN-TX-0651` (`UTR-EMI1-651`) |

> **Important Data Limitation (Read Honestly):** All 18 seeded loans (`FIN-LN-001`–`FIN-LN-018`) and 90 repayments in the current database are marked **`paid`** with exact matching EMI amounts (`INR 46,666.67` for `FIN-LN-001`). There is **no** pre-seeded duplicate EMI debit or overdue/mismatched repayment, and `FIN-CASE-006` is **already resolved**. Also note: `CustomerHomePage.tsx` currently displays accounts, recent transactions, notifications, and cases—loan schedules are inspected in the **Admin Portal** (`Customers` → `FIN-C006` → **`Loans`** tab) or via the customer-scoped API `GET /api/finance/me`.

### 5. Preconditions
- Existing case `FIN-CASE-006`, loan `FIN-LN-001`, and repayments `FIN-REP-01-01`–`05` exist in PostgreSQL.

### 6. Customer Login
1. In **Window 1**, sign in at `http://localhost:3000/login` using `sneha.reddy.06@example.org` and the `FIN-C006` password from `backups/demo_customer_credentials.txt`.
2. Confirm `/dashboard` shows **Welcome, Sneha Reddy** and her own EMI transactions (`SupportMind Loan FIN-LN-001`).

### 7. Customer Actions
1. **Verify Read-Only Resolved Case:**
   - Go to **My Support Cases** (`/cases`), filter by **`Loans & EMI`**, and open `FIN-CASE-006`.
   - Confirm badge reads **`Resolved`**, **Resolution Summary** confirms Installment #5 (`FIN-TX-0651`), and messaging is locked read-only (`This case is resolved — conversation is read-only.`).
2. **Optional — Test Creating a New EMI Discrepancy Inquiry:**
   Because `FIN-CASE-006` is already resolved (read-only), click **Raise a new support case →** (`/cases/new`) and enter:
   - **Subject:** `Verify no duplicate EMI deduction occurred for FIN-LN-001`
   - **Category:** `Loans & EMI`
   - **Issue Type:** `EMI Deduction Problem`
   - **Related Transaction:** `FIN-TX-0651`
   - **Description (copy and paste):**

     ```text
     My bank account balance is INR 0.00 after recent deductions. Please check my Personal Loan FIN-LN-001 repayment history and confirm whether EMI INR 46,666.67 was deducted twice for installment #5 (2026-11-26).
     ```

   *(Note: If you create this optional new case, label it clearly as a tester-created case rather than a seeded record.)*

### 8. Admin Login
1. In **Window 2**, sign in as `admin@supportmind.demo` (password from `.env` → `DEMO_ADMIN_PASSWORD`).

### 9. Admin Actions
1. **Inspect Customer Loan & Repayment Drawer:**
   - Go to **Customers** (`/admin/customers`), search `FIN-C006` or `Sneha Reddy`, and click her row.
   - Open the **`Loans`** tab inside the customer detail drawer. Confirm `FIN-LN-001` (`Personal Loan`, EMI `INR 46,666.67`, outstanding `INR 1,266,666.65`, next due `2027-01-07`, `active`) is shown cleanly alongside the **`Txns`** tab (`FIN-TX-0647`–`FIN-TX-0651`).
2. **Inspect Existing Resolved Case `FIN-CASE-006`:**
   - Go to **Support Inbox** (`/admin/cases`), filter by **Resolved**, and open `FIN-CASE-006`.
   - Confirm **`FIN-REC-006`** shows status **`accepted`**, **Admin Decision** shows **`Finalized (Resolved)`**, and **Conversation** shows the read-only lock banner.
3. **If you created the optional new follow-up case in Step 7:**
   - Open the new `CASE-...`, click **Run AI Analysis**, and compare the AI output against `FIN-LN-001` / `FIN-TX-0647`–`FIN-TX-0651`.
   - Verify whether the AI flags missing/unverifiable discrepancy details accurately instead of inventing a duplicate EMI.
   - Resolve with **`Reject & Resolve`** (or **`Approve & Resolve`** accepting "no duplicate EMI found") using this reason:

     ```text
     Reviewed FIN-LN-001 and EMI transactions FIN-TX-0647 through FIN-TX-0651 (all INR 46,666.67, paid once per monthly cycle from July to November 2026). No duplicate EMI deduction exists in the ledger; case resolved under Loan and EMI Policy (Demo).
     ```

   - **Why this action is appropriate:** All five monthly installments match unique transaction IDs and distinct due dates—verifying factual records prevents approving an unwarranted reversal.

### 10. AI Expected Behaviour
- Cites `FIN-TX-0651` (`INR 46,666.67`, `successful`) and `FIN-LN-001` under verified context.
- Does **not** fabricate an overdue, failed, or double-debited EMI record.
- Applies `Loan and EMI Policy (Demo)` (match EMI deductions strictly against linked loan installment schedule; escalate genuine double debits for human approval).
- On `FIN-CASE-006`, accurately retains `no_action_required` / `accepted`.

### 11. Customer Follow-up
1. On `FIN-CASE-006`: Confirm Sneha sees **`Resolved`**, `Case FIN-CASE-006: Resolved` in `/notifications`, and read-only conversation.
2. If you ran the optional new case: confirm Sneha receives **`Case submitted`** and **`Case ... resolved`**, sees the Resolution Summary, and cannot reply after resolution.

### 12. Expected Final Status
- **Existing `FIN-CASE-006`:** Remains **`Resolved`** (read-only)
- **Optional new EMI inquiry:** **`Resolved`** (read-only)

### 13. Expected Audit and Notification Records
- **Existing `FIN-CASE-006`:** 1 audit event + 1 notification (`Case FIN-CASE-006: Resolved`, read).
- **Optional new EMI inquiry:** Case creation, `ai_suggestion_generated`, decision event, and customer submission/resolution notifications.

### 14. Pass/Fail Checklist
- [ ] Admin **Customers** drawer for `FIN-C006` shows `FIN-LN-001` (`EMI INR 46,666.67`, `active`) and all 5 EMI transactions.
- [ ] `FIN-CASE-006` opens cleanly with **`Resolved`** badge, `FIN-REC-006` (`accepted`), and read-only chat lock on both portals.
- [ ] Category filter **`Loans & EMI`** on `/cases` shows `FIN-CASE-006`.
- [ ] Guide limitation clearly honored: no nonexistent overdue/duplicate EMI is claimed.
- [ ] *(If optional new case created)* AI does not fabricate a double EMI debit and admin resolves cleanly.

---

## Test Case 5 — Suspicious Transaction / Security Complaint

### 1. Test Case ID and Name
**TC-05 — Suspicious Transaction / Security Complaint (Existing Case `FIN-CASE-004` — Risk Escalation & Pending KYC)**

### 2. Objective
Verify high-risk handling for an unrecognized large IMPS debit (`FIN-TX-0645`), account-level KYC risk context (`KYC = pending`), separation of **Verified Facts** vs. **Customer Claims**, **`Fraud and Dispute Policy (Demo)`** retrieval, and confirming neither AI nor admin prematurely declares confirmed fraud or closes the case without verified investigation evidence.

### 3. Existing Synthetic Customer
- **Name:** Ananya Iyer
- **Customer ID:** `FIN-C004`
- **Login Email:** `ananya.iyer.04@example.org`
- **Password:** Look up the `FIN-C004` row in `backups/demo_customer_credentials.txt`
- **Profile Snapshot:** Account Type `Premier` | Segment `Business` | KYC Status **`pending`** | Account Status `active`

### 4. Existing Financial Evidence
- **Existing Case:** `FIN-CASE-004`
  - Title: `Unrecognized IMPS debit of INR 38,500`
  - Category / Issue Type: `Fraud & Security` / `Unauthorized Transaction`
  - Initial Status: **`escalated`** | Priority: **`urgent`**
  - Existing Customer Message: *"I did not authorize IMPS transfer FIN-TX-0645 for INR 38,500 to an unknown beneficiary late last night."*
  - Existing AI Recommendation: `FIN-REC-004` (`escalate_for_human_review`, `escalate`, status `pending_review`)
- **Bank Account:** `FIN-ACC-004` (`XXXX-XXXX-4104`)
  - Available Balance: `INR 174,119.60`
  - Ledger Balance: `INR 187,992.13` *(Note the INR 13,872.53 difference between ledger and available balance — treat it as an account-level detail to note, not proof of fraud.)*
- **Target Suspicious Transaction:**

| Field | Verified Database Value |
| --- | --- |
| Transaction ID | `FIN-TX-0645` |
| Type / Method | `IMPS` |
| Direction | `debit` |
| Amount | **`INR 38,500.00`** |
| Status | **`successful`** |
| Reference / UTR | `UTR-FRD-645` |
| Merchant / Beneficiary | **`Unknown Beneficiary`** |
| Timestamp (UTC) | `2026-12-25 17:30:36` |
| Description | `Unrecognized late-night IMPS debit` |

### 5. Preconditions
- Existing seeded case `FIN-CASE-004` is already in **`escalated`** status with **`urgent`** priority.
- `FIN-TX-0645` exists in PostgreSQL.

### 6. Customer Login
1. In **Window 1**, sign in at `http://localhost:3000/login` using `ananya.iyer.04@example.org` and the `FIN-C004` password from `backups/demo_customer_credentials.txt`.
2. Confirm `/dashboard` shows **Welcome, Ananya Iyer**, Available Balance `INR 174,119.60`, and Ledger Balance `INR 187,992.13`.

### 7. Customer Actions
1. Go to **My Support Cases** (`/cases`).
2. Test the **Status** filter set to **`Escalated`** and **Category** filter set to **`Fraud & Security`** — verify `FIN-CASE-004` appears with badge **`Escalated`**.
3. Open `/cases/FIN-CASE-004` and verify messaging is **still enabled** (case is NOT resolved/closed).
4. Open `/notifications` and confirm `Case FIN-CASE-004: Escalated` is displayed.
5. *(Wait for admin's investigation message, or send this proactive precautionary update — copy and paste):*

   ```text
   I still have access to my account and have not shared any OTP or password with anyone. Please confirm what additional alerts or details you need to investigate IMPS transfer UTR-FRD-645 (FIN-TX-0645).
   ```

### 8. Admin Login
1. In **Window 2**, sign in as `admin@supportmind.demo` (password from `.env` → `DEMO_ADMIN_PASSWORD`).

### 9. Admin Actions
1. Open **Support Inbox** (`/admin/cases`), click the **Escalated** filter chip, and open `FIN-CASE-004`.
2. Inspect **A. Customer Information**: confirm `KYC Status` shows **`pending`** and `Account` is `Premier (Business)`.
3. Inspect **AI Case Analysis & Recommendation** (`FIN-REC-004`):
   - **3. Verified Information:** confirms `FIN-C004` (`KYC=pending`) and `FIN-TX-0645` exists in PostgreSQL.
   - **4. Customer Claims:** treats *"I did not authorize IMPS transfer..."* as a **claim** pending verification, NOT proven fraud.
   - **7. Risk Assessment:** highlights high/urgent human-review risk.
   - **10. Policy References:** cites `Fraud and Dispute Policy (Demo)` (mandatory escalation, freeze affected channels, no AI auto-closure).
   *(Optional: click **Run AI Analysis** to refresh analysis against the enriched `Fraud and Dispute Policy (Demo)`.)*
4. **Do NOT click Approve & Resolve or Reject & Resolve.**
5. **Action A — Keep Escalated with Formal Investigation Note:**
   In **Admin Decision**, paste:

   ```text
   Escalated for manual fraud and security investigation. Ledger confirms IMPS debit FIN-TX-0645 (UTR-FRD-645, INR 38,500.00 to Unknown Beneficiary, successful on 2026-12-25) on Premier Business account FIN-ACC-004 (KYC=pending). Fraud is NOT confirmed yet; advising customer to restrict affected payment channels and share alert/device logs before any reimbursement decision.
   ```

   Click **Escalate**.
   - **Why this action is appropriate:** Under `Fraud and Dispute Policy (Demo)`, every unauthorized debit report requires human escalation regardless of amount. Keeping the case **Escalated** ensures no premature fraud declaration, credit, or case closure happens before investigation completes.
6. **Optional Action B — Request More Information (without resolving):**
   If you also want to verify transitioning from `escalated` → `waiting_for_customer`, paste:

   ```text
   Please share the SMS/email alert timestamp for UTR-FRD-645, confirm whether any unfamiliar device signed into your account, and avoid sharing passwords, PINs, or OTPs. Please also confirm once you have frozen affected cards/channels.
   ```

   Click **Request More Information**, and confirm the case remains **active** (not resolved) and Ananya receives an **`Action needed on FIN-CASE-004`** notification.

### 10. AI Expected Behaviour
- Classifies the issue as **`urgent` / high risk** and proposes **`escalate_for_human_review`** (`escalate`).
- Explicitly separates verified DB facts (`FIN-TX-0645` successful `INR 38,500.00` IMPS debit; `KYC = pending`) from the customer's unverified statement (*"I did not authorize..."*).
- Does **not** declare fraud as confirmed without verified evidence.
- Does **not** recommend approving a refund or closing the case automatically.
- Cites `Fraud and Dispute Policy (Demo)` including precautionary advice (freeze affected channels; never ask for OTP/PIN/password).

### 11. Customer Follow-up
1. In **Window 1** (Ananya Iyer), refresh `/notifications`:
   - Confirm **`Case FIN-CASE-004: Escalated`** is present (and **`Action needed on FIN-CASE-004`** if you ran Action B).
2. Open `/cases/FIN-CASE-004`:
   - Confirm badge shows **`Escalated`** (or **`Waiting for Your Response`** if you ran Action B).
   - Confirm the reply box remains **open** and active (NOT read-only).

### 12. Expected Final Status
- **Admin Portal:** **`escalated`** (or **`waiting_for_customer`** if Action B was executed — **do NOT resolve/close prematurely**)
- **Customer Portal:** **`Escalated`** (or **`Waiting for Your Response`**)

### 13. Expected Audit and Notification Records
- **Audit History:** Existing `FIN-CASE-004` seed event + new `escalate` (and optional `request_info`) admin decision event(s) with actor and timestamp.
- **Notifications:** Existing `Case FIN-CASE-004: Escalated` + action-needed notification if `Request More Information` was sent.

### 14. Pass/Fail Checklist
- [ ] Ananya Iyer (`FIN-C004`) sees only her own account (`FIN-ACC-004`, `INR 174,119.60` / `INR 187,992.13`) and `FIN-TX-0645`.
- [ ] Status filter **`Escalated`** and category filter **`Fraud & Security`** display `FIN-CASE-004`.
- [ ] Admin Case Detail flags `KYC = pending`, `priority = urgent`, and `FIN-TX-0645` (`Unknown Beneficiary`, `INR 38,500.00`).
- [ ] AI separates verified facts from customer claims and does **not** declare fraud as confirmed.
- [ ] Admin keeps case **Escalated** (or **Waiting for Your Response**); case is **not** closed prematurely and messaging stays unlocked.
- [ ] No OTP, password, or PIN is requested anywhere in AI output or admin guidance.

---

## 5. Overall Platform Verification Checklist

Complete this checklist after finishing all five scenarios:

### Authentication & Data Isolation
- [ ] Customer login works using email/password from `backups/demo_customer_credentials.txt`.
- [ ] Admin login works using `admin@supportmind.demo` and `.env` `DEMO_ADMIN_PASSWORD`.
- [ ] Every customer sees only their own account summary, transactions, notifications, and support cases.
- [ ] A logged-in customer cannot access `/admin` routes.

### Navigation & UI Clarity
- [ ] Admin Portal shows exactly **4** sidebar sections: **Dashboard**, **Support Inbox**, **Customers**, **Knowledge Base**.
- [ ] Customer Portal shows exactly **5** sidebar sections: **Dashboard**, **My Support Cases**, **AI Assistant**, **Notifications**, **My Profile**.
- [ ] Admin **Customers** drawer cleanly exposes customer **Overview**, **Txns**, **Loans**, **Cases**, and **Audit** tabs.
- [ ] Customer **My Support Cases** (`/cases`) uses financial categories and customer-facing status badges (`Submitted`, `Under Review`, `Waiting for Your Response`, `In Progress`, `Escalated`, `Resolved`, `Closed`).

### End-to-End AI & Decision Workflow
- [ ] Clicking **Run AI Analysis** populates structured sections: Complaint Summary, Root Cause, Verified Facts, Customer Claims, Relevant Transactions (only for financial issues), Missing Info, Risk Assessment, Recommended Action, Suggested Reply, and Policy References.
- [ ] All 7 `DOC-FIN-*` policies are visible and `indexed` under Admin **Knowledge Base** (`/admin/knowledge`).
- [ ] AI recommendations remain **advisory only** and never auto-approve refunds or close fraud disputes.
- [ ] All four admin decision buttons function accurately: **Approve & Resolve**, **Reject & Resolve**, **Request More Information**, and **Escalate**.
- [ ] Duplicate final decisions are prevented after resolution (`Finalized` lock).

### Notifications, Chat Lifecycle & Audit Trail
- [ ] Important notifications are delivered without flooding minor/internal AI events.
- [ ] Active cases allow back-and-forth messaging between customer and admin.
- [ ] Resolved/closed cases lock messaging as **read-only history** on both Customer and Admin portals.
- [ ] Audit History records every AI run and admin decision with actor identity and timestamp.
