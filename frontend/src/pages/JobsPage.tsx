import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { jobsApi } from "../api/resources";
import { ApiError } from "../api/client";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import type { Job } from "../types";

const initialJob = {
  title: "Synthetic Senior Python Engineer",
  raw_description: "Build secure Python APIs using FastAPI and PostgreSQL.",
  company: "Synthetic Company",
  location: "Remote",
  employment_type: "full_time",
  seniority_level: "senior",
  source_url: "",
};

type JobForm = typeof initialJob;

function apiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (Array.isArray(error.detail)) {
      return error.detail
        .filter((item): item is { loc?: unknown[]; msg?: unknown } =>
          !!item && typeof item === "object",
        )
        .map((item) => {
          const loc = Array.isArray(item.loc) ? item.loc.map(String).filter((entry) => entry !== "body").join(".") : "";
          const msg = typeof item.msg === "string" ? item.msg : "Invalid value";
          return loc ? `${loc}: ${msg}` : msg;
        })
        .join("; ");
    }
    if (typeof error.detail === "string") return error.detail;
  }
  return error instanceof Error ? error.message : "Could not save job";
}

export default function JobsPage() {
  const [form, setForm] = useState<JobForm>(initialJob);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const createDraft = useRef<JobForm>(initialJob);
  const queryClient = useQueryClient();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => jobsApi.list(0, 100) });
  const save = useMutation({
    mutationFn: (payload: Record<string, string | null>) =>
      editingId ? jobsApi.update(editingId, payload) : jobsApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  });

  const edit = (job: Job) => {
    if (!editingId) createDraft.current = form;
    setEditingId(job.id);
    setForm({
      title: job.title,
      raw_description: job.raw_description,
      company: job.company ?? "",
      location: job.location ?? "",
      employment_type: job.employment_type ?? "",
      seniority_level: job.seniority_level ?? "",
      source_url: job.source_url ?? "",
    });
    setError("");
    setMessage("");
  };

  const cancelEdit = () => {
    setEditingId(null);
    setForm(createDraft.current);
    setError("");
    setMessage("");
  };

  const change = (field: keyof JobForm, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const submit = async () => {
    setError("");
    setMessage("");
    if (form.title.trim().length < 2 || form.title.length > 300) {
      setError("Job title must contain between 2 and 300 characters.");
      return;
    }
    if (form.raw_description.length < 10 || form.raw_description.length > 50_000) {
      setError("Job description must contain between 10 and 50,000 characters.");
      return;
    }
    if (form.company.length > 300 || form.location.length > 300 ||
        form.employment_type.length > 100 || form.seniority_level.length > 100) {
      setError("One of the job fields exceeds its maximum length.");
      return;
    }
    if (form.source_url) {
      try {
        const url = new URL(form.source_url);
        if (!["http:", "https:"].includes(url.protocol)) throw new Error("Invalid URL");
      } catch {
        setError("Source URL must be a valid HTTP or HTTPS address.");
        return;
      }
    }
    const payload = {
      title: form.title,
      raw_description: form.raw_description,
      company: form.company || null,
      location: form.location || null,
      employment_type: form.employment_type || null,
      seniority_level: form.seniority_level || null,
      source_url: form.source_url || null,
    };
    try {
      await save.mutateAsync(payload);
      setMessage(editingId ? "Job updated successfully." : "Job created successfully.");
      if (editingId) {
        setEditingId(null);
        setForm(createDraft.current);
      }
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Job Descriptions</h1>
      <div className="grid gap-6 lg:grid-cols-[1fr_420px]">
        <div className="space-y-3">
          {jobs.data?.map((job) => (
            <div key={job.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4">
              <div>
                <p className="font-semibold">{job.title}</p>
                <p className="mt-1 text-sm text-slate-500">{job.company ?? "No company"} · {job.location ?? "No location"}</p>
              </div>
              <div className="flex gap-2">
                <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm" onClick={() => edit(job)} aria-label={`Edit ${job.title}`}>Edit</button>
                <button className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700" onClick={async () => {
                  if (!window.confirm(`Delete "${job.title}"?`)) return;
                  setError("");
                  setMessage("");
                  try {
                    await jobsApi.delete(job.id);
                    await queryClient.invalidateQueries({ queryKey: ["jobs"] });
                    setMessage("Job deleted successfully.");
                  } catch (err) {
                    setError(apiErrorMessage(err));
                  }
                }}>
                  Delete
                </button>
              </div>
            </div>
          ))}
          {jobs.data?.length === 0 && <EmptyState title="No job descriptions" description="Save a target role to begin." />}
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">{editingId ? "Edit job" : "Create job"}</h2>
          {message && <p role="status" className="mt-3 text-sm text-emerald-700">{message}</p>}
          {error && <div className="mt-3"><ErrorMessage message={error} /></div>}
          <label className="mt-3 block text-sm">Job title<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.title} onChange={(event) => change("title", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Company<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.company} onChange={(event) => change("company", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Location<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.location} onChange={(event) => change("location", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Employment type<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.employment_type} onChange={(event) => change("employment_type", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Seniority level<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.seniority_level} onChange={(event) => change("seniority_level", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Source URL<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={form.source_url} onChange={(event) => change("source_url", event.target.value)} /></label>
          <label className="mt-3 block text-sm">Raw job description<textarea className="mt-1 h-48 w-full rounded-lg border border-slate-300 p-3" value={form.raw_description} onChange={(event) => change("raw_description", event.target.value)} /></label>
          <button className="mt-3 w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white" onClick={submit} disabled={save.isPending}>
            {save.isPending ? "Saving…" : editingId ? "Save Changes" : "Save Job"}
          </button>
          {editingId && <button className="mt-2 w-full rounded-lg border border-slate-300 px-4 py-2.5" onClick={cancelEdit} disabled={save.isPending}>Cancel</button>}
        </div>
      </div>
    </div>
  );
}
