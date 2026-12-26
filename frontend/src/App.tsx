import React, { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Spinner } from "./components/ui/Primitives";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AdminLayout } from "./layouts/AdminLayout";
import { CustomerLayout } from "./layouts/CustomerLayout";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { AdminCaseDetailPage } from "./pages/admin/AdminCaseDetailPage";
import { AdminCasesPage } from "./pages/admin/AdminCasesPage";
import { AdminCustomersPage } from "./pages/admin/AdminCustomersPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminKnowledgeBasePage } from "./pages/admin/AdminKnowledgeBasePage";
import { CaseDetailPage } from "./pages/customer/CaseDetailPage";
import { CreateCasePage } from "./pages/customer/CreateCasePage";
import { CustomerHomePage } from "./pages/customer/CustomerHomePage";
import { CustomerNotificationsPage } from "./pages/customer/CustomerNotificationsPage";
import { CustomerProfilePage } from "./pages/customer/CustomerProfilePage";
import { MyCasesPage } from "./pages/customer/MyCasesPage";
import { SupportChatPage } from "./pages/customer/SupportChatPage";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#090c10]">
        <Spinner label="Checking session..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function RequireAdmin({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#090c10]">
        <Spinner label="Checking permissions..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "admin") return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

function TitleManager() {
  const { user } = useAuth();
  const location = useLocation();

  useEffect(() => {
    if (!user) {
      document.title = "SupportMindAI";
      return;
    }
    if (user.role === "admin" && location.pathname.startsWith("/admin")) {
      document.title = "SupportMindAI Admin";
      return;
    }
    if (user.role === "admin") {
      document.title = "SupportMindAI Admin";
      return;
    }
    document.title = `SupportMindAI | ${user.full_name}`;
  }, [user, location.pathname]);

  return null;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <TitleManager />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage initialMode="login" />} />
          <Route path="/signup" element={<LoginPage initialMode="register" />} />

          {/* Customer Portal (5 Main Sections) */}
          <Route
            element={
              <RequireAuth>
                <CustomerLayout />
              </RequireAuth>
            }
          >
            <Route path="/dashboard" element={<CustomerHomePage />} />
            <Route path="/cases" element={<MyCasesPage />} />
            <Route path="/cases/new" element={<CreateCasePage />} />
            <Route path="/cases/:caseId" element={<CaseDetailPage />} />
            <Route path="/assistant" element={<SupportChatPage />} />
            <Route path="/assistant/:conversationId" element={<SupportChatPage />} />
            <Route path="/notifications" element={<CustomerNotificationsPage />} />
            <Route path="/profile" element={<CustomerProfilePage />} />
            <Route path="/transactions" element={<Navigate to="/dashboard" replace />} />
            <Route path="/chat" element={<Navigate to="/assistant" replace />} />
            <Route path="/chat/:conversationId" element={<SupportChatPage />} />
          </Route>

          {/* Admin Portal (4 Main Sections) */}
          <Route
            path="/admin"
            element={
              <RequireAdmin>
                <AdminLayout />
              </RequireAdmin>
            }
          >
            <Route index element={<AdminDashboardPage />} />
            <Route path="cases" element={<AdminCasesPage />} />
            <Route path="cases/:caseId" element={<AdminCaseDetailPage />} />
            <Route path="customers" element={<AdminCustomersPage />} />
            <Route path="knowledge" element={<AdminKnowledgeBasePage />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
