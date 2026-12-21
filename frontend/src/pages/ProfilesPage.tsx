import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { profilesApi } from "../api/resources";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";

const syntheticProfile = {
  title: "Synthetic Python Profile",
  profile: {
    contact: {
      full_name: "Synthetic Candidate",
      email: "synthetic.candidate@example.com",
      location: "Remote",
      links: [],
    },
    professional_summary: "Synthetic software engineer profile.",
    technical_skills: { Languages: ["Python", "SQL"] },
    employment: [],
    education: [],
    projects: [],
    certifications: [],
    achievements: [],
    languages: [],
    career_preferences: {
      target_role: "Senior Python Engineer",
      preferred_locations: ["Remote"],
      employment_types: ["full_time"],
      work_preferences: ["remote"],
    },
  },
};

export default function ProfilesPage() {
  const [json, setJson] = useState(JSON.stringify(syntheticProfile, null, 2));
  const [error, setError] = useState("");
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: () => profilesApi.list(0, 100) });
  const create = useMutation({
    mutationFn: (payload: unknown) => profilesApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });

  const submit = async () => {
    setError("");
    try {
      await create.mutateAsync(JSON.parse(json));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid profile JSON");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Candidate Profiles</h1>
      <div className="grid gap-6 lg:grid-cols-[1fr_420px]">
        <div className="space-y-3">
          {profiles.data?.map((profile) => (
            <div key={profile.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4">
              <div>
                <p className="font-semibold">{profile.title}</p>
                <p className="mt-1 text-xs text-slate-500">{profile.id}</p>
              </div>
              <button className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700" onClick={() => profilesApi.delete(profile.id).then(() => queryClient.invalidateQueries({ queryKey: ["profiles"] }))}>
                Delete
              </button>
            </div>
          ))}
          {profiles.data?.length === 0 && <EmptyState title="No profiles" description="Create your first synthetic candidate profile." />}
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Create profile</h2>
          {error && <div className="mt-3"><ErrorMessage message={error} /></div>}
          <label className="mt-3 block text-sm">
            Profile JSON
            <textarea className="mt-1 h-96 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs" value={json} onChange={(event) => setJson(event.target.value)} />
          </label>
          <button className="mt-3 w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white" onClick={submit} disabled={create.isPending}>
            {create.isPending ? "Saving…" : "Create Profile"}
          </button>
        </div>
      </div>
    </div>
  );
}
