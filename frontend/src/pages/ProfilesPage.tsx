import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { profilesApi } from "../api/resources";
import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";
import ProfileForm from "../components/ProfileForm";
import type { ProfileDraft } from "../components/ProfileForm";
import type { Profile } from "../types";

const record = (value: unknown): Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
const records = (value: unknown): Record<string, unknown>[] => Array.isArray(value) ? value.map(record) : [];
const text = (value: unknown): string => typeof value === "string" ? value : "";

function newProfile(): ProfileDraft {
  return {
    title: "",
    profile: {
      contact: { full_name: "", email: "", links: [] },
      professional_summary: null,
      technical_skills: {},
      employment: [],
      education: [],
      projects: [],
      certifications: [],
      achievements: [],
      languages: [],
      career_preferences: { target_role: "", preferred_locations: [], employment_types: [], work_preferences: [] },
    },
  };
}

function profileOverview(profile: Profile) {
  const data = profile.profile;
  const employment = records(data.employment);
  const projects = records(data.projects);
  const skills = Object.values(record(data.technical_skills)).flatMap((value) => Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : []);
  const suggestions = [
    !text(data.professional_summary).trim() && "Add a professional summary",
    !skills.length && "Add relevant skills",
    !records(data.education).length && "Add education, if applicable",
    employment.some((entry) => !Array.isArray(entry.responsibilities) || !entry.responsibilities.length) && "Add employment responsibilities",
    projects.some((entry) => !Array.isArray(entry.technologies) || !entry.technologies.length) && "Add project technologies",
  ].filter(Boolean);
  const intervals = employment.flatMap((entry) => {
    const start = Date.parse(text(entry.start_date));
    const end = entry.is_current === true ? Date.now() : Date.parse(text(entry.end_date));
    return Number.isFinite(start) && Number.isFinite(end) && end >= start ? [{ start, end }] : [];
  }).sort((a, b) => a.start - b.start);
  const merged: { start: number; end: number }[] = [];
  for (const interval of intervals) {
    const last = merged.at(-1);
    if (last && interval.start <= last.end) last.end = Math.max(last.end, interval.end);
    else merged.push({ ...interval });
  }
  const years = merged.reduce((sum, interval) => sum + interval.end - interval.start, 0) / (365.25 * 24 * 60 * 60 * 1000);
  return { employment, projects, skills, suggestions, years: intervals.length ? years.toFixed(1) : null };
}

export default function ProfilesPage() {
  const [editing, setEditing] = useState<Profile | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: () => profilesApi.list(0, 100) });
  const save = useMutation({
    mutationFn: (payload: ProfileDraft) => editing ? profilesApi.update(editing.id, payload) : profilesApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const remove = useMutation({
    mutationFn: (id: string) => profilesApi.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const reset = () => { setEditing(null); setDirty(false); setFormKey((key) => key + 1); };
  const edit = (profile: Profile) => {
    if (dirty && !window.confirm("Discard unsaved profile changes?")) return;
    setEditing(profile); setDirty(false); setFormKey((key) => key + 1); setError(""); setMessage("");
  };
  const submit = async (payload: ProfileDraft): Promise<boolean> => {
    setError(""); setMessage("");
    try {
      await save.mutateAsync(payload);
      setMessage(editing ? "Profile updated successfully." : "Profile created successfully.");
      reset();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile");
      return false;
    }
  };
  const filtered = profiles.data?.filter((profile) => {
    const candidate = text(record(profile.profile.contact).full_name);
    return `${profile.title} ${candidate} ${text(record(profile.profile.career_preferences).target_role)}`.toLowerCase().includes(query.toLowerCase());
  });

  return <div className="space-y-6">
    <h1 className="text-2xl font-bold">Candidate Profiles</h1>
    {message && <p role="status" className="text-sm text-emerald-700">{message}</p>}
    {error && <ErrorMessage message={error} />}
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <div className="space-y-3">
        <label className="block text-sm">Search profiles<input className="mt-1 w-full rounded-lg border border-slate-300 p-2" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        {profiles.isError && <ErrorMessage message="Could not load profiles." />}
        {profiles.isLoading && <p>Loading profiles...</p>}
        {filtered?.map((profile) => {
          const overview = profileOverview(profile);
          const contact = record(profile.profile.contact);
          const preferences = record(profile.profile.career_preferences);
          return <article key={profile.id} className="space-y-2 rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="font-semibold">{profile.title}</h2>
            <p>{text(contact.full_name)}{text(preferences.target_role) && ` · ${text(preferences.target_role)}`}</p>
            {overview.years !== null && <p className="text-sm">Estimated experience: {overview.years} years (overlaps excluded)</p>}
            <p className="text-sm">{overview.skills.length ? overview.skills.slice(0, 6).join(", ") : "No skills added"}</p>
            <p className="text-sm text-slate-600">{overview.employment.length} employment entries · {overview.projects.length} projects · Updated {new Date(profile.updated_at).toLocaleDateString()}</p>
            <p className="text-sm">Profile completeness: {(5 - overview.suggestions.length) * 20}% (guidance only)</p>
            {overview.suggestions.length > 0 && <p className="text-sm text-slate-600">{overview.suggestions.join("; ")}</p>}
            <div className="flex gap-2">
              <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm" onClick={() => edit(profile)} aria-label={`Edit ${profile.title}`}>View / Edit</button>
              <button className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700" disabled={remove.isPending} onClick={async () => {
                if (!window.confirm(`Delete profile "${profile.title}"?`)) return;
                setError(""); setMessage("");
                try { await remove.mutateAsync(profile.id); if (editing?.id === profile.id) reset(); setMessage("Profile deleted."); }
                catch (err) { setError(err instanceof Error ? err.message : "Could not delete profile"); }
              }} aria-label={`Delete ${profile.title}`}>Delete</button>
            </div>
          </article>;
        })}
        {filtered?.length === 0 && <EmptyState title={query ? "No matching profiles" : "No profiles"} description={query ? "Try a different search." : "Create your first candidate profile."} />}
      </div>
      <ProfileForm key={formKey} initial={editing ? { title: editing.title, profile: editing.profile } : newProfile()} editing={!!editing} pending={save.isPending} onSave={submit} onCancel={reset} onDirtyChange={setDirty} />
    </div>
  </div>;
}
