import type {
  AnalyticsSummary,
  AuthUser,
  BatchResumeUploadResponse,
  BatchScreeningResponse,
  CompareResponse,
  DashboardStats,
  HealthResponse,
  Job,
  JobPayload,
  ResumeRecord,
  ReviewDecision,
  ReviewDecisionPayload,
  ScreeningDetail,
  ScreeningItem,
} from "../types";

function resolveApiBase(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
  if (!raw) return "/api";
  return raw.endsWith("/api") ? raw : `${raw}/api`;
}

const API_BASE = resolveApiBase();

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new ApiError(
      "Cannot reach the HireWise AI backend server. Please wait a moment and try again.",
      0
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await response.json() : null;

  if (!response.ok) {
    const errorsList = Array.isArray(data?.errors) ? data.errors.join(" ") : "";
    const detail = data?.detail || "Request failed. Please try again.";
    const message = errorsList ? `${detail} ${errorsList}` : detail;
    throw new ApiError(message, response.status);
  }

  return data as T;
}

export const api = {
  // Health & mode
  getHealth: () => request<HealthResponse>("/health"),

  // Dashboard
  getDashboardStats: () => request<DashboardStats>("/screening/dashboard/stats"),

  // Jobs
  listJobs: (params?: { search?: string; status?: string }) => {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    if (params?.status) query.set("status", params.status);
    const qs = query.toString();
    return request<{ total: number; items: Job[] }>(`/jobs${qs ? `?${qs}` : ""}`);
  },
  getJob: (id: number) => request<Job>(`/jobs/${id}`),
  createJob: (payload: JobPayload) =>
    request<Job>("/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateJob: (id: number, payload: Partial<JobPayload>) =>
    request<Job>(`/jobs/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteJob: (id: number) =>
    request<{ message: string; deleted_id: number }>(`/jobs/${id}`, {
      method: "DELETE",
    }),
  seedSampleJobs: () =>
    request<{ created: number; skipped_existing: number; jobs: Job[] }>(
      "/jobs/seed-samples",
      { method: "POST" }
    ),

  // Resumes
  listResumes: (jobId?: number) =>
    request<{ total: number; items: ResumeRecord[] }>(
      `/resumes${jobId ? `?job_id=${jobId}` : ""}`
    ),
  uploadResumes: (jobId: number, files: File[]) => {
    const form = new FormData();
    form.append("job_id", String(jobId));
    files.forEach((file) => form.append("files", file));
    return request<BatchResumeUploadResponse>("/resumes/upload", {
      method: "POST",
      body: form,
    });
  },
  deleteResume: (resumeId: number) =>
    request<{ message: string; deleted_id: number }>(`/resumes/${resumeId}`, {
      method: "DELETE",
    }),

  // Screening & Ranking
  runJobScreening: (jobId: number) =>
    request<BatchScreeningResponse>(`/screening/run/${jobId}`, {
      method: "POST",
    }),
  listScreening: (params?: {
    job_id?: number | string;
    status?: string;
    min_score?: number | string;
    search?: string;
    sort_by?: string;
  }) => {
    const query = new URLSearchParams();
    if (params?.job_id) query.set("job_id", String(params.job_id));
    if (params?.status) query.set("status", params.status);
    if (params?.min_score !== undefined && params.min_score !== "") {
      query.set("min_score", String(params.min_score));
    }
    if (params?.search) query.set("search", params.search);
    if (params?.sort_by) query.set("sort_by", params.sort_by);
    const qs = query.toString();
    return request<{ total: number; is_demo_mode: boolean; items: ScreeningItem[] }>(
      `/screening${qs ? `?${qs}` : ""}`
    );
  },
  getScreeningDetail: (id: number) =>
    request<ScreeningDetail>(`/screening/${id}`),
  compareScreening: (screeningIds: number[]) =>
    request<CompareResponse>("/screening/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ screening_ids: screeningIds }),
    }),

  // Human review & override
  submitReview: (screeningId: number, payload: ReviewDecisionPayload) =>
    request<{ decision: ReviewDecision; screening: ScreeningDetail }>(
      `/reviews/${screeningId}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),

  // Analytics & exports (Phase 9)
  getAnalyticsSummary: () => request<AnalyticsSummary>("/analytics/summary"),
  getCsvExportUrl: (jobId?: number | string) =>
    `${API_BASE}/analytics/export/csv${jobId ? `?job_id=${jobId}` : ""}`,
  getPdfExportUrl: (screeningId: number, blind = false) =>
    `${API_BASE}/analytics/export/pdf/${screeningId}?blind=${blind}`,

  // Authentication (Phase 9)
  register: (payload: { full_name: string; email: string; password: string }) =>
    request<{ access_token: string; token_type: string; user: AuthUser }>(
      "/auth/register",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  login: (payload: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string; user: AuthUser }>(
      "/auth/login",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),
  getMe: (token: string) =>
    request<AuthUser>("/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    }),
  logout: () => request<{ message: string }>("/auth/logout", { method: "POST" }),
};
