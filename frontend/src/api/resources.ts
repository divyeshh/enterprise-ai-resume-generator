import { apiRequest } from "./client";
import type { Job, MonitoringRange, MonitoringResponse, Profile, Resume, User } from "../types";

export const profilesApi = {
  list: (offset = 0, limit = 20) =>
    apiRequest<Profile[]>(`/api/v1/profiles?offset=${offset}&limit=${limit}`),
  get: (id: string) => apiRequest<Profile>(`/api/v1/profiles/${id}`),
  makeMaster: (id: string) =>
    apiRequest<Profile>(`/api/v1/profiles/${id}/make-master`, {
      method: "POST",
    }),
  create: (payload: unknown) =>
    apiRequest<Profile>("/api/v1/profiles", { method: "POST", body: payload }),
  update: (id: string, payload: unknown) =>
    apiRequest<Profile>(`/api/v1/profiles/${id}`, {
      method: "PATCH",
      body: payload,
    }),
  delete: (id: string) =>
    apiRequest<void>(`/api/v1/profiles/${id}`, { method: "DELETE" }),
  master: () =>
    apiRequest<Profile>("/api/v1/profiles/master"),
  importResume: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiRequest<{
      title: string;
      source_format: string;
      profile: Record<string, unknown>;
      warnings: string[];
      unclassified_text: string;
      review_required: boolean;
      persisted: boolean;
    }>("/api/v1/profiles/import", {
      method: "POST",
      body: form,
      timeoutMs: 35_000,
    });
  },
};

export const jobsApi = {
  list: (offset = 0, limit = 20) =>
    apiRequest<Job[]>(`/api/v1/jobs?offset=${offset}&limit=${limit}`),
  get: (id: string) => apiRequest<Job>(`/api/v1/jobs/${id}`),
  create: (payload: unknown) =>
    apiRequest<Job>("/api/v1/jobs", { method: "POST", body: payload }),
  update: (id: string, payload: unknown) =>
    apiRequest<Job>(`/api/v1/jobs/${id}`, {
      method: "PATCH",
      body: payload,
    }),
  delete: (id: string) =>
    apiRequest<void>(`/api/v1/jobs/${id}`, { method: "DELETE" }),
};

export const resumesApi = {
  list: (offset = 0, limit = 20) =>
    apiRequest<Resume[]>(`/api/v1/resumes?offset=${offset}&limit=${limit}`),
  get: (id: string) => apiRequest<Resume>(`/api/v1/resumes/${id}`),
  delete: (id: string) =>
    apiRequest<void>(`/api/v1/resumes/${id}`, { method: "DELETE" }),
  edit: (id: string, resume: unknown, templateId = "ats_professional") =>
    apiRequest<Resume>(`/api/v1/resumes/${id}/content?template_id=${templateId}`, {
      method: "PATCH",
      body: resume,
      timeoutMs: 60_000,
    }),
  versions: (id: string) =>
    apiRequest<import("../types").ResumeVersion[]>(
      `/api/v1/resumes/${id}/versions`,
    ),
  restoreVersion: (id: string, versionId: string) =>
    apiRequest<Resume>(
      `/api/v1/resumes/${id}/versions/${versionId}/restore`,
      { method: "POST" },
    ),
  saveCopy: (id: string) =>
    apiRequest<Resume>(
      `/api/v1/resumes/${id}/save-copy`,
      { method: "POST" },
    ),
  validate: (id: string) =>
    apiRequest<Resume>(`/api/v1/resumes/${id}/validate`, {
      method: "POST",
    }),
  improve: (id: string, sections: string[]) =>
    apiRequest<{
      proposal_id: string;
      improvements: {
        section: string;
        proposed_content: Record<string, unknown>;
        rationale: string;
        evidence_references: unknown[];
      }[];
      provider: string;
      model: string;
    }>(`/api/v1/resumes/${id}/improvement-proposals`, {
      method: "POST",
      body: { sections },
      timeoutMs: 60_000,
    }),
  applyImprovement: (id: string, proposalId: string) =>
    apiRequest<Resume>(
      `/api/v1/resumes/${id}/improvement-proposals/${proposalId}/apply`,
      { method: "POST" },
    ),
  generate: (
    options: {
      candidateProfileId?: string;
      jobDescriptionId?: string;
      jobTitle?: string;
      company?: string;
      location?: string;
      rawJobDescription?: string;
      resumeTitle?: string;
      templateId?: string;
    },
  ) =>
    apiRequest<{ generation_id: string; status: string }>(
      "/api/v1/resumes/generate",
      {
        method: "POST",
        body: {
          candidate_profile_id: options.candidateProfileId,
          job_description_id: options.jobDescriptionId,
          job_title: options.jobTitle,
          company: options.company,
          location: options.location,
          raw_job_description: options.rawJobDescription,
          resume_title: options.resumeTitle,
          template_id: options.templateId ?? "ats_professional",
        },
      },
    ),
  exportPdf: (
    id: string,
    acknowledgeReview = false,
    templateId = "ats_professional",
  ) =>
    apiRequest<Blob>(
      `/api/v1/resumes/${id}/export/pdf?acknowledge_review=${acknowledgeReview}&template_id=${templateId}`,
      { responseType: "blob", timeoutMs: 60_000 },
    ),
  exportDocx: (
    id: string,
    acknowledgeReview = false,
    templateId = "ats_professional",
  ) =>
    apiRequest<Blob>(
      `/api/v1/resumes/${id}/export/docx?acknowledge_review=${acknowledgeReview}&template_id=${templateId}`,
      { responseType: "blob", timeoutMs: 60_000 },
    ),
};

