import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Briefcase,
  CheckCircle2,
  FileText,
  Sparkles,
  UploadCloud,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import {
  EmptyState,
  ErrorBanner,
  ScoreBadge,
  SkeletonCard,
  SkeletonRows,
  StatusBadge,
} from "../components/Badges";
import type { DashboardStats, Job } from "../types";
import { formatRelativeDate } from "../utils/format";

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);
  const [seedNotice, setSeedNotice] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsRes, jobsRes] = await Promise.all([
        api.getDashboardStats(),
        api.listJobs(),
      ]);
      setStats(statsRes);
      setJobs(jobsRes.items.slice(0, 5));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleLoadSamples = async () => {
    setSeeding(true);
    setError(null);
    setSeedNotice(null);
    try {
      const res = await api.seedSampleJobs();
      setSeedNotice(
        res.created > 0
          ? `Loaded ${res.created} sample job(s) (${res.skipped_existing} already existed).`
          : `All ${res.skipped_existing} sample jobs are already loaded.`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load sample jobs.");
    } finally {
      setSeeding(false);
    }
  };

  const kpiCards = [
    {
      label: "Total Candidates",
      value: stats?.total_candidates ?? 0,
      hint: "Extracted profiles",
      icon: Users,
      accent: "bg-[#6C5CE7]/10 text-[#6C5CE7]",
    },
    {
      label: "Total Job Openings",
      value: stats?.total_jobs ?? 0,
      hint: "Active & closed roles",
      icon: Briefcase,
      accent: "bg-[#3B82F6]/10 text-[#3B82F6]",
    },
    {
      label: "Resumes Processed",
      value: stats?.resumes_processed ?? 0,
      hint: "Readable PDF & DOCX",
      icon: FileText,
      accent: "bg-[#1E2A5A]/10 text-[#1E2A5A]",
    },
    {
      label: "Candidates Shortlisted",
      value: stats?.candidates_shortlisted ?? 0,
      hint: "Human-reviewed",
      icon: CheckCircle2,
      accent: "bg-emerald-50 text-emerald-600",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            Recruitment Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Track job openings, uploaded resumes, and AI-assisted screening progress.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleLoadSamples}
            disabled={seeding}
            className="btn-secondary"
          >
            <Sparkles className="h-4 w-4 text-[#6C5CE7]" />
            {seeding ? "Loading..." : "Load Sample Jobs"}
          </button>
          <Link to="/upload" className="btn-accent">
            <UploadCloud className="h-4 w-4" />
            Upload Resumes
          </Link>
        </div>
      </div>

      {seedNotice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {seedNotice}
        </div>
      )}

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)
          : kpiCards.map(({ label, value, hint, icon: Icon, accent }) => (
              <div
                key={label}
                className="card p-5 transition-shadow hover:shadow-card-hover"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                      {label}
                    </p>
                    <p className="mt-2 text-3xl font-bold text-[#1E2A5A] tabular-nums">
                      {value}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">{hint}</p>
                  </div>
                  <div className={`rounded-xl p-2.5 ${accent}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                </div>
              </div>
            ))}
      </div>

      {/* Chart + Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#1E2A5A]">
                Candidate Score Distribution
              </h2>
              <p className="text-xs text-slate-500">
                Job-relevance indicator bands (green ≥ 75, amber 50–74, red &lt; 50)
              </p>
            </div>
          </div>

          {loading ? (
            <div className="h-64 animate-pulse rounded-xl bg-slate-100" />
          ) : stats && stats.score_distribution.some((b) => b.count > 0) ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={stats.score_distribution}
                  margin={{ top: 10, right: 12, left: -12, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 12, fill: "#475569" }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 12, fill: "#475569" }}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "12px",
                      border: "1px solid #E2E8F0",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" name="Candidates" radius={[8, 8, 0, 0]}>
                    {stats.score_distribution.map((entry) => (
                      <Cell key={entry.label} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState
              icon={<Users className="h-6 w-6" />}
              title="No candidates screened yet"
              description="Upload PDF or DOCX resumes for a job opening to see candidate match score distribution here."
              action={
                <Link to="/upload" className="btn-primary">
                  Go to Upload Resumes
                </Link>
              }
            />
          )}
        </div>

        {/* Recent Activity */}
        <div className="card flex flex-col">
          <div className="border-b border-slate-100 px-5 py-4">
            <h2 className="text-base font-semibold text-[#1E2A5A]">
              Recent Screening Activity
            </h2>
          </div>
          {loading ? (
            <SkeletonRows rows={4} />
          ) : stats && stats.recent_activity.length > 0 ? (
            <ul className="divide-y divide-slate-100">
              {stats.recent_activity.map((item) => (
                <li key={`${item.type}-${item.id}`} className="px-5 py-3.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-800">
                        {item.title}
                      </p>
                      <p className="truncate text-xs text-slate-500">
                        {item.subtitle}
                      </p>
                    </div>
                    {item.score !== null && <ScoreBadge score={item.score} />}
                  </div>
                  <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
                    <StatusBadge status={item.status} />
                    <span>{formatRelativeDate(item.timestamp)}</span>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <div className="p-6 text-center text-sm text-slate-500">
              No recent activity yet. Screened candidates and human reviews will appear here.
            </div>
          )}
        </div>
      </div>

      {/* Recent Job Openings */}
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h2 className="text-base font-semibold text-[#1E2A5A]">
            Recent Job Openings
          </h2>
          <Link
            to="/jobs"
            className="text-xs font-semibold text-[#6C5CE7] hover:underline"
          >
            Manage all jobs →
          </Link>
        </div>

        {loading ? (
          <SkeletonRows rows={3} />
        ) : jobs.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<Briefcase className="h-6 w-6" />}
              title="No job openings yet"
              description="Create your first job opening or load the 2 sample jobs from sample-data/ to begin."
              action={
                <div className="flex flex-wrap justify-center gap-2">
                  <button
                    onClick={handleLoadSamples}
                    disabled={seeding}
                    className="btn-secondary"
                  >
                    {seeding ? "Loading..." : "Load Sample Jobs"}
                  </button>
                  <Link to="/jobs" className="btn-primary">
                    Create Job Opening
                  </Link>
                </div>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">Job Title</th>
                  <th className="px-5 py-3">Department</th>
                  <th className="px-5 py-3">Min Exp</th>
                  <th className="px-5 py-3">Resumes</th>
                  <th className="px-5 py-3">Shortlisted</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="px-5 py-3.5 font-medium text-[#1E2A5A]">
                      {job.title}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {job.department || "—"}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {job.min_experience_years} yr{job.min_experience_years === 1 ? "" : "s"}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600 tabular-nums">
                      {job.resume_count}
                    </td>
                    <td className="px-5 py-3.5 text-emerald-700 font-medium tabular-nums">
                      {job.shortlisted_count}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        to={`/candidates?job_id=${job.id}`}
                        className="text-xs font-semibold text-[#3B82F6] hover:underline"
                      >
                        View candidates
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
