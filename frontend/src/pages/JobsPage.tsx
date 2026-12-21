import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { jobsApi } from "../api/resources";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";

export default function JobsPage() {
  const [title, setTitle] = useState("Synthetic Senior Python Engineer");
  const [description, setDescription] = useState("Build secure Python APIs using FastAPI and PostgreSQL.");
  const [error, setError] = useState("");
  const queryClient = useQueryClient();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => jobsApi.list(0, 100) });
  const create = useMutation({
    mutationFn: () =>
      jobsApi.create({
        title,
        raw_description: description,
        company: "Synthetic Company",
        location: "Remote",
        employment_type: "full_time",
        seniority_level: "senior",
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  });

  const submit = async () => {
    setError("");
    try {
      await create.mutateAsync();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save job");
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
              <button className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700" onClick={() => jobsApi.delete(job.id).then(() => queryClient.invalidateQueries({ queryKey: ["jobs"] }))}>
                Delete
              </button>
            </div>
          ))}
          {jobs.data?.length === 0 && <EmptyState title="No job descriptions" description="Save a target role to begin." />}
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Create job</h2>
          {error && <div className="mt-3"><ErrorMessage message={error} /></div>}
          <label className="mt-3 block text-sm">Job title<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={title} onChange={(event) => setTitle(event.target.value)} /></label>
          <label className="mt-3 block text-sm">Raw job description<textarea className="mt-1 h-48 w-full rounded-lg border border-slate-300 p-3" value={description} onChange={(event) => setDescription(event.target.value)} /></label>
          <button className="mt-3 w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white" onClick={submit}>Save Job</button>
        </div>
      </div>
    </div>
  );
}
