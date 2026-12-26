import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, FileUp, RefreshCw, Search, Trash2 } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Spinner,
} from "../../components/ui/Primitives";
import { formatDateTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { KnowledgeDocument, KnowledgeSearchResult } from "../../types";

export function AdminKnowledgeBasePage() {
  const [docs, setDocs] = useState<KnowledgeDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Policy");
  const [uploading, setUploading] = useState(false);

  const [query, setQuery] = useState("");
  const [results, setResults] = useState<KnowledgeSearchResult[] | null>(null);
  const [searching, setSearching] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setDocs(await api.listDocuments());
    } catch (err) {
      setError((err as Error).message || "Failed to load documents.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(file, title, category);
      setFile(null);
      setTitle("");
      await load();
    } catch (err) {
      setError((err as Error).message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleReprocess = async (docId: string) => {
    setError(null);
    try {
      await api.reprocessDocument(docId);
      await load();
    } catch (err) {
      setError((err as Error).message || "Failed to re-index document.");
    }
  };

  const handleDelete = async (docId: string) => {
    if (!window.confirm("Delete this document and its indexed chunks?")) return;
    setError(null);
    try {
      await api.deleteDocument(docId);
      await load();
    } catch (err) {
      setError((err as Error).message || "Failed to delete document.");
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setError(null);
    try {
      setResults(await api.searchKnowledge(query.trim(), 4));
    } catch (err) {
      setError((err as Error).message || "Search failed.");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="RAG Sources"
        title="Knowledge Base"
        description="Manage the financial policies and support documents used by AI to answer customer questions and analyse financial support cases."
      />

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <FileUp className="h-4 w-4 text-cyan-400" />
            Upload Document
          </h2>
          <form onSubmit={handleUpload} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Document title (optional)"
                className="rounded-lg border px-3 py-2 text-sm"
              />
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-lg border px-3 py-2 text-sm"
              >
                <option value="Policy">Policy</option>
                <option value="Account">Account</option>
                <option value="Technical">Technical</option>
                <option value="Billing">Billing</option>
                <option value="Refunds">Refunds</option>
                <option value="Escalation">Escalation</option>
                <option value="General">General</option>
              </select>
            </div>
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md,.markdown"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full rounded-lg border border-dashed border-white/[0.14] bg-[#151c24] p-2.5 text-xs text-slate-400 file:mr-3 file:rounded-md file:border-0 file:bg-cyan-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-cyan-500"
            />
            <Button type="submit" size="sm" loading={uploading} disabled={!file}>
              Upload &amp; Index
            </Button>
          </form>
        </Card>

        <Card className="p-5 flex flex-col">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <Search className="h-4 w-4 text-violet-300" />
            Search Indexed Documents
          </h2>
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a policy question to test RAG retrieval..."
              className="flex-1 rounded-lg border px-3 py-2 text-sm"
            />
            <Button type="submit" size="sm" loading={searching} disabled={!query.trim()}>
              Search
            </Button>
          </form>
          {results && (
            <div className="mt-3 max-h-40 space-y-2 overflow-y-auto pr-1 text-xs">
              {results.length === 0 ? (
                <p className="text-slate-400">No matching document chunks found.</p>
              ) : (
                results.map((r) => (
                  <div key={r.chunk_id} className="rounded-lg border border-white/[0.07] bg-[#151c24] p-2.5">
                    <div className="flex justify-between font-semibold text-slate-200">
                      <span>{r.title}</span>
                      <span className="font-mono text-cyan-400">{r.score.toFixed(2)}</span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-slate-400">{r.content}</p>
                  </div>
                ))
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Scrollable Uploaded Document List */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <BookOpen className="h-4 w-4 text-cyan-400" />
            Uploaded Documents ({docs.length})
          </h2>
        </div>

        {loading ? (
          <Spinner label="Loading knowledge base..." />
        ) : docs.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<BookOpen className="h-5 w-5" />}
              title="No documents uploaded"
              description="Upload PDF, DOCX, TXT, or Markdown policy files to ground AI answers and case analysis."
            />
          </div>
        ) : (
          <div className="max-h-[380px] overflow-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="sticky top-0 border-b border-white/[0.08] bg-[#0c1116] text-xs font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-5 py-3">Document Title</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-center">Chunks</th>
                  <th className="px-4 py-3">Uploaded</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {docs.map((doc) => (
                  <tr key={doc.document_id} className="hover:bg-white/[0.03]">
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-white">{doc.title}</div>
                      <div className="text-xs text-slate-400">{doc.filename}</div>
                    </td>
                    <td className="px-4 py-3.5 uppercase font-mono text-xs text-slate-300">
                      {doc.file_type}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={doc.status} />
                    </td>
                    <td className="px-4 py-3.5 text-center font-mono text-slate-200">
                      {doc.chunk_count}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-400 whitespace-nowrap">
                      {formatDateTime(doc.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Re-index document"
                          onClick={() => void handleReprocess(doc.document_id)}
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Delete document"
                          onClick={() => void handleDelete(doc.document_id)}
                          className="hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
