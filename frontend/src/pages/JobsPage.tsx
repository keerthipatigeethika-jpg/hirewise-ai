import { useEffect, useState } from "react";
import { Briefcase, Pencil, Plus, Sparkles, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, ErrorBanner, SkeletonRows } from "../components/Badges";
import type { Job, JobPayload } from "../types";

const EMPTY_FORM = {
  title: "",
  department: "",
  required_skills: "",
  preferred_skills: "",
  min_experience_years: "0",
  education_requirement: "",
  description: "",
  weight_skills: "40",
  weight_experience: "30",
  weight_education: "15",
  weight_projects: "15",
  status: "open" as "open" | "closed",
};

export function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const loadJobs = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listJobs();
      setJobs(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load jobs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, []);

  const weightTotal =
    Number(form.weight_skills || 0) +
    Number(form.weight_experience || 0) +
    Number(form.weight_education || 0) +
    Number(form.weight_projects || 0);

  const openCreate = () => {
    setEditingJob(null);
    setForm(EMPTY_FORM);
    setShowModal(true);
    setError(null);
  };

  const openEdit = (job: Job) => {
    setEditingJob(job);
    setForm({
      title: job.title,
      department: job.department,
      required_skills: job.required_skills.join(", "),
      preferred_skills: job.preferred_skills.join(", "),
      min_experience_years: String(job.min_experience_years),
      education_requirement: job.education_requirement,
      description: job.description,
      weight_skills: String(job.weight_skills),
      weight_experience: String(job.weight_experience),
      weight_education: String(job.weight_education),
      weight_projects: String(job.weight_projects),
      status: job.status,
    });
    setShowModal(true);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (Math.abs(weightTotal - 100) > 0.01) {
      setError(`Scoring weights must add up to 100% (currently ${weightTotal}%).`);
      return;
    }

    const payload: JobPayload = {
      title: form.title.trim(),
      department: form.department.trim(),
      required_skills: form.required_skills
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      preferred_skills: form.preferred_skills
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      min_experience_years: Number(form.min_experience_years || 0),
      education_requirement: form.education_requirement.trim(),
      description: form.description.trim(),
      weight_skills: Number(form.weight_skills || 0),
      weight_experience: Number(form.weight_experience || 0),
      weight_education: Number(form.weight_education || 0),
      weight_projects: Number(form.weight_projects || 0),
      status: form.status,
    };

    setSaving(true);
    setError(null);
    try {
      if (editingJob) {
        await api.updateJob(editingJob.id, payload);
        setNotice(`Updated "${payload.title}".`);
      } else {
        await api.createJob(payload);
        setNotice(`Created "${payload.title}".`);
      }
      setShowModal(false);
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save job.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (job: Job) => {
    if (!window.confirm(`Delete "${job.title}" and all linked resumes/results?`)) {
      return;
    }
    setError(null);
    try {
      await api.deleteJob(job.id);
      setNotice(`Deleted "${job.title}".`);
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete job.");
    }
  };

  const handleSeedSamples = async () => {
    setSeeding(true);
    setError(null);
    try {
      const res = await api.seedSampleJobs();
      setNotice(
        res.created > 0
          ? `Loaded ${res.created} sample job opening(s) from sample-data/.`
          : "Both sample job openings are already loaded."
      );
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load sample jobs.");
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1E2A5A]">
            Job Openings
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Define required skills, experience, education, and transparent scoring weights.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleSeedSamples}
            disabled={seeding}
            className="btn-secondary"
          >
            <Sparkles className="h-4 w-4 text-[#6C5CE7]" />
            {seeding ? "Loading..." : "Load Sample Jobs"}
          </button>
          <button onClick={openCreate} className="btn-primary">
            <Plus className="h-4 w-4" />
            New Job Opening
          </button>
        </div>
      </div>

      {notice && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <span>{notice}</span>
          <button
            onClick={() => setNotice(null)}
            className="text-xs font-medium text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading ? (
        <div className="card">
          <SkeletonRows rows={4} />
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title="No job openings yet"
          description="Create a job description or click Load Sample Jobs to import the two test roles from sample-data/."
          action={
            <button onClick={openCreate} className="btn-primary">
              <Plus className="h-4 w-4" />
              Create Your First Job
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {jobs.map((job) => (
            <div
              key={job.id}
              className="card flex flex-col p-5 transition-shadow hover:shadow-card-hover"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span
                    className={`inline-block rounded-full px-2 py-0.5 text-[11px] font-medium uppercase ${
                      job.status === "open"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {job.status}
                  </span>
                  <h2 className="mt-2 text-lg font-semibold text-[#1E2A5A]">
                    {job.title}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {job.department || "No department specified"} · Min{" "}
                    {job.min_experience_years} yr{job.min_experience_years === 1 ? "" : "s"} exp
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => openEdit(job)}
                    className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-[#1E2A5A]"
                    title="Edit job"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(job)}
                    className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600"
                    title="Delete job"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <p className="mt-3 line-clamp-2 text-sm text-slate-600">
                {job.description}
              </p>

              {job.required_skills.length > 0 && (
                <div className="mt-4">
                  <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    Required Skills
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {job.required_skills.slice(0, 6).map((skill) => (
                      <span
                        key={skill}
                        className="rounded-lg bg-[#3B82F6]/10 px-2.5 py-1 text-xs font-medium text-[#1E2A5A]"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Visible transparent scoring weights */}
              <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                <span className="font-semibold text-slate-700">
                  Scoring weights:{" "}
                </span>
                Skills {job.weight_skills}% · Experience {job.weight_experience}% ·
                Education {job.weight_education}% · Projects {job.weight_projects}%
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
                <span>
                  {job.resume_count} resumes · {job.screened_count} screened ·{" "}
                  <strong className="text-emerald-700">
                    {job.shortlisted_count} shortlisted
                  </strong>
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create / Edit Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-lg font-bold text-[#1E2A5A]">
                {editingJob ? "Edit Job Opening" : "Create Job Opening"}
              </h2>
              <button
                onClick={() => setShowModal(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Job Title *
                  </label>
                  <input
                    required
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    placeholder="e.g. Junior AI / Python Developer"
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Company / Department
                  </label>
                  <input
                    value={form.department}
                    onChange={(e) =>
                      setForm({ ...form, department: e.target.value })
                    }
                    placeholder="e.g. NovaLearn Technologies, Engineering"
                    className="input-field"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Required Skills (comma-separated)
                </label>
                <input
                  value={form.required_skills}
                  onChange={(e) =>
                    setForm({ ...form, required_skills: e.target.value })
                  }
                  placeholder="Python, FastAPI, SQL, Git"
                  className="input-field"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Preferred Skills (optional, comma-separated)
                </label>
                <input
                  value={form.preferred_skills}
                  onChange={(e) =>
                    setForm({ ...form, preferred_skills: e.target.value })
                  }
                  placeholder="LLM APIs, Machine Learning, React, Docker"
                  className="input-field"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Min Experience (years)
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="0.5"
                    value={form.min_experience_years}
                    onChange={(e) =>
                      setForm({ ...form, min_experience_years: e.target.value })
                    }
                    className="input-field"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Educational Qualification
                  </label>
                  <input
                    value={form.education_requirement}
                    onChange={(e) =>
                      setForm({ ...form, education_requirement: e.target.value })
                    }
                    placeholder="Bachelor's in Computer Science or related field"
                    className="input-field"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Full Job Description *
                </label>
                <textarea
                  required
                  rows={4}
                  value={form.description}
                  onChange={(e) =>
                    setForm({ ...form, description: e.target.value })
                  }
                  placeholder="Describe the responsibilities, team, and expectations..."
                  className="input-field"
                />
              </div>

              {/* Configurable transparent scoring weights */}
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#1E2A5A]">
                    Transparent Scoring Weights (must total 100%)
                  </span>
                  <span
                    className={`text-xs font-bold ${
                      Math.abs(weightTotal - 100) < 0.01
                        ? "text-emerald-700"
                        : "text-red-600"
                    }`}
                  >
                    Total: {weightTotal}%
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {[
                    ["weight_skills", "Skills %"],
                    ["weight_experience", "Experience %"],
                    ["weight_education", "Education %"],
                    ["weight_projects", "Projects %"],
                  ].map(([key, label]) => (
                    <div key={key}>
                      <label className="mb-1 block text-[11px] font-medium text-slate-600">
                        {label}
                      </label>
                      <input
                        type="number"
                        min="0"
                        max="100"
                        value={form[key as keyof typeof form]}
                        onChange={(e) =>
                          setForm({ ...form, [key]: e.target.value })
                        }
                        className="input-field py-2"
                      />
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving
                    ? "Saving..."
                    : editingJob
                      ? "Save Changes"
                      : "Create Job"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
