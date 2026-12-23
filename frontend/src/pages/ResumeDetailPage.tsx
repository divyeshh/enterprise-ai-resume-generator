import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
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
  const resume = useQuery({
    queryKey: ["resume", resumeId],
    queryFn: () => resumesApi.get(resumeId),
    refetchInterval: (query) => {
      const status = query.state.data?.generation_status;
      return status === "pending" || status === "running" ? 4000 : false;
    },
  });


  const download = async (format: "pdf" | "docx") => {
    setDownloadError("");
    try {
      const blob =
        format === "pdf"
          ? await resumesApi.exportPdf(resumeId, acknowledgeReview)
          : await resumesApi.exportDocx(resumeId, acknowledgeReview);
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
          <button disabled={!canDownload} onClick={() => download("pdf")} className="focus-ring inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">
            <Download size={16} /> Download PDF
          </button>
          <button disabled={!canDownload} onClick={() => download("docx")} className="focus-ring inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold disabled:opacity-50">
            <Download size={16} /> Download DOCX
          </button>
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
                  <div className="mt-3 space-y-1">
                    {Object.entries(record(ats.score_categories) ?? {}).filter(([name]) => name !== "resume_optimization" && name !== "resume_quality").map(([name, category]) => {
                      const details = record(category);
                      return <p key={name} className="text-xs text-slate-600">
                        {name.replaceAll("_", " ")}: {text(details?.coverage)} / 100 ({text(details?.contribution)} weighted points)
                      </p>;
                    })}
                  </div>
                )}
                {(["required", "preferred"] as const).map((priority) => {
                  const coverage = record(ats[`${priority}_coverage`]);
                  return <p key={priority} className="mt-2 text-sm capitalize">{priority}: {String(coverage?.matched ?? 0)} / {String(coverage?.total ?? 0)} matched</p>;
                })}
                {(["matched", "partially_matched", "missing", "uncertain"] as const).map((status) => {
                  const items = records(ats.requirements).filter((item) => item.status === status);
                  return items.length > 0 && <section key={status} className="mt-3 text-sm">
                    <h3 className="font-semibold capitalize">{status} requirements</h3>
                    <ul className="mt-1 space-y-2">{items.map((item) => <li key={text(item.identifier)}>
                      <p>{text(item.requirement)} ({text(item.priority)})</p>
                      <p className="text-xs text-slate-600">{text(item.explanation)}</p>
                      {strings(item.evidence).map((evidence) => <p key={evidence} className="text-xs text-slate-600">{evidence}</p>)}
                    </li>)}</ul>
                  </section>;
                })}
                {text(ats.score_explanation) && <p className="mt-3 text-xs text-slate-600">{text(ats.score_explanation)}</p>}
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
