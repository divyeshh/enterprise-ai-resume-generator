import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useBlocker } from "react-router-dom";
import type { BlockerFunction } from "react-router-dom";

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
  const education = records(data.education);
  const skills = Object.values(record(data.technical_skills)).flatMap((value) => Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : []);
  const checks = [
    { complete: !!text(data.professional_summary).trim(), suggestion: "Add a professional summary" },
    { complete: skills.length > 0, suggestion: "Add relevant skills" },
    ...(employment.length ? [
      { complete: employment.every((entry) => !!text(entry.start_date) && (entry.is_current === true || !!text(entry.end_date))), suggestion: "Add employment dates" },
      { complete: employment.every((entry) => Array.isArray(entry.responsibilities) && entry.responsibilities.length > 0), suggestion: "Add employment responsibilities" },
    ] : []),
    ...(projects.length ? [
      { complete: projects.every((entry) => !!text(entry.description).trim() && Array.isArray(entry.technologies) && entry.technologies.length > 0), suggestion: "Add project descriptions and technologies" },
    ] : []),
    ...(education.length ? [
      { complete: education.every((entry) => !!text(entry.degree).trim() || !!text(entry.field_of_study).trim()), suggestion: "Add education details" },
    ] : []),
  ];
  const suggestions = checks.filter((check) => !check.complete).map((check) => check.suggestion);
  const completeness = Math.round(100 * (checks.length - suggestions.length) / checks.length);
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
  return { employment, projects, skills, suggestions, completeness, years: intervals.length ? years.toFixed(1) : null };
}

