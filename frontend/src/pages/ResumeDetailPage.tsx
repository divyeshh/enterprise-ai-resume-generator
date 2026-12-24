import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";

import { resumesApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";
import ErrorMessage from "../components/ErrorMessage";

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function records(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.map(record).filter((item) => item !== null) : [];
}

function strings(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function text(value: unknown): string {
  return typeof value === "string"
    ? value
    : typeof value === "number"
      ? String(value)
      : "";
}

function BulletList({ items }: { items: string[] }) {
  return items.length > 0 ? <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{items.map((item, index) => <li key={index}>{item}</li>)}</ul> : null;
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export default function ResumeDetailPage() {
  const { resumeId = "" } = useParams();
  const [acknowledgeReview, setAcknowledgeReview] = useState(false);
  const [downloadError, setDownloadError] = useState("");
  const [editing, setEditing] = useState(false);
  const [draftDocument, setDraftDocument] = useState<Record<string, unknown> | null>(null);
  const [templateId, setTemplateId] = useState("ats_professional");
  const [proposal, setProposal] = useState<{
    proposal_id: string;
    improvements: {
      section: string;
      proposed_content: Record<string, unknown>;
      rationale: string;
      evidence_references: unknown[];
    }[];
  } | null>(null);
  const [compareVersionId, setCompareVersionId] = useState("");
  const [improvementLoading, setImprovementLoading] = useState(false);
  const queryClient = useQueryClient();
  const resume = useQuery({
    queryKey: ["resume", resumeId],
    queryFn: () => resumesApi.get(resumeId),
    refetchInterval: (query) => {
      const status = query.state.data?.generation_status;
      return status === "pending" || status === "running" ? 4000 : false;
    },
  });
  const versions = useQuery({
    queryKey: ["resume-versions", resumeId],
    queryFn: () => resumesApi.versions(resumeId),
  });
  const editMutation = useMutation({
    mutationFn: () =>
      resumesApi.edit(resumeId, draftDocument, templateId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["resume", resumeId] });
      queryClient.invalidateQueries({ queryKey: ["resume-versions", resumeId] });
      setEditing(false);
    },
  });
  const validateMutation = useMutation({
    mutationFn: () => resumesApi.validate(resumeId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["resume", resumeId] });
      queryClient.invalidateQueries({ queryKey: ["resume-versions", resumeId] });
    },
  });


  const download = async (format: "pdf" | "docx") => {
    setDownloadError("");
    try {
      const blob =
        format === "pdf"
          ? await resumesApi.exportPdf(
              resumeId,
              acknowledgeReview,
              data.template_id ?? "ats_professional",
            )
          : await resumesApi.exportDocx(
              resumeId,
              acknowledgeReview,
              data.template_id ?? "ats_professional",
            );
      downloadBlob(blob, `${resume.data?.title ?? "resume"}.${format}`);
    } catch (error) {
      setDownloadError(error instanceof Error ? error.message : "Download failed");
    }
  };

  if (resume.isLoading) return <p className="text-sm text-slate-500">Loading resume…</p>;
  if (resume.error) return <ErrorMessage message="Unable to load resume." />;
  const data = resume.data!;
  const document = data.resume_json as Record<string, unknown> | null;
  const ats = data.ats_evaluation as Record<string, unknown> | null;
  const review = data.review_results as Record<string, unknown> | null;
  const issues = records(review?.factual_issues);
  const blocking = issues.some((issue) => issue.severity === "blocking");
  const approved = review?.approved === true &&
    review.quality_assessment !== "needs_revision" && !blocking;
  const needsReview = data.generation_status === "needs_review" ||
    (data.generation_status === "completed" && !approved);
  const canDownload = data.generation_status === "completed"
    ? approved
    : data.generation_status === "needs_review" && !!review && !blocking && acknowledgeReview;
  const contact = record(document?.contact);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Resume details</p>
          <h1 className="text-2xl font-bold">{data.title}</h1>
        </div>
        <StatusBadge status={needsReview ? "needs_review" : data.generation_status} />
      </div>

      {(data.generation_status === "pending" || data.generation_status === "running") && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800">
          Local generation is running. This can take several minutes. Polling every 4 seconds.
          {data.current_stage && <p className="mt-1">Last reported stage: {data.current_stage.replaceAll("_", " ")}.</p>}
        </div>
      )}

      {downloadError && <ErrorMessage message={downloadError} />}

      {data.generation_status === "failed" && (
        <ErrorMessage message={
          typeof data.failure_info?.message === "string"
            ? `Generation failed: ${data.failure_info.message}`
            : "Generation failed. Please try again."
        } />
      )}

      {needsReview && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <p className="font-semibold text-amber-900">This draft needs review</p>
          {blocking || !review || data.generation_status === "completed" ? (
            <p className="mt-2 text-sm text-amber-900">Export is unavailable until the review issues are resolved.</p>
          ) : (
            <label className="mt-2 flex items-center gap-2 text-sm text-amber-900">
              <input type="checkbox" checked={acknowledgeReview} onChange={(event) => setAcknowledgeReview(event.target.checked)} />
              I reviewed the unresolved resume findings and accept export of this draft.
            </label>
          )}
        </div>
      )}

      {data.generation_status !== "pending" && data.generation_status !== "running" && data.generation_status !== "failed" && document && (
        <div className="flex gap-3">
          <button onClick={() => {
            setDraftDocument(structuredClone(document));
            setTemplateId(data.template_id ?? "ats_professional");
            setEditing(true);
          }} className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold">
            Edit Resume
          </button>
          <button onClick={() => {
            setProposal(null);
            setImprovementLoading(true);
            void resumesApi.improve(resumeId, [
              "professional_summary",
              "technical_skills",
              "experience",
              "projects",
              "overall_relevance",
            ]).then((value) => setProposal(value)).catch((error) => setDownloadError(error instanceof Error ? error.message : "Improvement proposal failed")).finally(() => setImprovementLoading(false));
          }} className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold">
            {improvementLoading ? "Preparing improvements…" : "Improve Resume"}
          </button>
          <button
            onClick={() => validateMutation.mutate()}
            disabled={validateMutation.isPending}
            className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold"
          >
            {validateMutation.isPending ? "Validating…" : "Validate Resume"}
          </button>
          <button disabled={!canDownload} onClick={() => download("pdf")} className="focus-ring inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">
            <Download size={16} /> Download PDF
          </button>
          <button disabled={!canDownload} onClick={() => download("docx")} className="focus-ring inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold disabled:opacity-50">
            <Download size={16} /> Download DOCX
          </button>
        </div>
      )}

      {proposal && (
        <div className="rounded-xl border border-indigo-200 bg-white p-5">
          <h2 className="font-semibold">Improvement proposal</h2>
          <p className="mt-1 text-sm text-slate-500">Only accepted evidence-grounded changes should be applied. Existing resume facts are preserved.</p>
          <div className="mt-4 space-y-3">
            {proposal.improvements.map((item) => (
              <div key={item.section} className="rounded-lg border border-slate-100 p-3">
                <p className="font-medium capitalize">{item.section.replaceAll("_", " ")}</p>
                <p className="mt-1 text-sm text-slate-600">{item.rationale}</p>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-3">
            <button className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" onClick={async () => {
              try {
                await resumesApi.applyImprovement(resumeId, proposal.proposal_id);
                setProposal(null);
                queryClient.invalidateQueries({ queryKey: ["resume", resumeId] });
                queryClient.invalidateQueries({ queryKey: ["resume-versions", resumeId] });
              } catch (error) {
                setDownloadError(error instanceof Error ? error.message : "Could not apply improvement.");
              }
            }}>Apply proposal</button>
            <button className="rounded-lg border border-slate-300 px-4 py-2 text-sm" onClick={() => setProposal(null)}>Reject</button>
          </div>
        </div>
      )}

      {editing && draftDocument && (
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Edit Resume</h2>
          <p className="mt-1 text-sm text-slate-500">Master profile facts remain unchanged. New claims require separate profile verification.</p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <label className="text-sm">Professional headline
              <input className="mt-1 w-full rounded-lg border border-slate-300 p-2" value={text(draftDocument.target_role)} onChange={(event) => setDraftDocument({ ...draftDocument, target_role: event.target.value })} />
            </label>
            <label className="text-sm">Template
              <select className="mt-1 w-full rounded-lg border border-slate-300 p-2" value={templateId} onChange={(event) => setTemplateId(event.target.value)}>
                <option value="ats_professional">ATS Professional</option>
                <option value="classic_professional">Classic Professional</option>
                <option value="modern_technical">Modern Technical</option>
                <option value="compact_professional">Compact Professional</option>
                <option value="executive_professional">Executive Professional</option>
              </select>
            </label>
          </div>
          <label className="mt-4 block text-sm">Professional summary
            <textarea className="mt-1 min-h-28 w-full rounded-lg border border-slate-300 p-2" value={typeof draftDocument.professional_summary === "string" ? draftDocument.professional_summary : ""} onChange={(event) => setDraftDocument({ ...draftDocument, professional_summary: event.target.value })} />
          </label>
          {records(draftDocument.technical_skills).length > 0 && (
            <fieldset className="mt-4 space-y-3">
              <legend className="font-semibold">Technical skills</legend>
              {records(draftDocument.technical_skills).map((category, index) => (
                <label key={index} className="block text-sm">
                  {text(category.category)}
                  <textarea
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2"
                    value={strings(category.skills).join(", ")}
                    onChange={(event) => {
                      const skills = records(draftDocument.technical_skills);
                      skills[index] = { ...skills[index], skills: event.target.value.split(",").map((skill) => skill.trim()).filter(Boolean) };
                      setDraftDocument({ ...draftDocument, technical_skills: skills });
                    }}
                  />
                </label>
              ))}
            </fieldset>
          )}
          {records(draftDocument.employment).length > 0 && (
            <fieldset className="mt-4 space-y-4">
              <legend className="font-semibold">Experience bullets</legend>
              {records(draftDocument.employment).map((employment, index) => (
                <label key={index} className="block text-sm">
                  {[text(employment.job_title), text(employment.employer)].filter(Boolean).join(" — ") || `Employment ${index + 1}`}
                  <textarea
                    className="mt-1 min-h-24 w-full rounded-lg border border-slate-300 p-2"
                    value={[...strings(employment.responsibilities), ...strings(employment.achievements)].join("\n")}
                    onChange={(event) => {
                      const entries = records(draftDocument.employment);
                      entries[index] = {
                        ...entries[index],
                        responsibilities: event.target.value.split("\n").map((item) => item.trim()).filter(Boolean),
                        achievements: [],
                      };
                      setDraftDocument({ ...draftDocument, employment: entries });
                    }}
                  />
                </label>
              ))}
            </fieldset>
          )}
          {records(draftDocument.projects).length > 0 && (
            <fieldset className="mt-4 space-y-3">
              <legend className="font-semibold">Projects</legend>
              {records(draftDocument.projects).map((project, index) => (
                <label key={index} className="block text-sm">
                  {text(project.name) || `Project ${index + 1}`}
                  <textarea
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2"
                    value={text(project.description)}
                    onChange={(event) => {
                      const projects = records(draftDocument.projects);
                      projects[index] = { ...projects[index], description: event.target.value };
                      setDraftDocument({ ...draftDocument, projects });
                    }}
                  />
                </label>
              ))}
            </fieldset>
          )}
          {records(draftDocument.education).length > 0 && (
            <fieldset className="mt-4 space-y-3">
              <legend className="font-semibold">Education</legend>
              {records(draftDocument.education).map((education, index) => (
                <label key={index} className="block text-sm">
                  Institution
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2"
                    value={text(education.institution)}
                    onChange={(event) => {
                      const entries = records(draftDocument.education);
                      entries[index] = { ...entries[index], institution: event.target.value };
                      setDraftDocument({ ...draftDocument, education: entries });
                    }}
                  />
                </label>
              ))}
            </fieldset>
          )}
          {records(draftDocument.certifications).length > 0 && (
            <fieldset className="mt-4 space-y-3">
              <legend className="font-semibold">Certifications</legend>
              {records(draftDocument.certifications).map((certification, index) => (
                <label key={index} className="block text-sm">
                  Certification
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 p-2"
                    value={`${text(certification.name)} — ${text(certification.issuer)}`.trim()}
                    onChange={(event) => {
                      const parts = event.target.value.split("—").map((part) => part.trim());
                      const entries = records(draftDocument.certifications);
                      entries[index] = {
                        ...entries[index],
                        name: parts[0] ?? "",
                        issuer: parts[1] ?? "",
                      };
                      setDraftDocument({ ...draftDocument, certifications: entries });
                    }}
                  />
                </label>
              ))}
            </fieldset>
          )}
          <div className="mt-4 flex gap-3">
            <button className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" onClick={() => editMutation.mutate()} disabled={editMutation.isPending}>
              {editMutation.isPending ? "Saving…" : "Save New Version"}
            </button>
            <button className="rounded-lg border border-slate-300 px-4 py-2 text-sm" onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </div>
      )}

      {versions.data && versions.data.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Version History</h2>
          <label className="mt-3 block text-sm">
            Compare with
            <select className="ml-2 rounded-lg border border-slate-300 p-2" value={compareVersionId} onChange={(event) => setCompareVersionId(event.target.value)}>
              <option value="">Select a saved version</option>
              {versions.data.map((version) => (
                <option key={version.id} value={version.id}>
                  {version.change_type.replaceAll("_", " ")} · {new Date(version.created_at).toLocaleString()}
                </option>
              ))}
            </select>
          </label>
          {compareVersionId && (() => {
            const compared = versions.data.find((version) => version.id === compareVersionId);
            if (!compared) return null;
            const before = typeof compared.resume_json.professional_summary === "string" ? compared.resume_json.professional_summary : "";
            const after = typeof document?.professional_summary === "string" ? document.professional_summary : "";
            return (
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                <div className="rounded-lg bg-slate-50 p-3 text-sm"><p className="font-semibold">Compared version summary</p><p className="mt-2">{before || "No summary"}</p></div>
                <div className="rounded-lg bg-indigo-50 p-3 text-sm"><p className="font-semibold">Current summary</p><p className="mt-2">{after || "No summary"}</p></div>
              </div>
            );
          })()}
          <div className="mt-3 space-y-2">
            {versions.data.slice(0, 10).map((version) => (
              <div key={version.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                <span>{version.change_type.replaceAll("_", " ")} · {new Date(version.created_at).toLocaleString()}</span>
                <button className="rounded-lg border border-slate-300 px-3 py-1.5" onClick={async () => {
                  await resumesApi.restoreVersion(resumeId, version.id);
                  queryClient.invalidateQueries({ queryKey: ["resume", resumeId] });
                  queryClient.invalidateQueries({ queryKey: ["resume-versions", resumeId] });
                }}>Restore</button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <article className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8">
          {document ? <>
          <h2 className="text-2xl font-bold">{text(contact?.full_name) || "Name unavailable"}</h2>
          <p className="mt-1 text-sm text-slate-500">{[contact?.email, contact?.phone, contact?.location].map(text).filter(Boolean).join(" · ")}</p>
          {text(document.target_role) && <p className="mt-2 font-semibold">{text(document.target_role)}</p>}
          {typeof document?.professional_summary === "string" && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Professional Summary</h3>
              <p className="mt-3 text-sm leading-6">{document.professional_summary}</p>
            </section>
          )}
          {records(document.technical_skills).length > 0 && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Technical Skills</h3>
              <div className="mt-3 space-y-1 text-sm">
                {records(document.technical_skills).map((category, index) => (
                  <p key={index}><span className="font-semibold">{text(category.category)}:</span> {strings(category.skills).join(", ")}</p>
                ))}
              </div>
            </section>
          )}
          {records(document.employment).length > 0 && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Experience</h3>
              {records(document.employment).map((employment, index) => <div key={index} className="mt-3">
                <p className="font-semibold">{[text(employment.job_title), text(employment.employer)].filter(Boolean).join(" — ")}</p>
                <p className="text-sm text-slate-500">{[text(employment.location), [text(employment.start_date), employment.is_current ? "Present" : text(employment.end_date)].filter(Boolean).join(" – ")].filter(Boolean).join(" · ")}</p>
                <BulletList items={[...strings(employment.responsibilities), ...strings(employment.achievements)]} />
                {strings(employment.technologies).length > 0 && <p className="mt-2 text-sm">Technologies: {strings(employment.technologies).join(", ")}</p>}
              </div>)}
            </section>
          )}
          {records(document.projects).length > 0 && <section className="mt-6">
            <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Projects</h3>
            {records(document.projects).map((project, index) => <div key={index} className="mt-3">
              <p className="font-semibold">{text(project.name)}</p>
              {text(project.description) && <p className="mt-1 text-sm">{text(project.description)}</p>}
              {text(project.business_problem) && <p className="mt-1 text-sm">{text(project.business_problem)}</p>}
              <BulletList items={[...strings(project.responsibilities), ...strings(project.results)]} />
              {strings(project.technologies).length > 0 && <p className="mt-2 text-sm">Technologies: {strings(project.technologies).join(", ")}</p>}
              {text(project.url) && <p className="mt-1 break-all text-sm">{text(project.url)}</p>}
            </div>)}
          </section>}
          {records(document.education).length > 0 && <section className="mt-6">
            <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Education</h3>
            {records(document.education).map((item, index) => <div key={index} className="mt-3 text-sm">
              <p className="font-semibold">{[text(item.degree), text(item.field_of_study)].filter(Boolean).join(" — ")}</p>
              <p>{text(item.institution)} {[text(item.start_date), text(item.end_date)].filter(Boolean).join(" – ")}</p>
              {text(item.description) && <p>{text(item.description)}</p>}
            </div>)}
          </section>}
          {records(document.certifications).length > 0 && <section className="mt-6">
            <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Certifications</h3>
            {records(document.certifications).map((item, index) => <p key={index} className="mt-2 text-sm">{[text(item.name), text(item.issuer), text(item.issue_date)].filter(Boolean).join(" · ")}</p>)}
          </section>}
          {strings(document.achievements).length > 0 && <section className="mt-6"><h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Achievements</h3><BulletList items={strings(document.achievements)} /></section>}
          {records(document.additional_sections).map((section, index) => <section key={index} className="mt-6"><h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">{text(section.title)}</h3><BulletList items={strings(section.items)} /></section>)}
          </> : <p className="text-sm text-slate-500">No resume draft is available.</p>}
        </article>
        <aside className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">ATS Alignment</h2>
            {ats?.assessment_version === "consistency-v1" || ats?.assessment_version === "evidence-v2" ? (
              <div className="mt-3">
                {ats.assessment_version === "evidence-v2" ? (
                  <div className="grid grid-cols-3 gap-2">
                    {([
                      ["Suitability", ats.candidate_suitability_score],
                      ["Optimization", ats.resume_optimization_score],
                      ["Quality", ats.resume_quality_score],
                    ] as [string, unknown][]).map(([label, score]) => (
                      <div key={String(label)} className="rounded-lg bg-indigo-50 p-2 text-center">
                        <p className="text-xs text-slate-600">{label}</p>
                        <p className="text-lg font-bold text-indigo-700">{text(score) || "N/A"}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-3xl font-bold text-indigo-700">{String(ats.alignment_score ?? "Unavailable")}</p>
                )}
                <p className="mt-1 text-xs text-slate-500">Internal job alignment, not an employer ATS score.</p>
                {ats.historical_derived === true && <p className="mt-2 text-xs text-slate-600">Recalculated from the historical snapshot; the original record is unchanged.</p>}
                {ats.assessment_version === "evidence-v2" && record(ats.score_categories) && (
                      <details className="mt-3 rounded-lg border border-slate-100 p-3 text-xs text-slate-600">
                        <summary className="cursor-pointer font-medium">Advanced assessment details</summary>
                        <div className="mt-2 space-y-1">
                          {Object.entries(record(ats.score_categories) ?? {}).filter(([name]) => name !== "resume_optimization" && name !== "resume_quality").map(([name, category]) => {
                            const details = record(category);
                            return <p key={name}>
                              {name.replaceAll("_", " ")}: {text(details?.coverage)} / 100
                            </p>;
                          })}
                        </div>
                      </details>
                )}
                {(["required", "preferred"] as const).map((priority) => {
                  const coverage = record(ats[`${priority}_coverage`]);
                  return <p key={priority} className="mt-2 text-sm capitalize">{priority}: {String(coverage?.matched ?? 0)} / {String(coverage?.total ?? 0)} matched</p>;
                })}
                {(["matched", "partially_matched", "missing", "uncertain"] as const).map((status) => {
                  const items = records(ats.requirements).filter((item) => item.status === status);
                  if (status === "matched") return items.length > 0 && <section key={status} className="mt-3 text-sm">
                    <h3 className="font-semibold">Matched skills</h3>
                    <div className="mt-2 flex flex-wrap gap-2">{items.map((item) => <span key={text(item.identifier)} className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800">{text(item.requirement)}</span>)}</div>
                  </section>;
                  if (status === "missing" || status === "partially_matched" || status === "uncertain") return items.length > 0 && <section key={status} className="mt-3 text-sm">
                    <h3 className="font-semibold">{status === "missing" ? "Areas to improve" : status === "partially_matched" ? "Add specific details" : "Could not verify"}</h3>
                    <ul className="mt-1 space-y-2">{items.map((item) => <li key={text(item.identifier)}>
                      <p>{text(item.requirement)} ({text(item.priority)})</p>
                      <p className="text-xs text-slate-600">{text(item.explanation)}</p>
                    </li>)}</ul>
                  </section>;
                })}
                {ats.assessment_version !== "evidence-v2" && text(ats.score_explanation) && <p className="mt-3 text-xs text-slate-600">{text(ats.score_explanation)}</p>}
              </div>
            ) : <p className="mt-3 text-sm text-slate-500">{text(ats?.validation_error) || (ats ? "Historical ATS assessment has not been validated." : "ATS evaluation unavailable.")}</p>}
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">Reviewer Findings</h2>
            {review ? (
              <div className="mt-3 text-sm text-slate-700">
                <p>{approved ? "Approved" : "Needs review"}{text(review.quality_assessment) ? ` · ${text(review.quality_assessment).replaceAll("_", " ")}` : ""}</p>
                {issues.length > 0 && <><p className="mt-3 font-semibold">Factual findings</p><BulletList items={issues.map((issue) => [text(issue.severity), text(issue.message)].filter(Boolean).join(": ")).filter(Boolean)} /></>}
                {strings(review.formatting_issues).length > 0 && <><p className="mt-3 font-semibold">Formatting</p><BulletList items={strings(review.formatting_issues)} /></>}
                {strings(review.revision_instructions).length > 0 && <><p className="mt-3 font-semibold">Suggested revisions</p><BulletList items={strings(review.revision_instructions)} /></>}
                {strings(review.remaining_limitations).length > 0 && <><p className="mt-3 font-semibold">Remaining limitations</p><BulletList items={strings(review.remaining_limitations)} /></>}
              </div>
            ) : <p className="mt-3 text-sm text-slate-500">No reviewer findings available.</p>}
          </div>
        </aside>
      </div>
    </div>
  );
}
