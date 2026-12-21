import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { BriefcaseBusiness, FileText, Users, WandSparkles } from "lucide-react";

import { profilesApi, jobsApi, resumesApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";

export default function DashboardPage() {
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: () => profilesApi.list(0, 100) });
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => jobsApi.list(0, 100) });
  const resumes = useQuery({ queryKey: ["resumes"], queryFn: () => resumesApi.list(0, 100) });

  const list = resumes.data ?? [];
  const counts = {
    completed: list.filter((item) => item.generation_status === "completed").length,
    review: list.filter((item) => item.generation_status === "needs_review").length,
    active: list.filter((item) => item.generation_status === "pending" || item.generation_status === "running").length,
  };
  const cards = [
    { label: "Candidate Profiles", value: profiles.data?.length ?? 0, icon: Users, to: "/profiles" },
    { label: "Saved Jobs", value: jobs.data?.length ?? 0, icon: BriefcaseBusiness, to: "/jobs" },
    { label: "Completed Resumes", value: counts.completed, icon: FileText, to: "/resumes" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-indigo-700">Overview</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-950">Dashboard</h1>
        </div>
        <Link className="focus-ring inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white" to="/generate">
          <WandSparkles size={17} /> Generate Resume
        </Link>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {cards.map(({ label, value, icon: Icon, to }) => (
          <Link key={label} to={to} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm hover:border-indigo-200">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-slate-500">{label}</p>
              <Icon size={18} className="text-indigo-600" />
            </div>
            <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
          </Link>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Generation status</h2>
          <div className="mt-4 grid grid-cols-3 gap-3 text-center">
            <div><p className="text-2xl font-bold">{counts.active}</p><p className="text-xs text-slate-500">Active</p></div>
            <div><p className="text-2xl font-bold">{counts.review}</p><p className="text-xs text-slate-500">Needs review</p></div>
            <div><p className="text-2xl font-bold">{counts.completed}</p><p className="text-xs text-slate-500">Completed</p></div>
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Recent resumes</h2>
          <div className="mt-3 space-y-2">
            {list.slice(0, 5).map((resume) => (
              <Link key={resume.id} to={`/resumes/${resume.id}`} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                <span className="truncate pr-3 font-medium">{resume.title}</span>
                <StatusBadge status={resume.generation_status} />
              </Link>
            ))}
            {list.length === 0 && <p className="text-sm text-slate-500">No resumes generated yet.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}