export default function ProfilesPage() {
  const [editing, setEditing] = useState<Profile | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [creationMode, setCreationMode] = useState<"manual" | "upload">("manual");
  const [importDraft, setImportDraft] = useState<ProfileDraft | null>(null);
  const [importWarnings, setImportWarnings] = useState<string[]>([]);
  const [unclassifiedText, setUnclassifiedText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [updateExistingId, setUpdateExistingId] = useState("");
  const blocker = useBlocker(useCallback<BlockerFunction>(
    ({ currentLocation, nextLocation }) =>
      dirty && currentLocation.pathname !== nextLocation.pathname,
    [dirty],
  ));
  useEffect(() => {
    if (blocker.state === "blocked") {
      if (window.confirm("Discard unsaved profile changes?")) blocker.proceed();
      else blocker.reset();
    }
  }, [blocker]);
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: () => profilesApi.list(0, 100) });
  const master = useQuery({ queryKey: ["master-profile"], queryFn: () => profilesApi.master(), retry: false });
  const save = useMutation({
    mutationFn: (payload: ProfileDraft) => editing ? profilesApi.update(editing.id, payload) : profilesApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const importResume = useMutation({
    mutationFn: (file: File) => profilesApi.importResume(file),
  });
  const remove = useMutation({
    mutationFn: (id: string) => profilesApi.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const reset = () => {
    setEditing(null);
    setImportDraft(null);
    setImportWarnings([]);
    setUnclassifiedText("");
    setSelectedFile(null);
    setUpdateExistingId("");
    setDirty(false);
    setFormKey((key) => key + 1);
  };
  const edit = (profile: Profile) => {
    if (dirty && !window.confirm("Discard unsaved profile changes?")) return;
    setEditing(profile); setDirty(false); setFormKey((key) => key + 1); setError(""); setMessage("");
  };
  const upload = async (file: File) => {
    if (!window.confirm("Process this resume? Local parsing is used first. If needed, resume text may be sent to the configured Groq service for AI-assisted extraction. No profile is saved automatically.")) return;
    setError("");
    setMessage("");
    setSelectedFile(file);
    if (!/\.(pdf|docx)$/i.test(file.name)) {
      setError("Choose a PDF or DOCX resume.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Resume exceeds the 5 MB upload limit.");
      return;
    }
    try {
      const result = await importResume.mutateAsync(file);
      const draft = { title: result.title, profile: result.profile } as ProfileDraft;
      setImportDraft(draft);
      setImportWarnings(result.warnings);
      setUnclassifiedText(result.unclassified_text);
      setEditing(null);
      setDirty(false);
      setFormKey((key) => key + 1);
      setMessage("Resume extracted. Review every field before saving.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process resume");
    }
  };
  const submit = async (payload: ProfileDraft): Promise<boolean> => {
    setError(""); setMessage("");
    try {
      if (master.data) {
        await profilesApi.update(master.data.id, payload);
        await queryClient.invalidateQueries({ queryKey: ["master-profile"] });
        await queryClient.invalidateQueries({ queryKey: ["profiles"] });
        setMessage("My Profile updated successfully.");
      } else {
        await save.mutateAsync(payload);
        setMessage(editing ? "Profile updated successfully." : "Master profile created successfully.");
      }
      reset();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile");
      return false;
    }
  };
  const visibleProfiles = master.data ? [master.data] : profiles.data?.filter((profile) => profile.is_master) ?? [];
  const archivedProfiles = profiles.data?.filter((profile) => profile.is_archived) ?? [];
  const filtered = visibleProfiles.filter((profile) => {
    const candidate = text(record(profile.profile.contact).full_name);
    return `${profile.title} ${candidate} ${text(record(profile.profile.career_preferences).target_role)}`.toLowerCase().includes(query.toLowerCase());
  });

  return <div className="space-y-6">
    <h1 className="text-2xl font-bold">My Profile</h1>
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
            <p className="text-sm">Profile completeness: {overview.completeness}% (guidance only)</p>
            {overview.suggestions.length > 0 && <p className="text-sm text-slate-600">{overview.suggestions.join("; ")}</p>}
            <div className="flex gap-2">
              <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm" onClick={() => edit(profile)} aria-label={`Edit ${profile.title}`}>View / Edit</button>
              {!profile.is_master && <button className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700" disabled={remove.isPending} onClick={async () => {
                if (!window.confirm(`Delete profile "${profile.title}"?`)) return;
                setError(""); setMessage("");
                try { await remove.mutateAsync(profile.id); if (editing?.id === profile.id) reset(); setMessage("Profile deleted."); }
                catch (err) { setError(err instanceof Error ? err.message : "Could not delete profile"); }
              }} aria-label={`Delete ${profile.title}`}>Delete</button>}
            </div>
          </article>;
        })}
        {filtered?.length === 0 && <EmptyState title={query ? "No matching profiles" : "No profiles"} description={query ? "Try a different search." : "Create your first candidate profile."} />}
        {archivedProfiles.length > 0 && (
          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="font-semibold">Archived profiles</h2>
            <p className="mt-1 text-sm text-slate-500">Previously preserved profiles remain separate until you explicitly restore one as My Profile.</p>
            <div className="mt-3 space-y-2">
              {archivedProfiles.map((profile) => (
                <div key={profile.id} className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 p-3">
                  <div>
                    <p className="font-medium">{profile.title}</p>
                    <p className="text-xs text-slate-500">Archived legacy profile</p>
                  </div>
                  <button
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    onClick={async () => {
                      if (!window.confirm("Replace My Profile with this archived profile? Existing master profile data will be archived.")) return;
                      try {
                        await profilesApi.makeMaster(profile.id);
                        await queryClient.invalidateQueries({ queryKey: ["profiles"] });
                        await queryClient.invalidateQueries({ queryKey: ["master-profile"] });
                        setMessage("Archived profile restored as My Profile.");
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Could not restore profile.");
                      }
                    }}
                  >
                    Restore
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
      <div className="space-y-4">
        <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-2">
          <button type="button" className={`flex-1 rounded-lg px-3 py-2 text-sm ${creationMode === "manual" ? "bg-indigo-600 text-white" : ""}`} onClick={() => { setCreationMode("manual"); reset(); }}>Create profile manually</button>
          <button type="button" className={`flex-1 rounded-lg px-3 py-2 text-sm ${creationMode === "upload" ? "bg-indigo-600 text-white" : ""}`} onClick={() => { setCreationMode("upload"); reset(); }}>Upload resume</button>
        </div>
        {creationMode === "upload" && <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Upload existing resume</h2>
          <p className="text-sm text-slate-500">PDF or DOCX, up to 5 MB. Extracted text stays local; no candidate profile is saved automatically.</p>
          <label
            className="block cursor-pointer rounded-xl border-2 border-dashed border-slate-300 p-6 text-center"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              const file = event.dataTransfer.files[0];
              if (file) void upload(file);
            }}
          >
            <input className="sr-only" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void upload(file);
            }} />
            <span className="text-sm font-medium">{selectedFile ? `${selectedFile.name} (${Math.ceil(selectedFile.size / 1024)} KB)` : "Choose a PDF or DOCX, or drop it here"}</span>
          </label>
          {importResume.isPending && <p role="status" className="text-sm text-indigo-700">Processing resume locally…</p>}
          {selectedFile && !importResume.isPending && <button type="button" className="text-sm text-slate-600" onClick={() => reset()}>Cancel upload</button>}
          {importWarnings.length > 0 && <div role="alert" className="rounded-lg bg-amber-50 p-3">
            <p className="font-semibold text-amber-900">Extraction warnings</p>
            <ul className="mt-1 list-disc pl-5 text-sm text-amber-900">{importWarnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
          </div>}
          {unclassifiedText && <label className="block text-sm">Unclassified text<textarea className="mt-1 h-32 w-full rounded-lg border border-slate-300 p-2" readOnly value={unclassifiedText} /></label>}
        </div>}
        {creationMode === "upload" && importDraft && <label className="block text-sm rounded-xl border border-slate-200 bg-white p-4">
          Update an existing profile instead of creating new
          <select className="mt-1 w-full rounded-lg border border-slate-300 p-2" value={updateExistingId} onChange={(event) => setUpdateExistingId(event.target.value)}>
            <option value="">Create as a new profile</option>
            {profiles.data?.map((profile) => <option key={profile.id} value={profile.id}>{profile.title}</option>)}
          </select>
        </label>}
        <ProfileForm
          key={`${formKey}-${master.data?.id ?? "new"}`}
          initial={importDraft ?? (editing ? { title: editing.title, profile: editing.profile } : master.data ? { title: master.data.title, profile: master.data.profile } : newProfile())}
          editing={creationMode === "upload" ? !!updateExistingId : !!master.data || !!editing}
          pending={save.isPending}
          onSave={async (payload) => {
            if (creationMode === "upload" && updateExistingId) {
              if (!window.confirm("Update the selected existing profile? This will replace its profile details.")) return false;
              setError(""); setMessage("");
              try {
                await profilesApi.update(updateExistingId, payload);
                await queryClient.invalidateQueries({ queryKey: ["profiles"] });
                setMessage("Imported profile updated successfully.");
                reset();
                return true;
              } catch (err) {
                setError(err instanceof Error ? err.message : "Could not update profile");
                return false;
              }
            }
            return submit(payload);
          }}
          onCancel={reset}
          onDirtyChange={setDirty}
        />
      </div>
    </div>
  </div>;
}
