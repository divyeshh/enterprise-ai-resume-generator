import { useEffect, useState } from "react";

type Data = Record<string, unknown>;
export type ProfileDraft = { title: string; profile: Data };

const record = (value: unknown): Data =>
  value !== null && typeof value === "object" && !Array.isArray(value) ? value as Data : {};
const records = (value: unknown): Data[] => Array.isArray(value) ? value.map(record) : [];
const strings = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
const text = (value: unknown): string => typeof value === "string" ? value : "";
const inputClass = "mt-1 w-full rounded-lg border border-slate-300 p-2";

type Field = {
  key: string;
  label: string;
  kind?: "text" | "email" | "url" | "date" | "long" | "list" | "checkbox" | "select";
  required?: boolean;
  options?: string[];
};

function StringList({ label, value, onChange, options }: {
  label: string; value: string[]; onChange: (value: string[]) => void; options?: string[];
}) {
  return <div className="space-y-2">
    <p className="text-sm font-medium">{label}</p>
    {value.map((item, index) => <div key={index} className="flex gap-2">
      {options ? <select aria-label={`${label} ${index + 1}`} className={inputClass} value={item} onChange={(event) => onChange(value.map((entry, i) => i === index ? event.target.value : entry))}>
        {options.map((option) => <option key={option} value={option}>{option.replaceAll("_", " ")}</option>)}
      </select> : <input required aria-label={`${label} ${index + 1}`} className={inputClass} value={item} onChange={(event) => onChange(value.map((entry, i) => i === index ? event.target.value : entry))} />}
      <button type="button" className="text-sm text-red-700" onClick={() => onChange(value.filter((_, i) => i !== index))} aria-label={`Remove ${label} ${index + 1}`}>Remove</button>
    </div>)}
    <button type="button" className="text-sm text-indigo-700" onClick={() => onChange([...value, options?.[0] ?? ""])}>Add {label.toLowerCase()}</button>
  </div>;
}

function EntryFields({ entry, fields, prefix, onChange }: {
  entry: Data; fields: Field[]; prefix: string; onChange: (value: Data) => void;
}) {
  return <div className="grid gap-3 sm:grid-cols-2">
    {fields.map((field) => {
      const label = `${prefix} ${field.label}`;
      const set = (value: unknown) => onChange({
        ...entry,
        [field.key]: value,
        ...(field.key === "is_current" && value === true ? { end_date: null } : {}),
      });
      if (field.kind === "list") return <div className="sm:col-span-2" key={field.key}>
        <StringList label={label} value={strings(entry[field.key])} onChange={set} options={field.options} />
      </div>;
      if (field.kind === "checkbox") return <label key={field.key} className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={entry[field.key] === true} onChange={(event) => set(event.target.checked)} />{label}
      </label>;
      if (field.kind === "select") return <label key={field.key} className="text-sm">{label}
        <select className={inputClass} value={text(entry[field.key])} onChange={(event) => set(event.target.value)} required={field.required}>
          {field.options?.map((option) => <option key={option} value={option}>{option}</option>)}
        </select>
      </label>;
      const value = text(entry[field.key]);
      return <label key={field.key} className={`text-sm ${field.kind === "long" ? "sm:col-span-2" : ""}`}>
        {label}{field.required && " *"}
        {field.kind === "long" ? <textarea className={inputClass} required={field.required} value={value} onChange={(event) => set(field.required ? event.target.value : event.target.value || null)} /> :
          <input className={inputClass} type={field.kind ?? "text"} required={field.required || (field.key === "end_date" && prefix.startsWith("Employment") && entry.is_current !== true)} disabled={field.key === "end_date" && prefix.startsWith("Employment") && entry.is_current === true} value={value} onChange={(event) => set(field.required ? event.target.value : event.target.value || null)} />}
      </label>;
    })}
  </div>;
}

