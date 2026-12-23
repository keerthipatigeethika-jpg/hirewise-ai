import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Eye, EyeOff, GitCompare, ShieldCheck, Users } from "lucide-react";
import { api } from "../api/client";
import {
  EmptyState,
  ErrorBanner,
  ScoreBadge,
  SkeletonRows,
  StatusBadge,
} from "../components/Badges";
import type { CompareResponse, ScreeningItem } from "../types";
import { blindLabel, getScoreStyles } from "../utils/format";

export function ComparePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [allItems, setAllItems] = useState<ScreeningItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>(() => {
    const raw = searchParams.get("ids") || "";
    return raw
      .split(",")
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isFinite(n) && n > 0)
      .slice(0, 4);
  });
  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [blindMode, setBlindMode] = useState(false);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingCompare, setLoadingCompare] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listScreening({ sort_by: "score_desc" })
      .then((res) => setAllItems(res.items))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load candidates.")
      )
      .finally(() => setLoadingList(false));
  }, []);

  useEffect(() => {
    if (selectedIds.length >= 2) {
      setSearchParams({ ids: selectedIds.join(",") }, { replace: true });
      setLoadingCompare(true);
      setError(null);
      api
        .compareScreening(selectedIds)
        .then((res) => setComparison(res))
        .catch((err) => {
          setComparison(null);
          setError(
            err instanceof Error
              ? err.message
              : "Could not compare selected candidates."
          );
        })
        .finally(() => setLoadingCompare(false));
    } else {
      setComparison(null);
      if (selectedIds.length === 0) setSearchParams({}, { replace: true });
    }
  }, [selectedIds]);

  const toggleId = (id: number) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            Candidate Comparison
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Select 2 to 4 candidates to compare skills, experience, education, projects, and AI explanations side by side.
          </p>
        </div>

        <button
          onClick={() => setBlindMode((prev) => !prev)}
          className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
            blindMode
              ? "border-[#6C5CE7] bg-[#6C5CE7] text-white"
              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          {blindMode ? (
            <EyeOff className="h-4 w-4" />
          ) : (
            <Eye className="h-4 w-4" />
          )}
          <span>Blind Screening: {blindMode ? "ON" : "OFF"}</span>
        </button>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* Selector */}
      <div className="card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#1E2A5A]">
            Pick Candidates to Compare ({selectedIds.length}/4 selected)
          </h2>
          {selectedIds.length > 0 && (
            <button
              onClick={() => setSelectedIds([])}
              className="text-xs font-medium text-red-600 hover:underline"
            >
              Clear selection
            </button>
          )}
        </div>

        {loadingList ? (
          <SkeletonRows rows={2} />
        ) : allItems.length < 2 ? (
          <EmptyState
            icon={<Users className="h-6 w-6" />}
            title="Need at least 2 screened candidates"
            description="Upload and screen multiple resumes first, then return here to compare applicants side by side."
            action={
              <Link to="/upload" className="btn-primary">
                Upload Resumes
              </Link>
            }
          />
        ) : (
          <div className="flex flex-wrap gap-2">
            {allItems.map((item) => {
              const checked = selectedIds.includes(item.id);
              const disabled = !checked && selectedIds.length >= 4;
              const label = blindMode
                ? blindLabel(item.candidate_id)
                : item.candidate_name;
              return (
                <button
                  key={item.id}
                  onClick={() => toggleId(item.id)}
                  disabled={disabled}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium transition-colors ${
                    checked
                      ? "border-[#6C5CE7] bg-[#6C5CE7]/10 text-[#1E2A5A]"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  } disabled:cursor-not-allowed disabled:opacity-40`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${getScoreStyles(item.match_score).bar}`}
                  />
                  <span>{label}</span>
                  <span className="font-semibold tabular-nums">
                    ({Math.round(item.match_score)})
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Comparison Matrix */}
      {loadingCompare ? (
        <div className="card">
          <SkeletonRows rows={6} />
        </div>
      ) : comparison ? (
        <div className="space-y-4">
          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
              <div className="flex items-center gap-2">
                <GitCompare className="h-4 w-4 text-[#6C5CE7]" />
                <h2 className="text-base font-semibold text-[#1E2A5A]">
                  Side-by-Side Comparison · {comparison.job_title}
                </h2>
              </div>
              {comparison.shared_skills.length > 0 && (
                <span className="text-xs text-slate-500">
                  Shared matching skills:{" "}
                  <strong className="text-emerald-700">
                    {comparison.shared_skills.map((s) => s.split("(")[0].trim()).join(", ")}
                  </strong>
                </span>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] border-collapse text-left text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="w-44 border-b border-r border-slate-200 px-4 py-3 text-xs uppercase tracking-wide text-slate-500">
                      Criteria
                    </th>
                    {comparison.candidates.map((cand) => (
                      <th
                        key={cand.id}
                        className="border-b border-slate-200 px-4 py-3 align-top"
                      >
                        <p className="text-sm font-bold text-[#1E2A5A]">
                          {blindMode
                            ? blindLabel(cand.candidate_id)
                            : cand.candidate_name}
                        </p>
                        <p className="text-xs font-normal text-slate-500">
                          {cand.job_title}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          <ScoreBadge score={cand.match_score} />
                          <StatusBadge status={cand.status} />
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {/* Category Score Bars */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Score Breakdown
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top space-y-2">
                        {Object.entries(cand.score_breakdown || {}).map(([cat, info]) => {
                          const st = getScoreStyles(info.score);
                          return (
                            <div key={cat} className="text-xs">
                              <div className="flex justify-between">
                                <span className="capitalize text-slate-600">
                                  {cat} ({info.weight}%)
                                </span>
                                <span className={`font-semibold ${st.text}`}>
                                  {Math.round(info.score)}
                                </span>
                              </div>
                              <div className="mt-0.5 h-1.5 rounded-full bg-slate-100">
                                <div
                                  className={`h-full rounded-full ${st.bar}`}
                                  style={{ width: `${Math.min(100, info.score)}%` }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </td>
                    ))}
                  </tr>

                  {/* Matching Skills */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Matching Required Skills
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top">
                        <div className="flex flex-wrap gap-1">
                          {cand.matching_skills.length > 0 ? (
                            cand.matching_skills.map((s) => (
                              <span
                                key={s}
                                className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700"
                              >
                                {s.split("(")[0].trim()}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs text-slate-400">None</span>
                          )}
                        </div>
                      </td>
                    ))}
                  </tr>

                  {/* Missing Required Skills */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Missing / Unverified
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top">
                        <div className="flex flex-wrap gap-1">
                          {cand.missing_skills.length > 0 ? (
                            cand.missing_skills.map((s) => (
                              <span
                                key={s}
                                className="rounded-md bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700"
                              >
                                {s.split("(")[0].trim()}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs font-medium text-emerald-700">
                              All required skills matched
                            </span>
                          )}
                        </div>
                      </td>
                    ))}
                  </tr>

                  {/* Experience */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Experience
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top text-xs text-slate-700">
                        <p className="font-semibold text-[#1E2A5A]">
                          {cand.total_experience_years.toFixed(1)} years
                        </p>
                        <p className="mt-1 text-slate-500">
                          {cand.report?.experience_assessment}
                        </p>
                      </td>
                    ))}
                  </tr>

                  {/* Education */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Education
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top text-xs text-slate-700">
                        <p className="font-medium">{cand.education_summary}</p>
                        <p className="mt-1 text-slate-500">
                          {cand.report?.education_assessment}
                        </p>
                      </td>
                    ))}
                  </tr>

                  {/* Projects */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      Relevant Projects
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top text-xs text-slate-700">
                        {cand.candidate.projects.length > 0 ? (
                          <ul className="list-disc pl-4 space-y-1">
                            {cand.candidate.projects.slice(0, 3).map((proj, i) => (
                              <li key={i}>
                                <span className="font-medium">
                                  {String(proj.name || "Project")}
                                </span>
                                {proj.description
                                  ? ` — ${String(proj.description).slice(0, 90)}`
                                  : ""}
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <span className="text-slate-400">No projects listed</span>
                        )}
                      </td>
                    ))}
                  </tr>

                  {/* AI Explanation */}
                  <tr>
                    <td className="border-r border-slate-200 bg-slate-50/50 px-4 py-3 text-xs font-semibold text-slate-600">
                      AI Screening Explanation
                    </td>
                    {comparison.candidates.map((cand) => (
                      <td key={cand.id} className="px-4 py-3 align-top text-xs leading-relaxed text-slate-600">
                        {cand.report?.summary || cand.ai_recommendation}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#6C5CE7]" />
            <span>{comparison.disclaimer}</span>
          </div>
        </div>
      ) : allItems.length >= 2 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center text-sm text-slate-500">
          Select at least <strong>2 candidates</strong> above to display the side-by-side comparison table.
        </div>
      ) : null}
    </div>
  );
}
