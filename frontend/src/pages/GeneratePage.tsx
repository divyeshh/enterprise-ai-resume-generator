import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { profilesApi, jobsApi, resumesApi } from "../api/resources";
import ErrorMessage from "../components/ErrorMessage";

export default function GeneratePage() {
  const navigate = useNavigate();
  const [profileId, setProfileId] = useState("");
  const [jobId, setJobId] = useState("");
  const [error, setError] = useState("");
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: () => profilesApi.list(0, 100) });
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => jobsApi.list(0, 100) });
  const generate = useMutation({
    mutationFn: () => resumesApi.generate(profileId, jobId),
  });

  const submit = async () => {
    setError("");
    if (!profileId || !jobId) {
      setError("Select a candidate profile and target job.");
      return;
    }
    try {
      const result = await generate.mutateAsync();
      navigate(`/resumes/${result.generation_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation could not be started");
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold">Generate Resume</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        {error && <div className="mb-4"><ErrorMessage message={error} /></div>}
        <label className="block text-sm font-medium">Candidate profile
          <select className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={profileId} onChange={(event) => setProfileId(event.target.value)}>
            <option value="">Select profile</option>
            {profiles.data?.map((profile) => <option key={profile.id} value={profile.id}>{profile.title}</option>)}
          </select>
        </label>
        <label className="mt-4 block text-sm font-medium">Target job
          <select className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" value={jobId} onChange={(event) => setJobId(event.target.value)}>
            <option value="">Select job</option>
            {jobs.data?.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}
          </select>
        </label>
        <p className="mt-4 rounded-lg border border-blue-100 bg-blue-50 p-3 text-sm text-blue-800">
          Local generation may take several minutes. Ollama or RAG availability is reported on the health page.
        </p>
        <button className="mt-4 w-full rounded-lg bg-indigo-600 px-4 py-3 font-semibold text-white disabled:opacity-50" onClick={submit} disabled={generate.isPending}>
          {generate.isPending ? "Starting…" : "Start Generation"}
        </button>
      </div>
    </div>
  );
}