const sections: { key: string; title: string; item: string; initial: Data; fields: Field[] }[] = [
  { key: "employment", title: "Work experience", item: "Employment", initial: { employer: "", job_title: "", start_date: "", end_date: null, is_current: false, responsibilities: [], achievements: [], technologies: [] }, fields: [
    { key: "employer", label: "Company", required: true }, { key: "job_title", label: "Job title", required: true }, { key: "location", label: "Location" },
    { key: "start_date", label: "Start date", kind: "date", required: true }, { key: "end_date", label: "End date", kind: "date" },
    { key: "is_current", label: "Currently working here", kind: "checkbox" },
    { key: "responsibilities", label: "Responsibilities", kind: "list" }, { key: "technologies", label: "Technologies", kind: "list" }, { key: "achievements", label: "Achievements and verified results", kind: "list" },
  ] },
  { key: "projects", title: "Projects", item: "Project", initial: { name: "", description: "", responsibilities: [], technologies: [], results: [] }, fields: [
    { key: "name", label: "Name", required: true }, { key: "url", label: "URL", kind: "url" },
    { key: "business_problem", label: "Business problem or objective", kind: "long" }, { key: "description", label: "Description and implementation", kind: "long", required: true },
    { key: "responsibilities", label: "Responsibilities", kind: "list" }, { key: "technologies", label: "Technologies", kind: "list" }, { key: "results", label: "Results", kind: "list" },
  ] },
  { key: "education", title: "Education", item: "Education", initial: { institution: "" }, fields: [
    { key: "institution", label: "Institution", required: true }, { key: "degree", label: "Degree" }, { key: "field_of_study", label: "Specialization" },
    { key: "start_date", label: "Start date", kind: "date" }, { key: "end_date", label: "Graduation date", kind: "date" }, { key: "description", label: "Additional details", kind: "long" },
  ] },
  { key: "certifications", title: "Certifications", item: "Certification", initial: { name: "", issuer: "" }, fields: [
    { key: "name", label: "Name", required: true }, { key: "issuer", label: "Issuing organization", required: true }, { key: "issue_date", label: "Issue date", kind: "date" },
    { key: "expiration_date", label: "Expiration date", kind: "date" }, { key: "credential_id", label: "Credential ID" }, { key: "url", label: "Verification URL", kind: "url" },
  ] },
  { key: "achievements", title: "Other achievements", item: "Achievement", initial: { title: "", description: "" }, fields: [
    { key: "title", label: "Title", required: true }, { key: "description", label: "Description", kind: "long", required: true }, { key: "date", label: "Date", kind: "date" },
  ] },
  { key: "languages", title: "Languages", item: "Language", initial: { language: "", proficiency: "beginner" }, fields: [
    { key: "language", label: "Name", required: true }, { key: "proficiency", label: "Proficiency", kind: "select", required: true, options: ["beginner", "intermediate", "advanced", "native"] },
  ] },
];

