import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  History,
  MessageSquareText,
  Quote,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { api } from "../api/client";
import {
  ErrorBanner,
  ScoreBadge,
  SkeletonRows,
  StatusBadge,
} from "../components/Badges";
import type { ScreeningDetail, ScreeningStatus } from "../types";
import { blindLabel, formatRelativeDate, getScoreStyles } from "../utils/format";

function SourceTag({ source }: { source: string }) {
  const isExplicit = source === "explicit";
  return (
    <span
      className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
        isExplicit
          ? "border border-blue-200 bg-blue-50 text-blue-700"
          : "border border-purple-200 bg-purple-50 text-purple-700"
      }`}
    >
      {isExplicit ? "Explicit" : "AI Inferred"}
    </span>
  );
}

export function CandidateReportPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState<ScreeningDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [blindMode, setBlindMode] = useState(false);

  const [reviewStatus, setReviewStatus] = useState<ScreeningStatus>("Pending");
  const [reviewerName, setReviewerName] = useState("Recruiter");
  const [isOverride, setIsOverride] = useState(false);
  const [reviewReason, setReviewReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);

  useEffect(() => {
    const screeningId = Number(id);
    if (!Number.isFinite(screeningId) || screeningId <= 0) {
      setError("Invalid candidate report ID.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .getScreeningDetail(screeningId)
      .then((res) => {
        setDetail(res);
        setReviewStatus(res.status);
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Could not load candidate report."
        )
      )
      .finally(() => setLoading(false));
  }, [id]);

  const needsReason =
    isOverride ||
    (detail !== null &&
      ((detail.match_score >= 75 && reviewStatus === "Rejected") ||
        (detail.match_score < 50 && reviewStatus === "Shortlisted")));

  const handleSaveReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    if (needsReason && reviewReason.trim().length < 5) {
      setReviewError(
        "Please enter a short reason (at least 5 characters) when overriding the AI suggestion."
      );
      return;
    }
    setSaving(true);
    setReviewError(null);
    setFeedback(null);
    try {
      const res = await api.submitReview(detail.id, {
        new_status: reviewStatus,
        reviewer_name: reviewerName.trim() || "Recruiter",
        is_override: needsReason,
        reason: reviewReason.trim(),
      });
      setDetail(res.screening);
      setReviewReason("");
      setIsOverride(false);
      setFeedback(`Saved human decision: ${res.decision.new_status}`);
    } catch (err) {
      setReviewError(
        err instanceof Error ? err.message : "Could not save review decision."
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="card p-6">
        <SkeletonRows rows={8} />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Link
          to="/candidates"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#3B82F6] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Candidates
        </Link>
        <ErrorBanner message={error || "Candidate report not found."} />
      </div>
    );
  }

  const displayName = blindMode
    ? blindLabel(detail.candidate_id)
    : detail.candidate_name;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div className="space-y-1">
          <Link
            to="/candidates"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[#3B82F6] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Candidates
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            {displayName}
          </h1>
          <p className="text-sm text-slate-500">
            {detail.job_title} · {detail.total_experience_years.toFixed(1)} yrs exp
            {!blindMode && detail.candidate_email ? ` · ${detail.candidate_email}` : ""}
            {!blindMode && detail.candidate_phone ? ` · ${detail.candidate_phone}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setBlindMode((prev) => !prev)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors ${
              blindMode
                ? "border-[#6C5CE7] bg-[#6C5CE7] text-white"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            {blindMode ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            Blind Mode: {blindMode ? "ON" : "OFF"}
          </button>
          <a
            href={api.getPdfExportUrl(detail.id, blindMode)}
            download
            className="btn-primary text-xs"
          >
            <Download className="h-4 w-4" />
            Export PDF{blindMode ? " (Blind)" : ""}
          </a>
        </div>
      </div>

      {/* Top badges */}
      <div className="flex flex-wrap items-center gap-2.5">
        <ScoreBadge score={detail.match_score} showLabel />
        <StatusBadge status={detail.status} />
        {detail.is_demo_mode && (
          <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
            Demo Mode
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left 2 columns: Report details */}
        <div className="space-y-6 lg:col-span-2">
          {detail.report && (
            <div className="card p-5 space-y-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Explainable Screening Summary
              </h2>
              <p className="text-sm leading-relaxed text-slate-700">
                {detail.report.summary}
              </p>
            </div>
          )}

          {/* Skill Match & Gaps */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="card p-5 space-y-2.5">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
                Matching Skills ({detail.matching_skills.length})
              </h2>
              {detail.matching_skills.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {detail.matching_skills.map((s) => (
                    <span
                      key={s}
                      className="rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No required skills matched.</p>
              )}
            </div>
            <div className="card p-5 space-y-2.5">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-red-700">
                Skill Gaps ({detail.missing_skills.length})
              </h2>
              {detail.missing_skills.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {detail.missing_skills.map((s) => (
                    <span
                      key={s}
                      className="rounded-md bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs font-medium text-emerald-700">
                  All required skills matched.
                </p>
              )}
            </div>
          </div>

          {/* Transparent Score Breakdown */}
          <div className="card p-5 space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Transparent Score Breakdown
            </h2>
            {Object.entries(detail.score_breakdown || {}).map(([cat, info]) => {
              const st = getScoreStyles(info.score);
              return (
                <div key={cat} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold capitalize text-slate-700">
                      {cat} ({info.weight}% weight)
                    </span>
                    <span className={`font-semibold ${st.text}`}>
                      {Math.round(info.score)}/100 → +{info.weighted_points} pts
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
            })}
          </div>

          {/* Strengths & Areas to Verify */}
          {detail.report && (
            <>
              <div className="card p-5 space-y-2.5">
                <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" />
                  Job-Related Strengths
                </h2>
                {detail.report.strengths.map((item, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-3 space-y-1"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-medium text-slate-800">{item.point}</p>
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

              {detail.report.verification_areas.length > 0 && (
                <div className="card p-5 space-y-2.5">
                  <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-700">
                    <AlertTriangle className="h-4 w-4" />
                    Areas Requiring Further Verification
                  </h2>
                  {detail.report.verification_areas.map((item, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-amber-100 bg-amber-50/40 p-3 space-y-1"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-medium text-slate-800">{item.point}</p>
                        <SourceTag source={item.source} />
                      </div>
                      {item.evidence && (
                        <p className="text-xs text-slate-600">{item.evidence}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {detail.report.interview_questions.length > 0 && (
                <div className="card p-5 space-y-2">
                  <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#1E2A5A]">
                    <MessageSquareText className="h-4 w-4 text-[#3B82F6]" />
                    Suggested Interview Questions
                  </h2>
                  <ol className="list-decimal space-y-1.5 pl-5 text-xs text-slate-700">
                    {detail.report.interview_questions.map((q, idx) => (
                      <li key={idx}>{q}</li>
                    ))}
                  </ol>
                </div>
              )}
            </>
          )}
        </div>

        {/* Right column: Human review, audit log & agent trace */}
        <div className="space-y-6">
          <form
            onSubmit={handleSaveReview}
            className="card space-y-3 border-[#6C5CE7]/30 bg-[#6C5CE7]/5 p-5"
          >
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-[#1E2A5A]">
              <ShieldCheck className="h-4 w-4 text-[#6C5CE7]" />
              Human Review & Override
            </div>
            <p className="text-xs text-slate-600">
              AI suggestion: <strong>{detail.ai_recommendation}</strong>. You make the final decision.
            </p>
            <div>
              <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                Decision Status
              </label>
              <select
                value={reviewStatus}
                onChange={(e) => setReviewStatus(e.target.value as ScreeningStatus)}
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
                className="input-field py-2"
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={needsReason}
                onChange={(e) => setIsOverride(e.target.checked)}
                className="rounded border-slate-300 text-[#6C5CE7]"
              />
              <span>Override AI recommendation (reason required)</span>
            </label>
            <div>
              <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                Notes / Reason {needsReason ? "*" : "(optional)"}
              </label>
              <textarea
                rows={3}
                value={reviewReason}
                onChange={(e) => setReviewReason(e.target.value)}
                className="input-field py-2"
                placeholder="Explain your decision..."
              />
            </div>
            {reviewError && (
              <p className="text-xs font-medium text-red-600">{reviewError}</p>
            )}
            {feedback && (
              <p className="text-xs font-medium text-emerald-700">{feedback}</p>
            )}
            <button type="submit" disabled={saving} className="btn-primary w-full py-2 text-xs">
              {saving ? "Saving..." : "Save Human Decision"}
            </button>
          </form>

          {detail.review_decisions.length > 0 && (
            <div className="card p-5 space-y-2.5">
              <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                <History className="h-4 w-4 text-[#6C5CE7]" />
                Audit Trail
              </h2>
              <ul className="space-y-2 text-xs">
                {detail.review_decisions.map((rev) => (
                  <li
                    key={rev.id}
                    className="rounded-lg border border-slate-100 bg-slate-50 p-2.5"
                  >
                    <p className="font-semibold text-slate-800">
                      {rev.reviewer_name}: {rev.previous_status} → {rev.new_status}
                      {rev.is_override && (
                        <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">
                          Override
                        </span>
                      )}
                    </p>
                    {rev.reason && <p className="mt-1 text-slate-600">{rev.reason}</p>}
                    <p className="mt-1 text-[11px] text-slate-400">
                      {formatRelativeDate(rev.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {detail.workflow_trace.length > 0 && (
            <div className="card bg-slate-50 p-5 space-y-2">
              <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#6C5CE7]">
                <Sparkles className="h-3.5 w-3.5" />
                5-Agent LangGraph Trace
              </h2>
              <ol className="space-y-2 text-xs text-slate-600">
                {detail.workflow_trace.map((step, idx) => (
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
        </div>
      </div>

      <p className="rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-500">
        {detail.disclaimer}
      </p>
    </div>
  );
}
