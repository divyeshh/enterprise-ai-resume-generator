import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { profilesApi, jobsApi, resumesApi } from "../api/resources";
import { aiAllowance } from "../api/auth";
import { ApiError } from "../api/client";
import ErrorMessage from "../components/ErrorMessage";

export default function GeneratePage() {
  const navigate = useNavigate();
  const [selectedJobId, setSelectedJobId] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [rawJobDescription, setRawJobDescription] = useState("");
  const [templateId, setTemplateId] = useState("ats_professional");
  const [error, setError] = useState("");
  const profile = useQuery({ queryKey: ["master-profile"], queryFn: () => profilesApi.master(), retry: false });
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => jobsApi.list(0, 100) });
  const allowance = useQuery({
    queryKey: ["ai-allowance"],
    queryFn: aiAllowance,
  });
  const generate = useMutation({
    mutationFn: () => resumesApi.generate({
      jobDescriptionId: selectedJobId || undefined,
      jobTitle: selectedJobId ? undefined : jobTitle,
      company: selectedJobId ? undefined : company,
      location: selectedJobId ? undefined : location,
      rawJobDescription: selectedJobId ? undefined : rawJobDescription,
      templateId,
    }),
  });

  const submit = async () => {
    setError("");
    if (!profile.data) {
      setError("Create or import My Profile before generating a resume.");
      return;
    }
    if (!selectedJobId && (!jobTitle.trim() || rawJobDescription.trim().length < 10)) {
      setError("Enter a job title and job description, or select a saved job.");
      return;
    }
    try {
      const result = await generate.mutateAsync();
      void allowance.refetch();
      navigate(`/resumes/${result.generation_id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        if (Array.isArray(err.detail)) {
          setError(err.detail.map((item) => typeof item === "object" && item && "msg" in item ? String(item.msg) : "Invalid value").join("; "));
        } else {
          setError(typeof err.detail === "string" ? err.detail : "Generation could not be started");
        }
      } else {
        setError(err instanceof Error ? err.message : "Generation could not be started");
      }
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold">Create Resume</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        {error && <div className="mb-4"><ErrorMessage message={error} /></div>}
        {profile.isLoading && <p className="text-sm text-slate-500">Loading My Profile...</p>}
        {profile.isError && <p role="alert" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">My Profile is not ready. Upload or create it before generating a resume.</p>}
        {profile.data && <div className="rounded-lg bg-slate-50 p-3 text-sm"><span className="font-semibold">Using My Profile:</span> {String((profile.data.profile.contact as Record<string, unknown>).full_name ?? "")}</div>}
        {allowance.data && <p className="mt-3 text-sm text-slate-600">AI operations remaining today: <span className="font-semibold">{allowance.data.remaining_operations}</span></p>}
        <label className="mt-4 block text-sm font-medium">Use a saved job <span className="font-normal text-slate-500">(optional)</span>
          <select className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={selectedJobId} onChange={(event) => setSelectedJobId(event.target.value)}>
            <option value="">Enter a new job</option>
            {jobs.data?.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}
          </select>
        </label>
        {!selectedJobId && <>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <label className="block text-sm font-medium">Job title *
              <input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} />
            </label>
            <label className="block text-sm font-medium">Company
              <input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={company} onChange={(event) => setCompany(event.target.value)} />
            </label>
          </div>
          <label className="mt-4 block text-sm font-medium">Location
            <input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={location} onChange={(event) => setLocation(event.target.value)} />
          </label>
          <label className="mt-4 block text-sm font-medium">Job description *
            <textarea className="mt-1 min-h-40 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={rawJobDescription} onChange={(event) => setRawJobDescription(event.target.value)} />
          </label>
        </>}
        <label className="mt-4 block text-sm font-medium">Resume template
          <select className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={templateId} onChange={(event) => setTemplateId(event.target.value)}>
            <option value="ats_professional">ATS Professional</option>
            <option value="classic_professional">Classic Professional</option>
            <option value="modern_technical">Modern Technical</option>
            <option value="compact_professional">Compact Professional</option>
            <option value="executive_professional">Executive Professional</option>
          </select>
        </label>
        <p className="mt-4 rounded-lg border border-blue-100 bg-blue-50 p-3 text-sm text-blue-800">
          Your master profile will be used automatically. Generation tailors evidence for this job without changing My Profile.
        </p>
        <button className="mt-4 w-full rounded-lg bg-indigo-600 px-4 py-3 font-semibold text-white disabled:opacity-50" onClick={submit} disabled={generate.isPending}>
          {generate.isPending ? "Creating…" : "Generate Resume"}
        </button>
      </div>
    </div>
  );
}