export default function ProfileForm({ initial, editing, pending, onSave, onCancel, onDirtyChange }: {
  initial: ProfileDraft; editing: boolean; pending: boolean;
  onSave: (draft: ProfileDraft) => Promise<boolean>; onCancel: () => void; onDirtyChange: (dirty: boolean) => void;
}) {
  const [draft, setDraft] = useState<ProfileDraft>(() => structuredClone(initial));
  const [category, setCategory] = useState("");
  const [error, setError] = useState("");
  const [initialValue] = useState(() => JSON.stringify(initial));
  const dirty = JSON.stringify(draft) !== initialValue;
  useEffect(() => { onDirtyChange(dirty); }, [dirty, onDirtyChange]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => { if (dirty) event.preventDefault(); };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const setProfile = (key: string, value: unknown) => setDraft((current) => ({ ...current, profile: { ...current.profile, [key]: value } }));
  const profile = draft.profile;
  const skills = record(profile.technical_skills);
  const contact = record(profile.contact);
  const preferences = record(profile.career_preferences);
  const cancel = () => { if (!dirty || window.confirm("Discard unsaved profile changes?")) onCancel(); };

  return <form className="space-y-6 rounded-xl border border-slate-200 bg-white p-5" onSubmit={async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    setError("");
    if (draft.title.trim().length < 2 || text(contact.full_name).trim().length < 2 || !text(preferences.target_role).trim()) {
      setError("Enter a profile name, full name, and target role.");
      window.setTimeout(() => {
        const first = Array.from(
          form.querySelectorAll<HTMLInputElement>("input, textarea"),
        ).find((element) => element.required && !element.value.trim());
        first?.focus();
      }, 0);
      return;
    }
    await onSave(draft);
  }}>
    <h2 className="text-xl font-semibold">{editing ? "Edit profile" : "Create profile"}</h2>
    <p className="text-sm text-slate-500">Fields marked * are required. Add only information you can verify.</p>
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    <label className="block text-sm">Profile name *<input className={inputClass} required minLength={2} maxLength={300} value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} /></label>
    <fieldset className="space-y-3"><legend className="font-semibold">Personal information</legend>
      <EntryFields entry={contact} prefix="Contact" onChange={(value) => setProfile("contact", value)} fields={[
        { key: "full_name", label: "Full name", required: true }, { key: "email", label: "Email", kind: "email", required: true },
        { key: "phone", label: "Phone" }, { key: "location", label: "Location" },
      ]} />
      <EntryList title="Professional links" item="Link" entries={records(contact.links)} initial={{ label: "", url: "" }} fields={[{ key: "label", label: "Label", required: true }, { key: "url", label: "URL", kind: "url", required: true }]} onChange={(links) => setProfile("contact", { ...contact, links })} />
    </fieldset>
    <fieldset className="space-y-3"><legend className="font-semibold">Professional information</legend>
      <EntryFields entry={preferences} prefix="Career" onChange={(value) => setProfile("career_preferences", value)} fields={[
        { key: "target_role", label: "Target role", required: true }, { key: "preferred_locations", label: "Preferred locations", kind: "list" },
        { key: "employment_types", label: "Employment types", kind: "list", options: ["full_time", "part_time", "contract", "internship", "temporary"] },
        { key: "work_preferences", label: "Work preferences", kind: "list" },
      ]} />
      <label className="block text-sm">Professional summary<textarea className={inputClass} value={text(profile.professional_summary)} onChange={(event) => setProfile("professional_summary", event.target.value || null)} /></label>
    </fieldset>
    <fieldset className="space-y-3"><legend className="font-semibold">Technical skills</legend>
      {Object.entries(skills).map(([name, value]) => <div key={name} className="rounded-lg border p-3">
        <StringList label={name} value={strings(value)} onChange={(items) => setProfile("technical_skills", { ...skills, [name]: items })} />
        <button type="button" className="mt-2 text-sm text-red-700" onClick={() => { const updated = { ...skills }; delete updated[name]; setProfile("technical_skills", updated); }}>Remove {name} category</button>
      </div>)}
      <label className="block text-sm">New skill category<input className={inputClass} value={category} onChange={(event) => setCategory(event.target.value)} /></label>
      <button type="button" className="text-sm text-indigo-700" onClick={() => {
        const name = category.trim();
        if (!name || name in skills) { setError("Enter a unique skill category."); return; }
        setProfile("technical_skills", { ...skills, [name]: [] }); setCategory(""); setError("");
      }}>Add skill category</button>
    </fieldset>
    {sections.map((section) => <EntryList key={section.key} title={section.title} item={section.item} fields={section.fields} initial={section.initial} entries={records(profile[section.key])} onChange={(entries) => setProfile(section.key, entries)} />)}
    <section className="rounded-lg bg-slate-50 p-4"><h3 className="font-semibold">Review before saving</h3>
      <p className="mt-2 text-sm">{text(contact.full_name) || "Name not entered"} · {text(preferences.target_role) || "Target role not entered"}</p>
      <p className="text-sm">{records(profile.employment).length} employment entries · {records(profile.projects).length} projects · {records(profile.education).length} education entries</p>
    </section>
    <div className="flex gap-3"><button className="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white" disabled={pending}>{pending ? "Saving…" : editing ? "Save Changes" : "Create Profile"}</button>
      <button type="button" className="rounded-lg border border-slate-300 px-4 py-2" onClick={cancel} disabled={pending}>Cancel</button></div>
  </form>;
}

function EntryList({ title, item, entries, initial, fields, onChange }: {
  title: string; item: string; entries: Data[]; initial: Data; fields: Field[]; onChange: (entries: Data[]) => void;
}) {
  const move = (index: number, direction: number) => {
    const next = [...entries];
    [next[index], next[index + direction]] = [next[index + direction], next[index]];
    onChange(next);
  };
  return <fieldset className="space-y-3"><legend className="font-semibold">{title}</legend>
    {entries.map((entry, index) => <div key={index} className="space-y-3 rounded-lg border border-slate-200 p-3">
      <h4 className="font-medium">{item} {index + 1}</h4>
      <EntryFields entry={entry} fields={fields} prefix={`${item} ${index + 1}`} onChange={(updated) => onChange(entries.map((value, i) => i === index ? updated : value))} />
      <div className="flex gap-3 text-sm">
        <button type="button" disabled={index === 0} onClick={() => move(index, -1)} aria-label={`Move ${item} ${index + 1} up`}>Move up</button>
        <button type="button" disabled={index === entries.length - 1} onClick={() => move(index, 1)} aria-label={`Move ${item} ${index + 1} down`}>Move down</button>
        <button type="button" className="text-red-700" onClick={() => onChange(entries.filter((_, i) => i !== index))} aria-label={`Remove ${item} ${index + 1}`}>Remove</button>
      </div>
    </div>)}
    <button type="button" className="text-sm text-indigo-700" onClick={() => onChange([...entries, structuredClone(initial)])}>Add {item.toLowerCase()}</button>
  </fieldset>;
}
