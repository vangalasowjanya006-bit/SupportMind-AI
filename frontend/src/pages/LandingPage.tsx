import { Link, Navigate } from "react-router-dom";
import { ArrowRight, BookOpen, ShieldCheck, Workflow } from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../contexts/AuthContext";

export function LandingPage() {
  const { user } = useAuth();

  if (user) {
    return <Navigate to={user.role === "admin" ? "/admin" : "/dashboard"} replace />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#0b0f12] text-slate-100">
      <header className="border-b border-white/[0.08]">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-6">
          <BrandLogo />
          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="rounded-lg px-3.5 py-2 text-xs font-medium text-slate-300 transition hover:bg-white/[0.06] hover:text-white"
            >
              Sign In
            </Link>
            <Link
              to="/signup"
              className="rounded-lg bg-teal-500 px-3.5 py-2 text-xs font-semibold text-[#051414] transition hover:bg-teal-400"
            >
              Sign Up
            </Link>
          </div>
        </div>
      </header>

      <main className="flex flex-1 items-center">
        <div className="mx-auto w-full max-w-5xl px-6 py-16">
          <div className="max-w-2xl space-y-5">
            <span className="inline-flex items-center rounded-md border border-teal-500/25 bg-teal-500/10 px-2.5 py-1 text-[11px] font-medium text-teal-300">
              SupportMindAI
            </span>
            <h1 className="text-3xl font-bold tracking-tight text-white sm:text-5xl sm:leading-tight">
              Policy-grounded customer support, backed by human oversight.
            </h1>
            <p className="text-sm leading-relaxed text-slate-400 sm:text-base">
              Submit support cases, consult an AI assistant grounded in your real
              policy knowledge base, and manage resolutions through a structured
              operations console.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                to="/signup"
                className="inline-flex items-center gap-2 rounded-lg bg-teal-500 px-5 py-2.5 text-sm font-semibold text-[#051414] transition hover:bg-teal-400"
              >
                Create Account
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-lg border border-white/[0.12] bg-[#12181d] px-5 py-2.5 text-sm font-medium text-slate-200 transition hover:bg-[#182026]"
              >
                Sign In
              </Link>
            </div>
          </div>

          <div className="mt-14 grid gap-4 sm:grid-cols-3">
            {[
              {
                icon: BookOpen,
                title: "RAG Policy Retrieval",
                desc: "Every AI recommendation cites verified company policy documents stored in pgvector.",
              },
              {
                icon: Workflow,
                title: "Structured Case Workflow",
                desc: "Clear separation between exploratory AI chat and formal, tracked support cases.",
              },
              {
                icon: ShieldCheck,
                title: "Deterministic Approvals",
                desc: "Financial actions and escalations stay gated behind rule checks and admin review.",
              },
            ].map(({ icon: Icon, title, desc }) => (
              <div
                key={title}
                className="rounded-xl border border-white/[0.08] bg-[#12181d] p-5"
              >
                <Icon className="mb-3 h-5 w-5 text-teal-400" />
                <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </main>

      <footer className="border-t border-white/[0.06] py-5 text-center text-xs text-slate-500">
        Enterprise Agentic Support · PostgreSQL + pgvector · Role-based access control
      </footer>
    </div>
  );
}
