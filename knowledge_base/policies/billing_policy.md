# Billing Policy

**Policy ID:** POL-BILLING-001  
**Version:** 2.0  
**Category:** Billing  

## 1. Subscription Billing Cycles
Subscriptions renew automatically at the start of each billing cycle (monthly or annual) using the customer's registered payment method. Customers receive an invoice summary for every completed charge.

## 2. Investigating Billing Discrepancies
When a customer reports an unexpected or duplicate charge:
1. Verify the customer's account record and status.
2. Retrieve the complete transaction history for the customer.
3. Compare transaction amounts, transaction types, descriptions, timestamps, and statuses.
4. Distinguish between **completed charges**, **pending authorizations**, **failed attempts**, and **already refunded entries**.

## 3. Common Billing Scenarios
- **Duplicate completed charge:** Same amount, same transaction type, status `completed`, occurring within 72 hours. Eligible for refund review per the Refund Policy.
- **Pending + completed charge:** Often indicates a temporary authorization hold rather than a true double charge. Advise the customer that pending holds usually clear within 3–5 business days.
- **Failed charge followed by completed charge:** Only the completed charge was settled; no refund is due for the failed attempt.
- **Annual vs. monthly plan confusion:** Confirm which subscription plan the customer is referencing before initiating any refund.

## 4. Invoices & Receipts
Customers can request invoice clarification for any completed charge. Billing investigations must always reference the exact Transaction IDs found in the database.

## 5. Missing Evidence
If no matching transaction exists in the customer's history, ask clarifying questions (such as transaction date, amount, or payment method) or escalate the case. Never fabricate transaction records.
