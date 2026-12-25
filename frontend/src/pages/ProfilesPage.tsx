import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useBlocker } from "react-router-dom";
import type { BlockerFunction } from "react-router-dom";

import { profilesApi } from "../api/resources";
import { ApiError } from "../api/client";
import ErrorMessage from "../components/ErrorMessage";
import ProfileForm from "../components/ProfileForm";
import type { ProfileDraft } from "../components/ProfileForm";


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

function profileApiError(error: unknown): { message: string; field: string | null } {
  if (!(error instanceof ApiError) || !Array.isArray(error.detail)) {
    return {
      message: error instanceof Error ? error.message : "Could not save profile",
      field: null,
    };
  }
  const issues = error.detail
    .filter((item): item is { loc?: unknown[]; msg?: unknown } =>
      !!item && typeof item === "object",
    )
    .map((item) => {
      const loc = Array.isArray(item.loc) ? item.loc.map(String) : [];
      const field = loc.filter((entry) => entry !== "body").join(".");
      const message = typeof item.msg === "string" ? item.msg : "Invalid value";
      return { field, message };
    });
  const issue = issues[0];
  return {
    message: issue
      ? issues.map((entry) => entry.field ? `${entry.field}: ${entry.message}` : entry.message).join("; ")
      : "Invalid profile data",
    field: issue?.field ?? null,
  };
}

export default function ProfilesPage() {
  const [formKey, setFormKey] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [creationMode, setCreationMode] = useState<"manual" | "upload">("manual");
  const [importDraft, setImportDraft] = useState<ProfileDraft | null>(null);
  const [importWarnings, setImportWarnings] = useState<string[]>([]);
  const [unclassifiedText, setUnclassifiedText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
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
  const master = useQuery({ queryKey: ["master-profile"], queryFn: () => profilesApi.master(), retry: false });
  const save = useMutation({
    mutationFn: (payload: ProfileDraft) => profilesApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const importResume = useMutation({
    mutationFn: (file: File) => profilesApi.importResume(file),
  });
  const reset = () => {
    setImportDraft(null);
    setImportWarnings([]);
    setUnclassifiedText("");
    setSelectedFile(null);
    setDirty(false);
    setFormKey((key) => key + 1);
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
        setMessage("Master profile created successfully.");
      }
      reset();
      return true;
    } catch (err) {
      const parsed = profileApiError(err);
      setError(parsed.message);
      if (parsed.field) {
        window.setTimeout(() => {
          const escaped = parsed.field?.replaceAll("_", " ");
          const candidates = Array.from(
            document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(
              "input, textarea, select",
            ),
          );
          const first = candidates.find((element) =>
            `${element.getAttribute("aria-label") ?? ""} ${element.previousElementSibling?.textContent ?? ""}`
              .toLowerCase()
              .includes(escaped?.toLowerCase() ?? ""),
          );
          first?.focus();
        }, 0);
      }
      return false;
    }
  };

  return <div className="space-y-6">
    <h1 className="text-2xl font-bold">My Profile</h1>
    <div className="sticky top-16 z-20 flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm shadow-sm">
      <span className={dirty ? "font-semibold text-amber-700" : "font-semibold text-emerald-700"}>
        {dirty ? "Unsaved changes" : "Saved"}
      </span>
      {dirty && <span className="text-slate-500">Review and save before leaving</span>}
    </div>
    {message && <p role="status" className="text-sm text-emerald-700">{message}</p>}
    {error && <ErrorMessage message={error} />}
    <div className="max-w-5xl space-y-6">
      <div className="space-y-4">
        <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-2">
          <button type="button" className={`flex-1 rounded-lg px-3 py-2 text-sm ${creationMode === "manual" ? "bg-indigo-600 text-white" : ""}`} onClick={() => { setCreationMode("manual"); reset(); }}>Create profile manually</button>
          <button type="button" className={`flex-1 rounded-lg px-3 py-2 text-sm ${creationMode === "upload" ? "bg-indigo-600 text-white" : ""}`} onClick={() => { setCreationMode("upload"); reset(); }}>Upload resume</button>
        </div>
        {creationMode === "upload" && <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Upload existing resume</h2>
          <p className="text-sm text-slate-500">PDF or DOCX, up to 5 MB. Local parsing is used first; if needed, resume text is sent to the configured Groq service. No candidate profile is saved automatically.</p>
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
          {importResume.isPending && <p role="status" className="text-sm text-indigo-700">Processing resume locally; external AI processing may follow only after extraction is insufficient…</p>}
          {selectedFile && !importResume.isPending && <button type="button" className="text-sm text-slate-600" onClick={() => reset()}>Cancel upload</button>}
          {importWarnings.length > 0 && <div role="alert" className="rounded-lg bg-amber-50 p-3">
            <p className="font-semibold text-amber-900">Extraction warnings</p>
            <ul className="mt-1 list-disc pl-5 text-sm text-amber-900">{importWarnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
          </div>}
          {unclassifiedText && <label className="block text-sm">Unclassified text<textarea className="mt-1 h-32 w-full rounded-lg border border-slate-300 p-2" readOnly value={unclassifiedText} /></label>}
        </div>}
        <ProfileForm
          key={`${formKey}-${master.data?.id ?? "new"}`}
          initial={importDraft ?? (master.data ? { title: master.data.title, profile: master.data.profile } : newProfile())}
          editing={!!master.data}
          pending={save.isPending}
          onSave={async (payload) => {
            return submit(payload);
          }}
          onCancel={reset}
          onDirtyChange={setDirty}
        />
      </div>
    </div>
  </div>;
}
