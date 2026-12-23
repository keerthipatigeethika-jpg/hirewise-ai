export type ScreeningStatus = "Pending" | "Shortlisted" | "Rejected" | "On hold";

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  database: string;
  tables: string[];
  demo_mode: boolean;
  gemini_key_configured: boolean;
  note: string;
}

export interface Job {
  id: number;
  title: string;
  department: string;
  required_skills: string[];
  preferred_skills: string[];
  min_experience_years: number;
  education_requirement: string;
  description: string;
  weight_skills: number;
  weight_experience: number;
  weight_education: number;
  weight_projects: number;
  status: "open" | "closed";
  resume_count: number;
  screened_count: number;
  shortlisted_count: number;
  created_at: string;
  updated_at: string;
}

export interface JobPayload {
  title: string;
  department: string;
  required_skills: string[];
  preferred_skills: string[];
  min_experience_years: number;
  education_requirement: string;
  description: string;
  weight_skills: number;
  weight_experience: number;
  weight_education: number;
  weight_projects: number;
  status: "open" | "closed";
}

export interface ResumeUploadItemResult {
  filename: string;
  success: boolean;
  processing_status: string;
  resume_id: number | null;
  file_type: string | null;
  file_size_bytes: number;
  char_count: number;
  word_count: number;
  text_preview: string;
  error_message: string | null;
}

export interface BatchResumeUploadResponse {
  job_id: number;
  total: number;
  succeeded: number;
  failed: number;
  results: ResumeUploadItemResult[];
}

export interface ResumeRecord {
  id: number;
  job_id: number;
  candidate_id: number | null;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  processing_status: string;
  error_message: string | null;
  char_count: number;
  word_count: number;
  text_preview: string;
  created_at: string;
}

export interface ScoreCategory {
  score: number;
  weight: number;
  weighted_points: number;
  note: string;
}

export interface ScreeningItem {
  id: number;
  job_id: number;
  job_title: string;
  candidate_id: number;
  resume_id: number;
  resume_filename: string;
  candidate_name: string;
  candidate_email: string | null;
  candidate_phone: string | null;
  total_experience_years: number;
  technical_skills: string[];
  education_summary: string;
  match_score: number;
  weights_used: Record<string, number>;
  score_breakdown: Record<string, ScoreCategory>;
  matching_skills: string[];
  missing_skills: string[];
  preferred_skills_matched: string[];
  status: ScreeningStatus;
  ai_recommendation: string;
  is_demo_mode: boolean;
  created_at: string;
  updated_at: string;
}

export interface InsightItem {
  point: string;
  evidence: string;
  source: "explicit" | "inferred" | string;
}

export interface ScreeningReport {
  id: number;
  screening_result_id: number;
  summary: string;
  experience_assessment: string;
  education_assessment: string;
  strengths: InsightItem[];
  verification_areas: InsightItem[];
  interview_questions: string[];
  evidence_quotes: InsightItem[];
}

export interface ReviewDecision {
  id: number;
  reviewer_name: string;
  previous_status: ScreeningStatus;
  new_status: ScreeningStatus;
  is_override: boolean;
  reason: string;
  created_at: string;
}

export interface WorkflowTraceStep {
  agent: string;
  status: string;
  summary: string;
}

export interface CandidateProfile {
  id: number;
  full_name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  total_experience_years: number;
  technical_skills: string[];
  soft_skills: string[];
  education: Array<Record<string, string>>;
  experience: Array<Record<string, unknown>>;
  projects: Array<Record<string, unknown>>;
  certifications: string[];
  achievements: string[];
  inferred_notes: string[];
}

export interface ScreeningDetail extends ScreeningItem {
  candidate: CandidateProfile;
  report: ScreeningReport | null;
  workflow_trace: WorkflowTraceStep[];
  review_decisions: ReviewDecision[];
  disclaimer: string;
}

export interface BatchScreeningResponse {
  job_id: number;
  job_title: string;
  total: number;
  succeeded: number;
  failed: number;
  is_demo_mode: boolean;
  notice: string | null;
  results: Array<{
    resume_id: number;
    filename: string;
    success: boolean;
    screening_id: number | null;
    match_score: number | null;
    status: string | null;
    is_demo_mode: boolean;
    error_message: string | null;
  }>;
}

export interface DashboardStats {
  total_candidates: number;
  total_jobs: number;
  resumes_processed: number;
  candidates_shortlisted: number;
  is_demo_mode: boolean;
  score_distribution: Array<{ label: string; count: number; color: string }>;
  recent_activity: Array<{
    id: number;
    type: string;
    title: string;
    subtitle: string;
    score: number | null;
    status: string;
    timestamp: string;
  }>;
}

export interface ReviewDecisionPayload {
  new_status: ScreeningStatus;
  reviewer_name: string;
  is_override: boolean;
  reason: string;
}

export interface CompareResponse {
  total: number;
  job_title: string;
  candidates: ScreeningDetail[];
  shared_skills: string[];
  disclaimer: string;
}

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface AnalyticsSummary {
  total_screened: number;
  total_jobs: number;
  average_score: number;
  status_counts: Record<string, number>;
  score_bands: Array<{ label: string; count: number; color: string }>;
  job_distribution: Array<{
    job_id: number;
    job_title: string;
    total_screened: number;
    shortlisted: number;
    pending: number;
    on_hold: number;
    rejected: number;
    average_score: number;
  }>;
}
