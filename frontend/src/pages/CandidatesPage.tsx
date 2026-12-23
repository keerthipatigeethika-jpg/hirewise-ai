import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  GitCompare,
  History,
  MessageSquareText,
  Quote,
  Search,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import {
  EmptyState,
  ErrorBanner,
  ScoreBadge,
  SkeletonRows,
  StatusBadge,
} from "../components/Badges";
import type {
  Job,
  ScreeningDetail,
  ScreeningItem,
  ScreeningStatus,
} from "../types";
import { blindLabel, formatRelativeDate, getScoreStyles } from "../utils/format";

function SourceTag({ source }: { source: string }) {
  const isExplicit = source === "explicit";
  return (
    <span
      className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
        isExplicit
          ? "bg-blue-50 text-blue-700 border border-blue-200"
          : "bg-purple-50 text-purple-700 border border-purple-200"
      }`}
    >
      {isExplicit ? "Explicit" : "AI Inferred"}
    </span>
  );
}

export function CandidatesPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [items, setItems] = useState<ScreeningItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [jobFilter, setJobFilter] = useState(searchParams.get("job_id") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [sortBy, setSortBy] = useState("score_desc");
  const [search, setSearch] = useState("");
  const [blindMode, setBlindMode] = useState(false);

  // Multi-select for side-by-side comparison
  const [compareIds, setCompareIds] = useState<number[]>([]);

  // Side panel & Human Review form state
  const [selectedDetail, setSelectedDetail] = useState<ScreeningDetail | null>(
    null
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [reviewStatus, setReviewStatus] = useState<ScreeningStatus>("Pending");
  const [reviewerName, setReviewerName] = useState("Recruiter");
  const [isOverride, setIsOverride] = useState(false);
  const [reviewReason, setReviewReason] = useState("");
  const [reviewSaving, setReviewSaving] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listJobs()
      .then((res) => setJobs(res.items))
      .catch(() => {});
  }, []);

  const loadResults = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listScreening({
        job_id: jobFilter || undefined,
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        sort_by: sortBy,
      });
      setItems(res.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load candidates."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadResults();
    if (jobFilter) {
      setSearchParams({ job_id: jobFilter }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  }, [jobFilter, statusFilter, sortBy]);

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  };

  const openDetail = async (item: ScreeningItem) => {
    setDetailLoading(true);
    setSelectedDetail(null);
    setReviewFeedback(null);
    setReviewError(null);
    try {
      const detail = await api.getScreeningDetail(item.id);
      setSelectedDetail(detail);
      setReviewStatus(detail.status);
      setIsOverride(false);
      setReviewReason("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load candidate details."
      );
    } finally {
      setDetailLoading(false);
    }
  };

  const needsReason =
    isOverride ||
    (selectedDetail !== null &&
      ((selectedDetail.match_score >= 75 && reviewStatus === "Rejected") ||
        (selectedDetail.match_score < 50 && reviewStatus === "Shortlisted")));

  const handleSaveReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDetail) return;

    if (needsReason && reviewReason.trim().length < 5) {
      setReviewError(
        "Please enter a short reason (at least 5 characters) when overriding the AI suggestion."
      );
      return;
    }

    setReviewSaving(true);
    setReviewError(null);
    setReviewFeedback(null);
    try {
      const res = await api.submitReview(selectedDetail.id, {
        new_status: reviewStatus,
        reviewer_name: reviewerName.trim() || "Recruiter",
        is_override: needsReason,
        reason: reviewReason.trim(),
      });
      setSelectedDetail(res.screening);
      setReviewReason("");
      setIsOverride(false);
      setReviewFeedback(`Saved decision: ${res.decision.new_status}`);
      // Keep ranking table row in sync without losing scroll.
      setItems((prev) =>
        prev.map((row) =>
          row.id === res.screening.id
            ? { ...row, status: res.screening.status }
            : row
        )
      );
    } catch (err) {
      setReviewError(
        err instanceof Error ? err.message : "Could not save review decision."
      );
    } finally {
      setReviewSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            Candidate Ranking
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Click a row for the explainable report & human review, or select 2–4 candidates to compare.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {compareIds.length >= 2 && (
            <button
              onClick={() => navigate(`/compare?ids=${compareIds.join(",")}`)}
              className="btn-primary"
            >
              <GitCompare className="h-4 w-4" />
              Compare Selected ({compareIds.length})
            </button>
          )}

          <button
            onClick={() => setBlindMode((prev) => !prev)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
              blindMode
                ? "border-[#6C5CE7] bg-[#6C5CE7] text-white"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
            title="Hide candidate names and contact details while reviewing scores"
          >
            {blindMode ? (
              <EyeOff className="h-4 w-4" />
            ) : (
              <Eye className="h-4 w-4" />
            )}
            <span>Blind Screening: {blindMode ? "ON" : "OFF"}</span>
          </button>

          <Link to="/upload" className="btn-accent">
            <UploadCloud className="h-4 w-4" />
            Upload More
          </Link>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadResults()}
              placeholder="Search skill, job title, or candidate..."
              className="input-field pl-9"
            />
          </div>
          <select
            value={jobFilter}
            onChange={(e) => setJobFilter(e.target.value)}
            className="input-field"
          >
            <option value="">All Job Openings</option>
            {jobs.map((job) => (
              <option key={job.id} value={job.id}>
                {job.title}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="input-field"
            >
              <option value="">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="Shortlisted">Shortlisted</option>
              <option value="On hold">On hold</option>
              <option value="Rejected">Rejected</option>
            </select>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="input-field"
            >
              <option value="score_desc">High → Low</option>
              <option value="score_asc">Low → High</option>
              <option value="experience_desc">Most Exp</option>
              <option value="newest">Newest</option>
            </select>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      <div className="card overflow-hidden">
        {loading ? (
          <SkeletonRows rows={6} />
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<Users className="h-6 w-6" />}
              title="No candidates yet"
              description="Upload PDF or DOCX resumes and run screening to see ranked candidates here."
              action={
                <Link to="/upload" className="btn-primary">
                  Upload Resumes to Begin
                </Link>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="w-10 px-4 py-3 text-center">
                    <span className="sr-only">Compare</span>
                  </th>
                  <th className="px-4 py-3">Candidate</th>
                  <th className="px-4 py-3">Role & Exp</th>
                  <th className="px-4 py-3">Match Score</th>
                  <th className="px-4 py-3">Matching Skills</th>
                  <th className="px-4 py-3">Missing Required</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => {
                  const displayName = blindMode
                    ? blindLabel(item.candidate_id)
                    : item.candidate_name;
                  const checked = compareIds.includes(item.id);
                  return (
                    <tr
                      key={item.id}
                      onClick={() => openDetail(item)}
                      className="cursor-pointer transition-colors hover:bg-[#6C5CE7]/5"
                    >
                      <td
                        className="px-4 py-3.5 text-center"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleCompare(item.id)}
                          disabled={!checked && compareIds.length >= 4}
                          aria-label={`Select ${displayName} for comparison`}
                          className="h-4 w-4 rounded border-slate-300 text-[#6C5CE7] focus:ring-[#6C5CE7]"
                        />
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="font-semibold text-[#1E2A5A]">
                          {displayName}
                        </p>
                        <p className="text-xs text-slate-500">
                          {blindMode
                            ? "Identity hidden (Blind Screening)"
                            : item.candidate_email || item.resume_filename}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="text-xs font-medium text-slate-700">
                          {item.job_title}
                        </p>
                        <p className="text-xs text-slate-500">
                          {item.total_experience_years.toFixed(1)} yrs ·{" "}
                          {item.education_summary.slice(0, 32)}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <ScoreBadge score={item.match_score} />
                        {item.is_demo_mode && (
                          <span className="mt-1 block text-[10px] font-medium text-amber-700">
                            Demo Mode
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex max-w-[200px] flex-wrap gap-1">
                          {item.matching_skills.length > 0 ? (
                            item.matching_skills.slice(0, 3).map((s) => (
                              <span
                                key={s}
                                className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
                              >
                                {s.split("(")[0].trim()}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs text-slate-400">None</span>
                          )}
                          {item.matching_skills.length > 3 && (
                            <span className="text-[11px] text-slate-400">
                              +{item.matching_skills.length - 3}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex max-w-[200px] flex-wrap gap-1">
                          {item.missing_skills.length > 0 ? (
                            item.missing_skills.slice(0, 3).map((s) => (
                              <span
                                key={s}
                                className="rounded-md bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700"
                              >
                                {s.split("(")[0].trim()}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs font-medium text-emerald-600">
                              All matched
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={item.status} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Candidate Explainable Report & Human Review Side Panel */}
      {(detailLoading || selectedDetail) && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40">
          <div className="h-full w-full max-w-2xl overflow-y-auto bg-white shadow-2xl">
            <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
              <div>
                <h2 className="text-lg font-bold text-[#1E2A5A]">
                  {selectedDetail
                    ? blindMode
                      ? blindLabel(selectedDetail.candidate_id)
                      : selectedDetail.candidate_name
                    : "Loading candidate report..."}
                </h2>
                {selectedDetail && (
                  <p className="text-xs text-slate-500">
                    {selectedDetail.job_title}
                    {!blindMode && selectedDetail.candidate_email
                      ? ` · ${selectedDetail.candidate_email}`
                      : ""}
                    {!blindMode && selectedDetail.candidate_phone
                      ? ` · ${selectedDetail.candidate_phone}`
                      : ""}
                  </p>
                )}
              </div>
              <button
                onClick={() => {
                  setSelectedDetail(null);
                  setDetailLoading(false);
                }}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
                aria-label="Close panel"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {detailLoading && !selectedDetail ? (
              <SkeletonRows rows={6} />
            ) : selectedDetail ? (
              <div className="space-y-6 p-6 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2.5">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <ScoreBadge score={selectedDetail.match_score} showLabel />
                    <StatusBadge status={selectedDetail.status} />
                    {selectedDetail.is_demo_mode && (
                      <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                        Demo Mode
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/candidates/${selectedDetail.id}`}
                      className="btn-secondary py-1.5 px-3 text-xs"
                    >
                      Open Full Report
                    </Link>
                    <a
                      href={api.getPdfExportUrl(selectedDetail.id, blindMode)}
                      download
                      className="btn-secondary py-1.5 px-3 text-xs"
                      title="Download this candidate's explainable screening report as PDF"
                    >
                      <Download className="h-3.5 w-3.5 text-[#6C5CE7]" />
                      Export PDF{blindMode ? " (Blind)" : ""}
                    </a>
                  </div>
                </div>

                {/* Human Review & Override Form */}
                <form
                  onSubmit={handleSaveReview}
                  className="rounded-2xl border border-[#6C5CE7]/30 bg-[#6C5CE7]/5 p-4 space-y-3"
                >
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-[#1E2A5A]">
                    <ShieldCheck className="h-4 w-4 text-[#6C5CE7]" />
                    <span>Human Recruiter Decision & Override</span>
                  </div>
                  <p className="text-xs text-slate-600">
                    AI suggestion:{" "}
                    <strong>{selectedDetail.ai_recommendation}</strong>. You make
                    the final decision.
                  </p>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                        Decision Status
                      </label>
                      <select
                        value={reviewStatus}
                        onChange={(e) =>
                          setReviewStatus(e.target.value as ScreeningStatus)
                        }
                        className="input-field py-2"
                      >
                        <option value="Pending">Pending</option>
                        <option value="Shortlisted">Shortlisted</option>
                        <option value="On hold">On hold</option>
                        <option value="Rejected">Rejected</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                        Reviewer Name
                      </label>
                      <input
                        value={reviewerName}
                        onChange={(e) => setReviewerName(e.target.value)}
                        placeholder="Your name"
                        className="input-field py-2"
                      />
                    </div>
                  </div>

                  <label className="flex items-center gap-2 text-xs text-slate-700">
                    <input
                      type="checkbox"
                      checked={needsReason}
                      onChange={(e) => setIsOverride(e.target.checked)}
                      className="rounded border-slate-300 text-[#6C5CE7]"
                    />
                    <span>Mark as override of AI recommendation (reason required)</span>
                  </label>

                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                      Notes / Override Reason {needsReason ? "*" : "(optional)"}
                    </label>
                    <textarea
                      rows={2}
                      value={reviewReason}
                      onChange={(e) => setReviewReason(e.target.value)}
                      placeholder={
                        needsReason
                          ? "Explain briefly why you are overriding the AI recommendation..."
                          : "Add optional review notes..."
                      }
                      className="input-field py-2"
                    />
                  </div>

                  {reviewError && (
                    <p className="text-xs font-medium text-red-600">
                      {reviewError}
                    </p>
                  )}
                  {reviewFeedback && (
                    <p className="text-xs font-medium text-emerald-700">
                      {reviewFeedback}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={reviewSaving}
                    className="btn-primary py-2 text-xs"
                  >
                    {reviewSaving ? "Saving..." : "Save Human Decision"}
                  </button>
                </form>

                {/* Report Summary */}
                {selectedDetail.report && (
                  <div className="space-y-4">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Explainable Screening Summary
                      </h3>
                      <p className="leading-relaxed text-slate-700">
                        {selectedDetail.report.summary}
                      </p>
                    </div>

                    {/* Strengths */}
                    <div className="space-y-2">
                      <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-700">
                        <CheckCircle2 className="h-4 w-4" />
                        <span>Job-Related Strengths</span>
                      </h3>
                      {selectedDetail.report.strengths.map((item, idx) => (
                        <div
                          key={idx}
                          className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-3 space-y-1.5"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-xs font-medium text-slate-800">
                              {item.point}
                            </p>
                            <SourceTag source={item.source} />
                          </div>
                          {item.evidence && (
                            <p className="flex items-start gap-1.5 text-xs italic text-slate-600">
                              <Quote className="mt-0.5 h-3 w-3 shrink-0 text-emerald-500" />
                              <span>“{item.evidence}”</span>
                            </p>
                          )}
                        </div>
                      ))}
                    </div>

                    {/* Areas to Verify */}
                    {selectedDetail.report.verification_areas.length > 0 && (
                      <div className="space-y-2">
                        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-700">
                          <AlertTriangle className="h-4 w-4" />
                          <span>Areas Requiring Further Verification</span>
                        </h3>
                        {selectedDetail.report.verification_areas.map(
                          (item, idx) => (
                            <div
                              key={idx}
                              className="rounded-xl border border-amber-100 bg-amber-50/40 p-3 space-y-1.5"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <p className="text-xs font-medium text-slate-800">
                                  {item.point}
                                </p>
                                <SourceTag source={item.source} />
                              </div>
                              {item.evidence && (
                                <p className="text-xs text-slate-600">
                                  {item.evidence}
                                </p>
                              )}
                            </div>
                          )
                        )}
                      </div>
                    )}

                    {/* Suggested Interview Questions */}
                    {selectedDetail.report.interview_questions.length > 0 && (
                      <div className="rounded-xl border border-slate-200 p-4 space-y-2">
                        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#1E2A5A]">
                          <MessageSquareText className="h-4 w-4 text-[#3B82F6]" />
                          <span>Suggested Interview Questions</span>
                        </h3>
                        <ol className="list-decimal space-y-1.5 pl-5 text-xs text-slate-700">
                          {selectedDetail.report.interview_questions.map(
                            (q, idx) => (
                              <li key={idx}>{q}</li>
                            )
                          )}
                        </ol>
                      </div>
                    )}
                  </div>
                )}

                {/* Transparent Weight Breakdown */}
                <div className="rounded-xl border border-slate-200 p-4 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Transparent Score Breakdown
                  </h3>
                  {Object.entries(selectedDetail.score_breakdown || {}).map(
                    ([category, info]) => {
                      const st = getScoreStyles(info.score);
                      return (
                        <div key={category} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-semibold capitalize text-slate-700">
                              {category} ({info.weight}% weight)
                            </span>
                            <span className={`font-semibold ${st.text}`}>
                              {Math.round(info.score)}/100 → +
                              {info.weighted_points} pts
                            </span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={`h-full rounded-full ${st.bar}`}
                              style={{ width: `${Math.min(100, info.score)}%` }}
                            />
                          </div>
                          <p className="text-xs text-slate-500">{info.note}</p>
                        </div>
                      );
                    }
                  )}
                </div>

                {/* Human Review Audit Log */}
                {selectedDetail.review_decisions.length > 0 && (
                  <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                    <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                      <History className="h-4 w-4 text-[#6C5CE7]" />
                      <span>Human Review Audit Trail</span>
                    </h3>
                    <ul className="space-y-2 text-xs">
                      {selectedDetail.review_decisions.map((rev) => (
                        <li
                          key={rev.id}
                          className="rounded-lg bg-slate-50 p-2.5 border border-slate-100"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-800">
                              {rev.reviewer_name}: {rev.previous_status} →{" "}
                              {rev.new_status}
                              {rev.is_override && (
                                <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                                  Override
                                </span>
                              )}
                            </span>
                            <span className="text-[11px] text-slate-400">
                              {formatRelativeDate(rev.created_at)}
                            </span>
                          </div>
                          {rev.reason && (
                            <p className="mt-1 text-slate-600">
                              Reason: {rev.reason}
                            </p>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Workflow trace */}
                {selectedDetail.workflow_trace.length > 0 && (
                  <div className="rounded-xl bg-slate-50 p-4 space-y-2">
                    <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#6C5CE7]">
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>5-Agent LangGraph Trace</span>
                    </div>
                    <ol className="space-y-2 text-xs text-slate-600">
                      {selectedDetail.workflow_trace.map((step, idx) => (
                        <li key={idx}>
                          <span className="font-semibold text-slate-800">
                            {idx + 1}. {step.agent}:
                          </span>{" "}
                          {step.summary}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}

                <p className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-500">
                  {selectedDetail.disclaimer}
                </p>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
