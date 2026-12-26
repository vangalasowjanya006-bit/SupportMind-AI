import React, { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { BookOpen, Eye, EyeOff, KeyRound, Lock, ShieldCheck, UserPlus } from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { DemoAccountsModal, TestingGuideModal } from "../components/DemoAccessModals";
import { Button, ErrorBanner, SuccessBanner } from "../components/ui/Primitives";
import { useAuth } from "../contexts/AuthContext";
import { ApiError, api } from "../services/api";

export function LoginPage({ initialMode = "login" }: { initialMode?: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [showDemoAccounts, setShowDemoAccounts] = useState(false);
  const [showTestingGuide, setShowTestingGuide] = useState(false);
  const [demoAccountsEnabled, setDemoAccountsEnabled] = useState(false);

  useEffect(() => {
    api
      .getDemoTestingGuide()
      .then((res) => setDemoAccountsEnabled(Boolean(res.demo_accounts_enabled)))
      .catch(() => setDemoAccountsEnabled(false));
  }, []);

  if (user) {
    return <Navigate to={user.role === "admin" ? "/admin" : "/dashboard"} replace />;
  }

  const switchMode = (next: "login" | "register") => {
    setMode(next);
    setError(null);
    setSuccess(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (mode === "register" && fullName.trim().length < 2) {
      setError("Please enter your full name.");
      return;
    }
    if (mode === "register" && password.length < 6) {
      setError("Password must be at least 6 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      const profile =
        mode === "login"
          ? await login(email.trim(), password)
          : await register({
              email: email.trim(),
              full_name: fullName.trim(),
              password,
            });
      if (mode === "register") {
        setSuccess("Account created successfully. Redirecting...");
      }
      navigate(profile.role === "admin" ? "/admin" : "/dashboard", { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to complete request. Verify the backend server is running."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#0b0f12] text-slate-100">
      <header className="border-b border-white/[0.06]">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link to="/">
            <BrandLogo />
          </Link>
          <div className="text-xs text-slate-400">
            {mode === "login" ? (
              <>
                Need an account?{" "}
                <Link
                  to="/signup"
                  onClick={() => switchMode("register")}
                  className="font-semibold text-teal-400 hover:text-teal-300"
                >
                  Sign up
                </Link>
              </>
            ) : (
              <>
                Already registered?{" "}
                <Link
                  to="/login"
                  onClick={() => switchMode("login")}
                  className="font-semibold text-teal-400 hover:text-teal-300"
                >
                  Sign in
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md space-y-5">
          <div className="rounded-2xl border border-white/[0.08] bg-[#12181d] p-8 shadow-2xl shadow-black/40">
            <div className="mb-6 space-y-1.5">
              <h1 className="text-xl font-semibold text-white">
                {mode === "login" ? "Sign in" : "Create customer account"}
              </h1>
              <p className="text-xs leading-relaxed text-slate-400">
                {mode === "login"
                  ? "Access your customer support portal or admin console."
                  : "Register with your email to submit support cases and use the AI assistant."}
              </p>
            </div>

            {error && (
              <div className="mb-4">
                <ErrorBanner message={error} />
              </div>
            )}
            {success && (
              <div className="mb-4">
                <SuccessBanner message={success} />
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <div>
                  <label
                    htmlFor="auth-name"
                    className="mb-1.5 block text-xs font-medium text-slate-300"
                  >
                    Full Name
                  </label>
                  <input
                    id="auth-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Your full name"
                    className="w-full rounded-lg border px-3.5 py-2.5 text-sm transition"
                  />
                </div>
              )}

              <div>
                <label
                  htmlFor="auth-email"
                  className="mb-1.5 block text-xs font-medium text-slate-300"
                >
                  Email Address
                </label>
                <input
                  id="auth-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-lg border px-3.5 py-2.5 text-sm transition"
                />
              </div>

              <div>
                <label
                  htmlFor="auth-password"
                  className="mb-1.5 block text-xs font-medium text-slate-300"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id="auth-password"
                    type={showPassword ? "text" : "password"}
                    required
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    minLength={mode === "register" ? 6 : 1}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === "register" ? "Minimum 6 characters" : "Enter password"}
                    className="w-full rounded-lg border px-3.5 py-2.5 pr-10 text-sm transition"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-200"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              <Button type="submit" loading={submitting} className="w-full" size="lg">
                {mode === "login" ? (
                  <>
                    <Lock className="h-4 w-4" />
                    Sign In
                  </>
                ) : (
                  <>
                    <UserPlus className="h-4 w-4" />
                    Create Account
                  </>
                )}
              </Button>
            </form>

            <div className="mt-6 border-t border-white/[0.06] pt-4 text-center text-xs text-slate-400">
              {mode === "login" ? (
                <>
                  Don&apos;t have an account?{" "}
                  <Link
                    to="/signup"
                    onClick={() => switchMode("register")}
                    className="font-semibold text-teal-400 hover:text-teal-300"
                  >
                    Create one
                  </Link>
                </>
              ) : (
                <>
                  Already have an account?{" "}
                  <Link
                    to="/login"
                    onClick={() => switchMode("login")}
                    className="font-semibold text-teal-400 hover:text-teal-300"
                  >
                    Sign in
                  </Link>
                </>
              )}
            </div>
          </div>

          {/* Organized For Demo Section (keeps main login form clean) */}
          {mode === "login" && (
            <div className="rounded-xl border border-white/[0.08] bg-[#10151b] p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  For Demo
                </span>
                <span className="text-[11px] text-slate-500">Synthetic data only</span>
              </div>
              <div className={demoAccountsEnabled ? "grid grid-cols-2 gap-2.5" : "grid grid-cols-1"}>
                {demoAccountsEnabled && (
                  <button
                    type="button"
                    onClick={() => setShowDemoAccounts(true)}
                    className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/[0.1] bg-[#151c24] px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-cyan-500/40 hover:text-cyan-300"
                  >
                    <KeyRound className="h-3.5 w-3.5 text-cyan-400" />
                    Demo Accounts
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setShowTestingGuide(true)}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/[0.1] bg-[#151c24] px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-violet-500/40 hover:text-violet-300"
                >
                  <BookOpen className="h-3.5 w-3.5 text-violet-300" />
                  View Testing Guide
                </button>
              </div>
            </div>
          )}

          <div className="flex items-center justify-center gap-2 text-[11px] text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-teal-500" />
            <span>Authenticated via JWT · Customer records strictly isolated</span>
          </div>
        </div>
      </main>

      {demoAccountsEnabled && (
        <DemoAccountsModal
          open={showDemoAccounts}
          onClose={() => setShowDemoAccounts(false)}
          onSelectAccount={(selectedEmail, selectedPassword) => {
            setMode("login");
            setEmail(selectedEmail);
            setPassword(selectedPassword);
            setError(null);
          }}
        />
      )}
      <TestingGuideModal
        open={showTestingGuide}
        onClose={() => setShowTestingGuide(false)}
      />
    </div>
  );
}
