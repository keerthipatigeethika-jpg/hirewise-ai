import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Play,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { EmptyState, ErrorBanner } from "../components/Badges";
import type {
  BatchResumeUploadResponse,
  BatchScreeningResponse,
  Job,
  ResumeRecord,
} from "../types";
import { formatBytes, formatRelativeDate } from "../utils/format";

export function UploadPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [queuedFiles, setQueuedFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [existingResumes, setExistingResumes] = useState<ResumeRecord[]>([]);
  const [uploading, setUploading] = useState(false);
  const [progressPct, setProgressPct] = useState(0);
  const [progressLabel, setProgressLabel] = useState("");
  const [uploadReport, setUploadReport] =
    useState<BatchResumeUploadResponse | null>(null);
  const [screeningReport, setScreeningReport] =
    useState<BatchScreeningResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadJobs = async () => {
    try {
      const res = await api.listJobs();
      setJobs(res.items);
      if (res.items.length > 0 && !selectedJobId) {
        setSelectedJobId(String(res.items[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load jobs.");
    }
  };

  const loadResumes = async (jobId: string) => {
    if (!jobId) {
      setExistingResumes([]);
      return;
    }
    try {
      const res = await api.listResumes(Number(jobId));
      setExistingResumes(res.items);
    } catch {
      // Keep UI clean; upload banner reports server issues.
    }
  };

  useEffect(() => {
    loadJobs();
  }, []);

  useEffect(() => {
    loadResumes(selectedJobId);
    setUploadReport(null);
    setScreeningReport(null);
  }, [selectedJobId]);

  const addFiles = (incoming: FileList | File[]) => {
    const arr = Array.from(incoming);
    if (!arr.length) return;
    setQueuedFiles((prev) => {
      const seen = new Set(prev.map((f) => `${f.name}-${f.size}`));
      const next = [...prev];
      for (const file of arr) {
        const key = `${file.name}-${file.size}`;
        if (!seen.has(key)) {
          next.push(file);
          seen.add(key);
        }
      }
      return next;
    });
  };

  const isAllowedExt = (name: string) => {
    const lower = name.toLowerCase();
    return lower.endsWith(".pdf") || lower.endsWith(".docx");
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    addFiles(e.dataTransfer.files);
  };

  const handleUploadAndScreen = async (runAiAfter: boolean) => {
    if (!selectedJobId) {
      setError("Please select a job opening first.");
      return;
    }
    if (queuedFiles.length === 0 && !runAiAfter) {
      setError("Please add at least one PDF or DOCX resume.");
      return;
    }

    setUploading(true);
    setError(null);
    setUploadReport(null);
    setScreeningReport(null);

    try {
      if (queuedFiles.length > 0) {
        setProgressPct(25);
        setProgressLabel(
          `Uploading and extracting text from ${queuedFiles.length} file(s)...`
        );
        const upRes = await api.uploadResumes(Number(selectedJobId), queuedFiles);
        setUploadReport(upRes);
        setQueuedFiles([]);
        setProgressPct(runAiAfter ? 60 : 100);
        await loadResumes(selectedJobId);
      }

      if (runAiAfter) {
        setProgressPct(75);
        setProgressLabel(
          "Running the 5-agent LangGraph screening workflow..."
        );
        const screenRes = await api.runJobScreening(Number(selectedJobId));
        setScreeningReport(screenRes);
        setProgressPct(100);
        setProgressLabel("Screening complete!");
        await loadResumes(selectedJobId);
      } else {
        setProgressLabel("Upload and text extraction finished.");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Something went wrong while processing resumes."
      );
      setProgressPct(0);
      setProgressLabel("");
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteResume = async (resumeId: number) => {
    try {
      await api.deleteResume(resumeId);
      await loadResumes(selectedJobId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete resume.");
    }
  };

  const readableCount = existingResumes.filter(
    (r) => r.processing_status !== "failed"
  ).length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
          Upload Resumes & Run Screening
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Select a job opening, upload PDF or Word (.docx) resumes, and run the 5-agent AI screening workflow.
        </p>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {jobs.length === 0 ? (
        <EmptyState
          icon={<UploadCloud className="h-6 w-6" />}
          title="Create a job opening first"
          description="You need at least one job opening before uploading resumes so HireWise AI knows which requirements to screen against."
          action={
            <Link to="/jobs" className="btn-primary">
              Go to Job Openings
            </Link>
          }
        />
      ) : (
        <>
          {/* Step 1: Job selector */}
          <div className="card p-5">
            <label
              htmlFor="job-select"
              className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500"
            >
              1. Select Job Opening
            </label>
            <select
              id="job-select"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              className="input-field max-w-xl"
            >
              {jobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.title}
                  {job.department ? ` — ${job.department}` : ""} ({job.resume_count} resumes)
                </option>
              ))}
            </select>
          </div>

          {/* Step 2: Drag & drop uploader */}
          <div className="card p-5 space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              2. Drop Multiple PDF or DOCX Resumes
            </p>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
                dragActive
                  ? "border-[#6C5CE7] bg-[#6C5CE7]/5"
                  : "border-slate-300 bg-slate-50/70 hover:border-[#6C5CE7]/60 hover:bg-[#6C5CE7]/5"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf,.docx"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files) addFiles(e.target.files);
                  e.target.value = "";
                }}
              />
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#6C5CE7]/10 text-[#6C5CE7]">
                <UploadCloud className="h-6 w-6" />
              </div>
              <p className="text-sm font-semibold text-[#1E2A5A]">
                Drag and drop resumes here, or click to browse
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Supports PDF (.pdf) and Word (.docx) files up to 10 MB each. Bad files are handled safely without crashing.
              </p>
            </div>

            {/* Queued files */}
            {queuedFiles.length > 0 && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span className="font-semibold text-slate-700">
                    Ready to upload ({queuedFiles.length} file
                    {queuedFiles.length === 1 ? "" : "s"})
                  </span>
                  <button
                    onClick={() => setQueuedFiles([])}
                    className="text-red-600 hover:underline"
                  >
                    Clear list
                  </button>
                </div>
                <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
                  {queuedFiles.map((file, idx) => {
                    const valid = isAllowedExt(file.name);
                    return (
                      <li
                        key={`${file.name}-${idx}`}
                        className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <FileText
                            className={`h-4 w-4 shrink-0 ${
                              valid ? "text-[#3B82F6]" : "text-red-500"
                            }`}
                          />
                          <span className="truncate font-medium text-slate-700">
                            {file.name}
                          </span>
                          <span className="text-xs text-slate-400">
                            {formatBytes(file.size)}
                          </span>
                          {!valid && (
                            <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700">
                              Unsupported format
                            </span>
                          )}
                        </div>
                        <button
                          onClick={() =>
                            setQueuedFiles((prev) =>
                              prev.filter((_, i) => i !== idx)
                            )
                          }
                          className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                          aria-label={`Remove ${file.name}`}
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {/* Progress bar */}
            {(uploading || progressPct > 0) && (
              <div className="space-y-1.5 rounded-xl bg-slate-50 p-4">
                <div className="flex items-center justify-between text-xs font-medium text-slate-700">
                  <span>{progressLabel}</span>
                  <span>{progressPct}%</span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full rounded-full bg-[#6C5CE7] transition-all duration-300"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                onClick={() => handleUploadAndScreen(false)}
                disabled={uploading || queuedFiles.length === 0}
                className="btn-secondary"
              >
                <UploadCloud className="h-4 w-4" />
                Upload & Extract Only
              </button>
              <button
                onClick={() => handleUploadAndScreen(true)}
                disabled={
                  uploading || (queuedFiles.length === 0 && readableCount === 0)
                }
                className="btn-accent"
              >
                <Play className="h-4 w-4" />
                {queuedFiles.length > 0
                  ? "Upload & Run AI Screening"
                  : `Screen All Uploaded (${readableCount})`}
              </button>
            </div>
          </div>

          {/* Per-file Upload Feedback */}
          {uploadReport && (
            <div className="card p-5 space-y-3">
              <h2 className="text-sm font-semibold text-[#1E2A5A]">
                Upload Summary: {uploadReport.succeeded} succeeded,{" "}
                {uploadReport.failed} failed
              </h2>
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {uploadReport.results.map((item, idx) => (
                  <li
                    key={`${item.filename}-${idx}`}
                    className="flex flex-col justify-between gap-2 px-4 py-3 text-sm sm:flex-row sm:items-center"
                  >
                    <div className="flex items-start gap-2.5">
                      {item.success ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                      ) : (
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                      )}
                      <div>
                        <p className="font-medium text-slate-800">
                          {item.filename}
                        </p>
                        {item.success ? (
                          <p className="text-xs text-emerald-700">
                            Extracted {item.word_count} words successfully
                          </p>
                        ) : (
                          <p className="text-xs text-red-600">
                            {item.error_message}
                          </p>
                        )}
                      </div>
                    </div>
                    <span
                      className={`w-fit rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        item.success
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {item.processing_status}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Screening Feedback */}
          {screeningReport && (
            <div className="card border-emerald-200 bg-emerald-50/50 p-5">
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <h2 className="text-base font-semibold text-emerald-900">
                    Screening complete for {screeningReport.job_title}
                  </h2>
                  <p className="mt-0.5 text-xs text-emerald-800">
                    {screeningReport.succeeded} candidate(s) screened through all 5 LangGraph agents
                    {screeningReport.failed > 0
                      ? `, ${screeningReport.failed} skipped/failed`
                      : ""}
                    .
                  </p>
                  {screeningReport.notice && (
                    <p className="mt-1 text-xs font-medium text-amber-800">
                      {screeningReport.notice}
                    </p>
                  )}
                </div>
                <Link
                  to={`/candidates?job_id=${screeningReport.job_id}`}
                  className="btn-primary shrink-0"
                >
                  View Ranked Candidates →
                </Link>
              </div>
            </div>
          )}

          {/* Existing Resumes List */}
          <div className="card overflow-hidden">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-base font-semibold text-[#1E2A5A]">
                Uploaded Resumes for This Job ({existingResumes.length})
              </h2>
            </div>
            {existingResumes.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-500">
                No resumes uploaded for this job yet. Drop PDF or DOCX files above to begin.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-5 py-3">Filename</th>
                      <th className="px-5 py-3">Type</th>
                      <th className="px-5 py-3">Words</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3">Uploaded</th>
                      <th className="px-5 py-3 text-right">Remove</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {existingResumes.map((resume) => (
                      <tr key={resume.id} className="hover:bg-slate-50/70">
                        <td className="px-5 py-3 font-medium text-slate-800">
                          <div>{resume.original_filename}</div>
                          {resume.error_message && (
                            <p className="text-xs text-red-600">
                              {resume.error_message}
                            </p>
                          )}
                        </td>
                        <td className="px-5 py-3 uppercase text-xs text-slate-500">
                          {resume.file_type}
                        </td>
                        <td className="px-5 py-3 text-slate-600 tabular-nums">
                          {resume.word_count}
                        </td>
                        <td className="px-5 py-3">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                              resume.processing_status === "failed"
                                ? "bg-red-50 text-red-700"
                                : resume.processing_status === "screened"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-blue-50 text-blue-700"
                            }`}
                          >
                            {resume.processing_status}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-xs text-slate-500">
                          {formatRelativeDate(resume.created_at)}
                        </td>
                        <td className="px-5 py-3 text-right">
                          <button
                            onClick={() => handleDeleteResume(resume.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                            title="Delete resume"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
