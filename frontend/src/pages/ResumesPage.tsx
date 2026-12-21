import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { resumesApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";
import EmptyState from "../components/EmptyState";

export default function ResumesPage() {
  const resumes = useQuery({ queryKey: ["resumes"], queryFn: () => resumesApi.list(0, 100) });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Resume History</h1>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        {resumes.data?.map((resume) => (
          <Link key={resume.id} to={`/resumes/${resume.id}`} className="flex items-center justify-between border-b border-slate-100 px-5 py-4 last:border-0">
            <div>
              <p className="font-semibold">{resume.title}</p>
              <p className="mt-1 text-xs text-slate-500">{new Date(resume.created_at).toLocaleString()}</p>
            </div>
            <StatusBadge status={resume.generation_status} />
          </Link>
        ))}
      </div>
      {resumes.data?.length === 0 && <EmptyState title="No resume history" description="Generate a resume to see it here." />}
    </div>
  );
}
