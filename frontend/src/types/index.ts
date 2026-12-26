export type UserRole = "customer" | "admin";

export interface UserProfile {
  user_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  customer_id: string | null;
  plan?: string | null;
  account_status?: string | null;
  is_active: boolean;
  created_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface AgentUser {
  user_id: string;
  email: string;
  full_name: string;
}

export interface Customer {
  customer_id: string;
  name: string;
  email: string | null;
  plan: string;
  status: string;
  data_source?: string;
  created_at: string | null;
}

export interface Transaction {
  transaction_id: string;
  customer_id?: string;
  customer_name?: string | null;
  account_id?: string | null;
  direction?: string;
  merchant_or_beneficiary?: string | null;
  related_reference?: string | null;
  amount: number;
  currency: string;
  transaction_type: string;
  description: string | null;
  payment_method: string | null;
  status: string;
  reference_id: string | null;
  provider_reference?: string | null;
  is_sandbox?: boolean;
  refunded_amount?: number;
  created_at: string | null;
  updated_at?: string | null;
}

export interface BankAccount {
  account_id: string;
  account_type: string;
  status: string;
  account_number: string;
  currency: string;
  opening_balance: number;
  available_balance: number;
  ledger_balance: number;
  opening_date: string | null;
}

export interface Loan {
  loan_id: string;
  loan_type: string;
  principal_amount: number;
  interest_rate: number;
  outstanding_amount: number;
  emi_amount: number;
  tenure_months: number;
  next_due_date: string | null;
  status: string;
}

export interface LoanRepayment {
  repayment_id: string;
  loan_id: string;
  installment_number: number;
  due_date: string;
  paid_date: string | null;
  amount: number;
  status: string;
  transaction_id: string | null;
}

export interface CustomerFinanceOverview {
  customer: {
    customer_id: string;
    name: string;
    email: string | null;
    phone: string | null;
    account_type: string | null;
    customer_segment: string | null;
    kyc_status: string | null;
    status: string;
    plan: string;
    data_source?: string;
    account_opened_at: string | null;
    created_at: string | null;
  };
  accounts: BankAccount[];
  transactions: Transaction[];
  loans: Loan[];
  repayments: LoanRepayment[];
}

export interface CustomerProfileDetail extends Customer {
  transaction_count: number;
  total_completed_spend: number;
  case_count: number;
  transactions: Transaction[];
}

export interface PolicySourceRef {
  document_id: string;
  chunk_id: string | null;
  title: string;
  category: string | null;
  section: string | null;
  snippet: string;
  score: number;
}

export interface WorkflowEvent {
  stage: string;
  status: string;
  summary: string;
  details: Record<string, unknown>;
  created_at: string | null;
}

export interface AuditEvent {
  actor: string;
  actor_role: string;
  event_type: string;
  details: Record<string, unknown>;
  created_at: string | null;
}

export interface ChatMessage {
  message_id: string;
  conversation_id: string;
  case_id: string | null;
  sender_role: "customer" | "assistant" | "system" | "admin" | string;
  content: string;
  metadata: {
    case_id?: string;
    mode?: string;
    sender_name?: string;
    issue_category?: string;
    status?: string;
    action?: string;
    suggested_action?: string;
    refund_amount?: number | null;
    requires_approval?: boolean;
    suggested_actions?: string[];
    policy_sources?: PolicySourceRef[];
    investigation_summary?: string;
    simulated_mode?: boolean;
  };
  created_at: string | null;
}

export interface ConversationSummary {
  conversation_id: string;
  customer_id: string;
  title: string;
  status: string;
  message_count: number;
  latest_message: string | null;
  linked_case_id: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ConversationDetail {
  conversation_id: string;
  customer_id: string;
  title: string;
  status: string;
  context: Record<string, unknown>;
  messages: ChatMessage[];
  linked_case_ids: string[];
  created_at: string | null;
  updated_at: string | null;
}

export interface CaseListItem {
  case_id: string;
  customer_id: string;
  customer_name: string | null;
  conversation_id: string | null;
  title: string;
  message: string;
  status: string;
  priority: string;
  issue_category: string;
  issue_type?: string | null;
  data_source?: string;
  intent: string | null;
  action: string | null;
  refund_amount: number | null;
  requires_approval: boolean;
  assigned_to_user_id: string | null;
  assigned_agent_name: string | null;
  transaction_id?: string | null;
  admin_decision?: string | null;
  resolution_note: string | null;
  resolved_at: string | null;
  latest_update: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ApprovalInCase {
  approval_id: string;
  status: string;
  action_type: string;
  proposed_amount: number | null;
  reviewer: string | null;
  reviewer_comments: string | null;
  created_at: string | null;
  decided_at: string | null;
}

export interface ActionExecution {
  action_id: string;
  action_type: string;
  amount: number | null;
  execution_mode: string;
  status: string;
  verified: boolean;
  executed_by: string;
  result: Record<string, unknown>;
  created_at: string | null;
}

export interface CaseDetail {
  case_id: string;
  customer_id: string;
  customer: {
    customer_id: string;
    name: string;
    email: string | null;
    phone?: string | null;
    account_type?: string | null;
    customer_segment?: string | null;
    kyc_status?: string | null;
    plan: string;
    status: string;
  } | null;
  conversation_id: string | null;
  title: string;
  message: string;
  status: string;
  priority: string;
  issue_category: string;
  issue_type?: string | null;
  data_source?: string;
  intent: string | null;
  intent_confidence: number | null;
  action: string | null;
  refund_amount: number | null;
  reason: string | null;
  investigation_summary: string | null;
  requires_approval: boolean;
  assigned_to_user_id: string | null;
  assigned_agent_name: string | null;
  transaction_id?: string | null;
  admin_decision?: string | null;
  resolution_note: string | null;
  resolved_at: string | null;
  final_response: string | null;
  policy_sources: PolicySourceRef[];
  evidence: Record<string, unknown>;
  domain?: string | null;
  transactions: Transaction[];
  loans?: Array<{
    loan_id: string;
    loan_type: string;
    principal_amount: number;
    interest_rate: number;
    outstanding_amount: number;
    emi_amount: number;
    tenure_months: number;
    next_due_date: string;
    status: string;
  }>;
  repayments?: Array<{
    repayment_id: string;
    loan_id: string;
    installment_number: number;
    due_date: string;
    paid_date: string | null;
    amount: number;
    status: string;
    transaction_id: string | null;
  }>;
  messages: ChatMessage[];
  approvals: ApprovalInCase[];
  executions: ActionExecution[];
  workflow_events: WorkflowEvent[];
  audit_events: AuditEvent[];
  simulated_mode: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface AssistantChatResponse {
  conversation_id: string;
  customer_id: string;
  issue_category: string;
  intent: string | null;
  suggested_action: string | null;
  requires_approval: boolean;
  assistant_message: string;
  suggested_actions: string[];
  policy_sources: PolicySourceRef[];
  investigation_summary: string | null;
  provider_status: string;
  linked_case_id: string | null;
  simulated_mode: boolean;
}

export interface AiSuggestionResponse {
  recommendation_id?: string | null;
  case_id: string;
  issue_category: string;
  recommendation_type?: string | null;
  recommended_action: string;
  reasoning: string;
  verified_facts?: string[];
  customer_claims?: string[];
  missing_information?: string[];
  requires_approval: boolean;
  suggested_reply: string;
  policy_sources: PolicySourceRef[];
  investigation_summary: string | null;
  provider_status: string;
}

export interface PaymentProviderStatus {
  configured: boolean;
  provider: string | null;
  mode: "none" | "sandbox" | "live";
  simulated_execution_mode: boolean;
  webhook_configured: boolean;
  message: string;
  required_env_vars: string[];
}

export interface RefundRequest {
  refund_request_id: string;
  case_id: string;
  customer_id: string;
  customer_name: string | null;
  transaction_id: string | null;
  amount: number;
  currency: string;
  reason: string;
  eligibility_status: string;
  status: string;
  execution_mode: string;
  requested_by: string;
  reviewed_by: string | null;
  review_notes: string | null;
  provider_refund_id: string | null;
  created_at: string | null;
  updated_at: string | null;
  decided_at: string | null;
}

export interface AiRecommendation {
  recommendation_id: string;
  case_id: string;
  case_title: string | null;
  customer_id: string | null;
  refund_request_id: string | null;
  recommendation_type: string;
  recommended_action: string;
  complaint_summary?: string | null;
  predicted_category?: string | null;
  priority_classification?: string | null;
  root_cause_analysis?: string | null;
  risk_indicators?: string[];
  uncertainty_note?: string | null;
  data_source?: string;
  confidence: number | null;
  reasoning: string;
  verified_facts: string[];
  customer_claims: string[];
  missing_information: string[];
  policy_sources: PolicySourceRef[];
  suggested_reply: string | null;
  model_used: string | null;
  status: string;
  reviewed_by: string | null;
  review_notes: string | null;
  created_at: string | null;
  reviewed_at: string | null;
}

export interface NotificationItem {
  notification_id: string;
  case_id: string | null;
  title: string;
  message: string;
  notification_type: string;
  is_read: boolean;
  created_at: string | null;
}

export interface AuditHistoryItem {
  id: number;
  case_id: string | null;
  actor: string;
  actor_role: string;
  event_type: string;
  details: Record<string, unknown>;
  created_at: string | null;
}

export interface AuditHistoryPage {
  items: AuditHistoryItem[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PendingActionItem {
  item_type: string;
  item_id: string;
  case_id: string | null;
  title: string;
  status: string;
  link: string;
}

export interface SupportSubmitResponse {
  case_id: string | null;
  conversation_id: string;
  customer_id: string;
  status: string;
  issue_category: string;
  intent: string | null;
  intent_confidence: number | null;
  action: string | null;
  refund_amount: number | null;
  requires_approval: boolean;
  assistant_message: string;
  suggested_actions: string[];
  policy_sources: PolicySourceRef[];
  investigation_summary: string | null;
  evidence: Record<string, unknown>;
  workflow_events: WorkflowEvent[];
  simulated_mode: boolean;
  provider_status: string;
}

export interface ApprovalItem {
  approval_id: string;
  case_id: string;
  customer_id: string | null;
  customer_name: string | null;
  case_title: string | null;
  case_message: string | null;
  issue_category: string | null;
  action_type: string;
  proposed_amount: number | null;
  evidence: Record<string, unknown>;
  policy_summary: string | null;
  policy_sources: PolicySourceRef[];
  status: string;
  reviewer: string | null;
  reviewer_id: string | null;
  reviewer_comments: string | null;
  simulated_mode: boolean;
  created_at: string | null;
  decided_at: string | null;
}

export interface KnowledgeDocument {
  document_id: string;
  title: string;
  filename: string;
  category: string;
  file_type: string;
  file_size_bytes: number;
  status: string;
  chunk_count: number;
  embedding_model: string | null;
  error_message: string | null;
  uploaded_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface KnowledgeSearchResult {
  document_id: string;
  chunk_id: string;
  title: string;
  category: string;
  section: string | null;
  content: string;
  score: number;
}

export interface DashboardMetrics {
  total_cases: number;
  resolved_cases: number;
  open_cases: number;
  in_progress_cases: number;
  waiting_for_customer_cases: number;
  pending_cases: number;
  pending_approvals: number;
  pending_refunds?: number;
  pending_recommendations?: number;
  escalated_cases: number;
  closed_cases: number;
  high_priority_cases?: number;
  synthetic_customers?: number;
  synthetic_cases?: number;
  public_complaints_count?: number;
  total_transactions?: number;
  successful_payments?: number;
  failed_payments?: number;
  resolution_rate: number | null;
  avg_resolution_hours: number | null;
  total_customers: number;
  indexed_documents: number;
  issue_distribution: { category: string; count: number }[];
  status_distribution: { status: string; count: number }[];
  priority_distribution?: { priority: string; count: number }[];
  monthly_trends?: { date: string; count: number }[];
  pending_actions?: PendingActionItem[];
  recent_activity: {
    event_id: number;
    case_id: string | null;
    actor: string;
    actor_role: string;
    event_type: string;
    details: Record<string, unknown>;
    created_at: string | null;
  }[];
}

export interface ReportsOverview {
  period_label: string;
  start_date: string | null;
  end_date: string | null;
  total_cases: number;
  open_cases: number;
  in_progress_cases: number;
  waiting_for_customer_cases: number;
  pending_approvals: number;
  resolved_cases: number;
  closed_cases: number;
  resolution_rate: number | null;
  avg_resolution_hours: number | null;
  resolved_with_duration_count: number;
  real_transaction_count?: number;
  real_transaction_volume?: number;
  sandbox_transaction_count?: number;
  sandbox_transaction_volume?: number;
  payment_status_breakdown?: { status: string; count: number }[];
  registrations_trend?: { date: string; count: number }[];
  refund_status_breakdown?: { status: string; count: number }[];
  approval_status_breakdown?: { status: string; count: number }[];
  recommendation_outcomes?: { status: string; count: number }[];
  cases_by_category: { category: string; count: number }[];
  cases_by_priority: { priority: string; count: number }[];
  cases_by_status: { status: string; count: number }[];
  creation_trend: { date: string; count: number }[];
  resolution_trend: { date: string; count: number }[];
  customer_workload: {
    customer_id: string;
    customer_name: string;
    total_cases: number;
    open_cases: number;
    resolved_cases: number;
  }[];
}

export interface ExplorerTableSummary {
  table_name: string;
  label: string;
  description: string;
  row_count: number;
  is_empty: boolean;
  has_status: boolean;
}

export interface ExplorerTablePage {
  table_name: string;
  label: string;
  columns: string[];
  rows: Record<string, unknown>[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
  available_statuses: string[];
}

export interface ExplorerRecordDetail {
  table_name: string;
  record_id: string;
  record: Record<string, unknown>;
  relationships: Record<string, unknown>;
}

export interface PublicDatasetOverview {
  total_records: number;
  dataset_name: string;
  publisher: string;
  source_url: string;
  license: string;
  by_category: { category: string; count: number }[];
  samples: {
    source_record_id: string;
    product_category: string;
    sub_issue: string | null;
    complaint_text: string;
    company_response: string | null;
    submitted_date: string | null;
    data_source: string;
  }[];
}

export interface SystemStatus {
  app_name: string;
  environment: string;
  version: string;
  database_status: string;
  pgvector_enabled: boolean;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  embedding_provider: string;
  embedding_dimensions: number;
  auto_refund_max_amount: number;
  refund_eligibility_days: number;
  duplicate_window_hours: number;
  simulated_execution_mode: boolean;
}
