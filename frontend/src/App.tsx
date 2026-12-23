import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api/client";
import { AppLayout } from "./layouts/AppLayout";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { CandidateReportPage } from "./pages/CandidateReportPage";
import { CandidatesPage } from "./pages/CandidatesPage";
import { ComparePage } from "./pages/ComparePage";
import { DashboardPage } from "./pages/DashboardPage";
import { JobsPage } from "./pages/JobsPage";
import { LoginPage } from "./pages/LoginPage";
import { UploadPage } from "./pages/UploadPage";
import type { AuthUser } from "./types";

const TOKEN_KEY = "hirewise_token";

export function App() {
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem(TOKEN_KEY);
    if (!saved) return;
    api
      .getMe(saved)
      .then((profile) => setUser(profile))
      .catch(() => localStorage.removeItem(TOKEN_KEY));
  }, []);

  const handleAuthSuccess = (token: string, profile: AuthUser) => {
    localStorage.setItem(TOKEN_KEY, token);
    setUser(profile);
  };

  const handleLogout = () => {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    api.logout().catch(() => {});
  };

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout user={user} onLogout={handleLogout} />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/candidates" element={<CandidatesPage />} />
          <Route path="/candidates/:id" element={<CandidateReportPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route
            path="/login"
            element={<LoginPage onAuthSuccess={handleAuthSuccess} />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
