import { apiRequest } from "./client";
import type { Job, MonitoringRange, MonitoringResponse, Profile, Resume, User } from "../types";

export const profilesApi = {
  list: (offset = 0, limit = 20) =>
    apiRequest<Profile[]>(`/api/v1/profiles?offset=${offset}&limit=${limit}`),
  get: (id: string) => apiRequest<Profile>(`/api/v1/profiles/${id}`),
  create: (payload: unknown) =>
    apiRequest<Profile>("/api/v1/profiles", { method: "POST", body: payload }),
  update: (id: string, payload: unknown) =>
    apiRequest<Profile>(`/api/v1/profiles/${id}`, {
      method: "PATCH",
      body: payload,
    }),
  delete: (id: string) =>
    apiRequest<void>(`/api/v1/profiles/${id}`, { method: "DELETE" }),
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
  generate: (candidateProfileId: string, jobDescriptionId: string, title?: string) =>
    apiRequest<{ generation_id: string; status: string }>(
      "/api/v1/resumes/generate",
      {
        method: "POST",
        body: {
          candidate_profile_id: candidateProfileId,
          job_description_id: jobDescriptionId,
          resume_title: title,
        },
      },
    ),
  exportPdf: (id: string, acknowledgeReview = false) =>
    apiRequest<Blob>(
      `/api/v1/resumes/${id}/export/pdf?acknowledge_review=${acknowledgeReview}`,
      { responseType: "blob", timeoutMs: 60_000 },
    ),
  exportDocx: (id: string, acknowledgeReview = false) =>
    apiRequest<Blob>(
      `/api/v1/resumes/${id}/export/docx?acknowledge_review=${acknowledgeReview}`,
      { responseType: "blob", timeoutMs: 60_000 },
    ),
};

export const adminApi = {
  listUsers: () => apiRequest<User[]>("/api/v1/admin/users"),
  setApproval: (id: string, isApproved: boolean) =>
    apiRequest<User>(`/api/v1/admin/users/${id}/approval`, {
      method: "PATCH",
      body: { is_approved: isApproved },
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
