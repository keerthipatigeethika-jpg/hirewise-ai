import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Download, FileSpreadsheet, Users } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import {
  EmptyState,
  ErrorBanner,
  SkeletonCard,
} from "../components/Badges";
import type { AnalyticsSummary } from "../types";

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getAnalyticsSummary()
      .then((res) => setData(res))
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load analytics."
        )
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            Reports & Analytics
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Job-wise candidate distribution, match score overview, and downloadable CSV reports.
          </p>
        </div>

        <a
          href={api.getCsvExportUrl()}
          download
          className="btn-primary"
        >
          <FileSpreadsheet className="h-4 w-4" />
          Download All Candidates (CSV)
        </a>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : !data || data.total_screened === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="No analytics data yet"
          description="Screen candidates against at least one job opening to see job-wise charts and export CSV/PDF reports."
          action={
            <Link to="/upload" className="btn-primary">
              Upload & Screen Resumes
            </Link>
          }
        />
      ) : (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="card p-5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Total Screened
              </p>
              <p className="mt-2 text-3xl font-bold text-[#1E2A5A] tabular-nums">
                {data.total_screened}
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Average Score
              </p>
              <p className="mt-2 text-3xl font-bold text-[#6C5CE7] tabular-nums">
                {data.average_score}/100
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Shortlisted
              </p>
              <p className="mt-2 text-3xl font-bold text-emerald-600 tabular-nums">
                {data.status_counts.Shortlisted || 0}
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Pending Review
              </p>
              <p className="mt-2 text-3xl font-bold text-slate-700 tabular-nums">
                {data.status_counts.Pending || 0}
              </p>
            </div>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="card p-5">
              <h2 className="mb-1 text-base font-semibold text-[#1E2A5A]">
                Match Score Visualization
              </h2>
              <p className="mb-4 text-xs text-slate-500">
                Distribution across Strong (75+), Moderate (50–74), and Low (&lt; 50) bands
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.score_bands} margin={{ left: -14 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Candidates" radius={[8, 8, 0, 0]}>
                      {data.score_bands.map((b) => (
                        <Cell key={b.label} fill={b.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5">
              <h2 className="mb-1 text-base font-semibold text-[#1E2A5A]">
                Job-Wise Candidate Distribution
              </h2>
              <p className="mb-4 text-xs text-slate-500">
                Compare screening volume and human status decisions per role
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.job_distribution} margin={{ left: -14 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="job_title" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="shortlisted" stackId="a" fill="#16A34A" name="Shortlisted" />
                    <Bar dataKey="on_hold" stackId="a" fill="#D97706" name="On hold" />
                    <Bar dataKey="pending" stackId="a" fill="#3B82F6" name="Pending" />
                    <Bar dataKey="rejected" stackId="a" fill="#DC2626" name="Rejected" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Per-job CSV export table */}
          <div className="card overflow-hidden">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-base font-semibold text-[#1E2A5A]">
                Job-Wise Screening Summary
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">Job Opening</th>
                    <th className="px-5 py-3">Screened</th>
                    <th className="px-5 py-3">Avg Score</th>
                    <th className="px-5 py-3">Shortlisted</th>
                    <th className="px-5 py-3">Pending</th>
                    <th className="px-5 py-3 text-right">Export CSV</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.job_distribution.map((row) => (
                    <tr key={row.job_id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5 font-medium text-[#1E2A5A]">
                        {row.job_title}
                      </td>
                      <td className="px-5 py-3.5 tabular-nums">{row.total_screened}</td>
                      <td className="px-5 py-3.5 tabular-nums">{row.average_score}/100</td>
                      <td className="px-5 py-3.5 font-medium text-emerald-700 tabular-nums">
                        {row.shortlisted}
                      </td>
                      <td className="px-5 py-3.5 tabular-nums">{row.pending}</td>
                      <td className="px-5 py-3.5 text-right">
                        <a
                          href={api.getCsvExportUrl(row.job_id)}
                          download
                          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#6C5CE7] hover:underline"
                        >
                          <Download className="h-3.5 w-3.5" />
                          CSV
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <p className="flex items-center gap-2 text-xs text-slate-500">
            <Users className="h-4 w-4 text-[#6C5CE7]" />
            <span>
              Tip: Open any candidate on the{" "}
              <Link to="/candidates" className="font-semibold text-[#3B82F6] hover:underline">
                Candidates
              </Link>{" "}
              page to export their individual PDF screening report.
            </span>
          </p>
        </>
      )}
    </div>
  );
}