export const adminApi = {
  listUsers: () => apiRequest<User[]>("/api/v1/admin/users"),
  overview: () =>
    apiRequest<Record<string, number>>("/api/v1/admin/overview"),
  generationActivity: (status?: string, offset = 0, limit = 20) =>
    apiRequest<Record<string, unknown>[]>(
      `/api/v1/admin/generation-activity?offset=${offset}&limit=${limit}${status ? `&status=${encodeURIComponent(status)}` : ""}`,
    ),
  auditEvents: (eventType?: string, outcome?: string, offset = 0, limit = 20) =>
    apiRequest<Record<string, unknown>[]>(
      `/api/v1/admin/audit-events?offset=${offset}&limit=${limit}${eventType ? `&event_type=${encodeURIComponent(eventType)}` : ""}${outcome ? `&outcome=${encodeURIComponent(outcome)}` : ""}`,
    ),
  reingestKnowledge: () =>
    apiRequest<Record<string, number | string>>("/api/v1/admin/rag/reingest", {
      method: "POST",
      timeoutMs: 180_000,
    }),
  settings: {
    get: () => apiRequest<Record<string, Record<string, unknown>>>("/api/v1/admin/settings"),
    update: (payload: Record<string, unknown>) =>
      apiRequest<Record<string, Record<string, unknown>>>("/api/v1/admin/settings", {
        method: "PUT",
        body: payload,
      }),
  },
  setApproval: (id: string, isApproved: boolean) =>
    apiRequest<User>(`/api/v1/admin/users/${id}/approval`, {
      method: "PATCH",
      body: { is_approved: isApproved },
    }),
  setActivation: (id: string, isActive: boolean) =>
    apiRequest<User>(`/api/v1/admin/users/${id}/activation`, {
      method: "PATCH",
      body: { is_active: isActive },
    }),
};

export const monitoringApi = {
  get: (range: MonitoringRange) =>
    apiRequest<MonitoringResponse>(`/api/v1/admin/monitoring?range=${range}`, {
      timeoutMs: 15_000,
    }),
};

export const healthApi = {
  general: () => apiRequest<Record<string, string>>("/api/v1/health"),
  llm: () => apiRequest<Record<string, unknown>>("/api/v1/health/llm"),
  rag: () => apiRequest<Record<string, unknown>>("/api/v1/health/rag"),
  mcp: () => apiRequest<Record<string, unknown>>("/api/v1/health/mcp"),
};
