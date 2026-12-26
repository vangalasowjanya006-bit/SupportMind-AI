import type {
  AgentUser,
  AiRecommendation,
  AiSuggestionResponse,
  ApprovalItem,
  AssistantChatResponse,
  AuditHistoryPage,
  CaseDetail,
  CaseListItem,
  ConversationDetail,
  ConversationSummary,
  Customer,
  CustomerFinanceOverview,
  CustomerProfileDetail,
  DashboardMetrics,
  ExplorerRecordDetail,
  ExplorerTablePage,
  ExplorerTableSummary,
  KnowledgeDocument,
  KnowledgeSearchResult,
  NotificationItem,
  PaymentProviderStatus,
  PublicDatasetOverview,
  RefundRequest,
  ReportsOverview,
  SupportSubmitResponse,
  SystemStatus,
  TokenResponse,
  Transaction,
  UserProfile,
} from "../types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";
const TOKEN_KEY = "eas_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  isFormData = false
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};

  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (options.headers) {
    Object.assign(headers, options.headers as Record<string, string>);
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  const contentType = res.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    data = await res.json();
  }

  if (!res.ok) {
    const errObj = data as { error?: { message?: string; code?: string }; detail?: string } | null;
    const message =
      errObj?.error?.message ||
      errObj?.detail ||
      `Request failed (${res.status})`;
    const code = errObj?.error?.code || "api_error";
    throw new ApiError(message, res.status, code);
  }

  return data as T;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: { email: string; full_name: string; password: string; plan?: string }) =>
    request<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request<UserProfile>("/api/auth/me"),
  updateProfile: (payload: { full_name?: string; plan?: string }) =>
    request<UserProfile>("/api/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  logout: () => request<{ message: string }>("/api/auth/logout", { method: "POST" }),

  // Admin Agents
  listAgents: () => request<AgentUser[]>("/api/admin/agents"),

  // Customers
  listCustomers: (search?: string) => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    return request<Customer[]>(`/api/customers${qs}`);
  },
  getCustomerProfile: (customerId: string) =>
    request<CustomerProfileDetail>(`/api/customers/${encodeURIComponent(customerId)}`),
  getCustomerTransactions: (customerId: string) =>
    request<Transaction[]>(`/api/customers/${encodeURIComponent(customerId)}/transactions`),

  // AI Assistant (separate from formal case creation)
  assistantChat: (payload: { message: string; conversation_id?: string | null }) =>
    request<AssistantChatResponse>("/api/assistant/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Support & Cases
  submitComplaint: (payload: {
    message: string;
    conversation_id?: string | null;
    customer_id?: string | null;
    title?: string | null;
  }) =>
    request<SupportSubmitResponse>("/api/support/complaints", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createCase: (payload: {
    title: string;
    category: string;
    issue_type?: string | null;
    message: string;
    priority: "low" | "normal" | "high" | "urgent";
    transaction_id?: string | null;
  }) =>
    request<CaseDetail>("/api/cases", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listCases: (params?: {
    status?: string;
    category?: string;
    priority?: string;
    search?: string;
    date_from?: string;
    date_to?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.category) sp.set("category", params.category);
    if (params?.priority) sp.set("priority", params.priority);
    if (params?.search) sp.set("search", params.search);
    if (params?.date_from) sp.set("date_from", params.date_from);
    if (params?.date_to) sp.set("date_to", params.date_to);
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<CaseListItem[]>(`/api/cases${qs}`);
  },
  getCase: (caseId: string) =>
    request<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}`),
  postCaseMessage: (caseId: string, message: string, newStatus?: string) =>
    request<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/messages`, {
      method: "POST",
      body: JSON.stringify({ message, new_status: newStatus || null }),
    }),
  aiSuggestCase: (caseId: string) =>
    request<AiSuggestionResponse>(`/api/cases/${encodeURIComponent(caseId)}/ai-suggest`, {
      method: "POST",
    }),
  applyCaseDecision: (
    caseId: string,
    payload: {
      decision: "approve_resolve" | "reject_resolve" | "request_info" | "escalate";
      reason: string;
    }
  ) =>
    request<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMyFinance: () => request<CustomerFinanceOverview>("/api/finance/me"),
  getCustomerFinance: (customerId: string) =>
    request<CustomerFinanceOverview>(`/api/finance/customers/${encodeURIComponent(customerId)}`),
  updateCase: (
    caseId: string,
    payload: {
      status?: string;
      priority?: string;
      note?: string;
      resolution_note?: string | null;
      assigned_to_user_id?: string | null;
    }
  ) =>
    request<CaseDetail>(`/api/cases/${encodeURIComponent(caseId)}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Conversations
  listConversations: () => request<ConversationSummary[]>("/api/conversations"),
  getConversation: (conversationId: string) =>
    request<ConversationDetail>(`/api/conversations/${encodeURIComponent(conversationId)}`),
  sendMessage: (conversationId: string, message: string) =>
    request<SupportSubmitResponse>(
      `/api/conversations/${encodeURIComponent(conversationId)}/messages`,
      {
        method: "POST",
        body: JSON.stringify({ message }),
      }
    ),
  convertConversationToCase: (
    conversationId: string,
    payload: {
      title: string;
      category: string;
      priority: "low" | "normal" | "high" | "urgent";
      description?: string;
    }
  ) =>
    request<CaseDetail>(
      `/api/conversations/${encodeURIComponent(conversationId)}/create-case`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  // Approvals (Admin)
  listApprovals: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<ApprovalItem[]>(`/api/approvals${qs}`);
  },
  approveAction: (approvalId: string, comments: string) =>
    request<ApprovalItem>(`/api/approvals/${encodeURIComponent(approvalId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ comments }),
    }),
  rejectAction: (approvalId: string, comments: string) =>
    request<ApprovalItem>(`/api/approvals/${encodeURIComponent(approvalId)}/reject`, {
      method: "POST",
      body: JSON.stringify({ comments }),
    }),

  // Knowledge Base
  listDocuments: () => request<KnowledgeDocument[]>("/api/knowledge/documents"),
  uploadDocument: (file: File, title: string, category: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title.trim()) form.append("title", title.trim());
    form.append("category", category);
    return request<KnowledgeDocument>(
      "/api/knowledge/documents",
      { method: "POST", body: form },
      true
    );
  },
  reprocessDocument: (documentId: string) =>
    request<KnowledgeDocument>(
      `/api/knowledge/documents/${encodeURIComponent(documentId)}/reprocess`,
      { method: "POST" }
    ),
  deleteDocument: (documentId: string) =>
    request<void>(`/api/knowledge/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
    }),
  searchKnowledge: (query: string, limit = 5) =>
    request<KnowledgeSearchResult[]>("/api/knowledge/search", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    }),

  // Dashboard, Reports & System (Admin)
  getDashboardMetrics: () => request<DashboardMetrics>("/api/dashboard/metrics"),
  getReportsOverview: (params?: { range?: string; start_date?: string; end_date?: string }) => {
    const sp = new URLSearchParams();
    if (params?.range) sp.set("range", params.range);
    if (params?.start_date) sp.set("start_date", params.start_date);
    if (params?.end_date) sp.set("end_date", params.end_date);
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<ReportsOverview>(`/api/reports/overview${qs}`);
  },
  getPublicDatasetOverview: () => request<PublicDatasetOverview>("/api/reports/public-dataset"),
  getSystemStatus: () => request<SystemStatus>("/api/system/status"),

  // Database Explorer (Admin, Read-Only)
  listExplorerTables: () => request<ExplorerTableSummary[]>("/api/explorer/tables"),
  getExplorerTable: (
    tableName: string,
    params?: { search?: string; status?: string; page?: number; page_size?: number }
  ) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.status) sp.set("status", params.status);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.page_size) sp.set("page_size", String(params.page_size));
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<ExplorerTablePage>(
      `/api/explorer/tables/${encodeURIComponent(tableName)}${qs}`
    );
  },
  getExplorerRecord: (tableName: string, recordId: string) =>
    request<ExplorerRecordDetail>(
      `/api/explorer/tables/${encodeURIComponent(tableName)}/${encodeURIComponent(recordId)}`
    ),

  // Transactions & Payment Provider Status
  listTransactions: (params?: { search?: string; status?: string; sandbox_only?: boolean }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.status) sp.set("status", params.status);
    if (params?.sandbox_only !== undefined) sp.set("sandbox_only", String(params.sandbox_only));
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<Transaction[]>(`/api/transactions${qs}`);
  },
  getTransaction: (transactionId: string) =>
    request<Transaction>(`/api/transactions/${encodeURIComponent(transactionId)}`),
  getPaymentStatus: () => request<PaymentProviderStatus>("/api/payments/status"),

  // Refund Requests
  listRefundRequests: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<RefundRequest[]>(`/api/refund-requests${qs}`);
  },
  createRefundRequest: (payload: {
    case_id: string;
    transaction_id?: string | null;
    amount: number;
    currency?: string;
    reason: string;
  }) =>
    request<RefundRequest>("/api/refund-requests", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  decideRefundRequest: (
    refundRequestId: string,
    payload: { decision: "approve" | "reject" | "request_more_information"; notes: string }
  ) =>
    request<RefundRequest>(`/api/refund-requests/${encodeURIComponent(refundRequestId)}/decide`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // AI Recommendations (Admin)
  listRecommendations: (params?: { status?: string; case_id?: string; data_source?: string }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.case_id) sp.set("case_id", params.case_id);
    if (params?.data_source) sp.set("data_source", params.data_source);
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<AiRecommendation[]>(`/api/recommendations${qs}`);
  },
  reviewRecommendation: (
    recommendationId: string,
    payload: { status: "accepted" | "overridden" | "rejected"; notes: string }
  ) =>
    request<AiRecommendation>(
      `/api/recommendations/${encodeURIComponent(recommendationId)}/review`,
      { method: "POST", body: JSON.stringify(payload) }
    ),

  // Notifications
  listNotifications: () => request<NotificationItem[]>("/api/notifications"),
  markNotificationRead: (notificationId: string) =>
    request<NotificationItem>(`/api/notifications/${encodeURIComponent(notificationId)}/read`, {
      method: "PATCH",
    }),
  markAllNotificationsRead: () =>
    request<{ updated: number }>("/api/notifications/read-all", { method: "POST" }),

  // Demo helpers (dev/local only)
  getDemoAccounts: () =>
    request<{
      available: boolean;
      admin: { role: string; label: string; email: string; password: string | null };
      scenario_customers: Array<{
        customer_id: string;
        full_name: string;
        email: string;
        password: string;
        scenario_id: string;
        scenario_name: string;
        case_ref: string;
        focus: string;
      }>;
      other_customers: Array<{
        customer_id: string;
        full_name: string;
        email: string;
        password: string;
      }>;
      total_demo_customers: number;
    }>("/api/demo/accounts"),
  getDemoTestingGuide: () =>
    request<{
      available: boolean;
      demo_accounts_enabled?: boolean;
      overview: string;
      status_mapping: Array<{ internal: string; customer: string; messaging: string }>;
      scenarios: Array<{
        id: string;
        title: string;
        heading: string;
        overview: string;
        customer_info: string;
        evidence: string;
        preconditions: string;
        customer_login: string;
        customer_actions: string;
        admin_login: string;
        admin_actions: string;
        ai_expected: string;
        customer_followup: string;
        expected_status: string;
        audit_notifications: string;
        checklist: string;
      }>;
    }>("/api/demo/testing-guide"),

  // Audit History (Admin)
  listAuditEvents: (params?: {
    search?: string;
    event_type?: string;
    page?: number;
    page_size?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.event_type) sp.set("event_type", params.event_type);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.page_size) sp.set("page_size", String(params.page_size));
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return request<AuditHistoryPage>(`/api/audit-events${qs}`);
  },
};
