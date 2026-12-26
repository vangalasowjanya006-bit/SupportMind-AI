import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Bot, FilePlus2 } from "lucide-react";
import { Button, Card, ErrorBanner } from "../../components/ui/Primitives";
import { api } from "../../services/api";
import type { Transaction } from "../../types";

const MANUAL = "Other / Enter Manually";

const FINANCIAL_CATEGORIES: Record<string, string[]> = {
  "Transaction Issues": ["Money Debited But Failed", "Duplicate Transaction", "Incorrect Transaction Amount", "ATM Cash Not Dispensed", "Reversed Not Credited"],
  "Payments & Transfers": ["Bank Transfer Pending", "NEFT Delay", "IMPS Failure", "RTGS Confirmation", "Beneficiary Error"],
  "Refunds": ["Refund Not Received", "Partial Refund Query", "Duplicate Fee Reversal", "Merchant Refund Delay"],
  "Cards & UPI": ["UPI Payment Failure", "Card Payment Failure", "QR Merchant Dispute", "Card Limit Update"],
  "Loans & EMI": ["EMI Deduction Problem", "Loan Repayment Issue", "EMI Date Change", "Foreclosure Quote"],
  "Fraud & Security": ["Unauthorized Transaction", "Suspicious Activity", "Unrecognized Login", "Phishing / Scam Report"],
  "Account Balance": ["Balance Discrepancy", "Pending Hold Clearance", "Account Statement Request"],
  "Account & Authentication": ["Login Problem", "Account Locked", "Password Reset", "Two-Factor Authentication", "Account Access"],
  "General Financial Support": ["KYC Update", "Interest Certificate", "General Enquiry", "Other"],
};

export function CreateCasePage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const cats = Object.keys(FINANCIAL_CATEGORIES);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState(cats[0]);
  const [customCategory, setCustomCategory] = useState("");
  const [issueType, setIssueType] = useState(FINANCIAL_CATEGORIES[cats[0]][0]);
  const [customIssue, setCustomIssue] = useState("");
  const [txId, setTxId] = useState(params.get("tx") || "");
  const [txList, setTxList] = useState<Transaction[]>([]);
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getMyFinance().then((f) => setTxList(f.transactions)).catch(() => {});
  }, []);

  const isCustomCat = category === MANUAL;
  const isCustomIssue = isCustomCat || issueType === MANUAL;

  const handleCat = (val: string) => {
    setCategory(val);
    setIssueType(val === MANUAL ? MANUAL : FINANCIAL_CATEGORIES[val][0]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const finalCat = isCustomCat ? customCategory.trim() : category;
    const finalIssue = isCustomIssue ? customIssue.trim() : issueType;
    if (!finalCat || !finalIssue || title.trim().length < 3 || message.trim().length < 5) {
      setError("Please fill in subject, category, issue type, and description.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.createCase({
        title: title.trim(),
        category: finalCat,
        issue_type: finalIssue,
        priority: finalCat === "Fraud & Security" ? "urgent" : "normal",
        transaction_id: txId || null,
        message: message.trim(),
      });
      navigate(`/cases/${created.case_id}`, { replace: true });
    } catch (err) {
      setError((err as Error).message || "Failed to create support case.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="space-y-1">
        <Link to="/cases" className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to My Support Cases
        </Link>
        <h1 className="text-2xl font-bold text-white">Raise a Support Case</h1>
        <p className="text-sm text-slate-400">
          Submit a financial support complaint linked securely to your customer profile.
        </p>
      </div>

      <Card className="p-6">
        {error && <div className="mb-4"><ErrorBanner message={error} /></div>}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Subject</label>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g., Money debited but UPI transfer failed" className="w-full rounded-lg border px-3.5 py-2.5 text-sm" />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Category</label>
              <select value={category} onChange={(e) => handleCat(e.target.value)} className="w-full rounded-lg border px-3.5 py-2.5 text-sm">
                {cats.map((c) => <option key={c} value={c}>{c}</option>)}
                <option value={MANUAL}>{MANUAL}</option>
              </select>
            </div>
            {!isCustomCat && (
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Issue Type</label>
                <select value={issueType} onChange={(e) => setIssueType(e.target.value)} className="w-full rounded-lg border px-3.5 py-2.5 text-sm">
                  {FINANCIAL_CATEGORIES[category].map((it) => <option key={it} value={it}>{it}</option>)}
                  <option value={MANUAL}>{MANUAL}</option>
                </select>
              </div>
            )}
          </div>

          {isCustomCat && (
            <input required value={customCategory} onChange={(e) => setCustomCategory(e.target.value)} placeholder="Enter custom category" className="w-full rounded-lg border border-cyan-500/40 px-3.5 py-2 text-sm" />
          )}
          {isCustomIssue && (
            <input required value={customIssue} onChange={(e) => setCustomIssue(e.target.value)} placeholder="Enter custom issue type" className="w-full rounded-lg border border-cyan-500/40 px-3.5 py-2 text-sm" />
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Transaction Reference (optional)</label>
            <select value={txId} onChange={(e) => setTxId(e.target.value)} className="w-full rounded-lg border px-3.5 py-2.5 text-sm">
              <option value="">No specific transaction selected</option>
              {txList.slice(0, 40).map((t) => (
                <option key={t.transaction_id} value={t.transaction_id}>
                  {t.transaction_id} — {t.currency} {t.amount.toLocaleString()} ({t.transaction_type}, {t.status})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Description</label>
            <textarea rows={5} required value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Describe what happened, date, amount, or reference ID..." className="w-full rounded-lg border px-3.5 py-2.5 text-sm" />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-white/[0.08]">
            <Link to="/assistant" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-cyan-300">
              <Bot className="h-4 w-4" /> Ask AI Assistant first
            </Link>
            <Button type="submit" loading={submitting}>
              <FilePlus2 className="h-4 w-4" /> Submit Support Case
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
