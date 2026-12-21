import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";

import { resumesApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";
import ErrorMessage from "../components/ErrorMessage";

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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Resume details</p>
          <h1 className="text-2xl font-bold">{data.title}</h1>
        </div>
        <StatusBadge status={data.generation_status} />
      </div>

      {(data.generation_status === "pending" || data.generation_status === "running") && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800">
          Local generation is running. This can take several minutes. Polling every 4 seconds.
        </div>
      )}

      {downloadError && <ErrorMessage message={downloadError} />}

      {data.generation_status === "needs_review" && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <p className="font-semibold text-amber-900">Reviewer acknowledgment required</p>
          <label className="mt-2 flex items-center gap-2 text-sm text-amber-900">
            <input type="checkbox" checked={acknowledgeReview} onChange={(event) => setAcknowledgeReview(event.target.checked)} />
            I reviewed the unresolved resume findings and accept export of this draft.
          </label>
        </div>
      )}

      {data.generation_status !== "pending" && data.generation_status !== "running" && data.generation_status !== "failed" && document && (
        <div className="flex gap-3">
          <button disabled={data.generation_status === "needs_review" && !acknowledgeReview} onClick={() => download("pdf")} className="focus-ring inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">
            <Download size={16} /> Download PDF
          </button>
          <button disabled={data.generation_status === "needs_review" && !acknowledgeReview} onClick={() => download("docx")} className="focus-ring inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold">
            <Download size={16} /> Download DOCX
          </button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <article className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8">
          <h2 className="text-2xl font-bold">{String((document?.contact as Record<string, unknown>)?.full_name ?? "Synthetic Candidate")}</h2>
          <p className="mt-1 text-sm text-slate-500">{String((document?.contact as Record<string, unknown>)?.email ?? "")}</p>
          {typeof document?.professional_summary === "string" && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Professional Summary</h3>
              <p className="mt-3 text-sm leading-6">{document.professional_summary}</p>
            </section>
          )}
          {Array.isArray(document?.technical_skills) && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Technical Skills</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {document.technical_skills.flatMap((category) => {
                  const item = category as Record<string, unknown>;
                  return Array.isArray(item.skills) ? item.skills.map((skill) => <span key={String(skill)} className="rounded-md bg-slate-100 px-2 py-1 text-xs">{String(skill)}</span>) : [];
                })}
              </div>
            </section>
          )}
          {Array.isArray(document?.employment) && (
            <section className="mt-6">
              <h3 className="border-b pb-2 text-sm font-bold uppercase tracking-wide">Experience</h3>
              {document.employment.map((item, index) => {
                const employment = item as Record<string, unknown>;
                return <div key={index} className="mt-3"><p className="font-semibold">{String(employment.job_title)} — {String(employment.employer)}</p></div>;
              })}
            </section>
          )}
        </article>
        <aside className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">ATS Alignment</h2>
            {ats ? (
              <div className="mt-3">
                <p className="text-3xl font-bold text-indigo-700">{String(ats.alignment_score ?? "Unavailable")}</p>
                <p className="mt-1 text-xs text-slate-500">Internal job alignment, not an employer ATS score.</p>
                {Array.isArray(ats.missing_requirements) && ats.missing_requirements.length > 0 && (
                  <p className="mt-3 text-sm"><span className="font-semibold">Missing:</span> {ats.missing_requirements.length} requirement(s)</p>
                )}
              </div>
            ) : <p className="mt-3 text-sm text-slate-500">ATS evaluation unavailable.</p>}
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">Reviewer Findings</h2>
            {review ? (
              <pre className="mt-3 whitespace-pre-wrap text-xs text-slate-600">{JSON.stringify(review, null, 2)}</pre>
            ) : <p className="mt-3 text-sm text-slate-500">No reviewer findings available.</p>}
          </div>
        </aside>
      </div>
    </div>
  );
}
