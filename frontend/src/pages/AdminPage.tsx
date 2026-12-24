import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { adminApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";

export function AdminDashboard() {
  const users = useQuery({ queryKey: ["admin-users"], queryFn: adminApi.listUsers });
  const overview = useQuery({ queryKey: ["admin-overview"], queryFn: adminApi.overview });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Administrator Overview</h1>
      {users.isLoading && <p>Loading user statistics...</p>}
      {users.isError && <p role="alert">User statistics are unavailable.</p>}
      {overview.data && <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Registered users", overview.data.total_users],
          ["Approved users", overview.data.approved_users],
          ["Pending approval", overview.data.pending_users],
          ["Inactive users", overview.data.inactive_users],
          ["Generated resumes", overview.data.total_resumes],
          ["Completed", overview.data.completed_generations],
          ["Failed", overview.data.failed_generations],
          ["Needs review", overview.data.needs_review_generations],
        ].map(([label, count]) => <div key={String(label)} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-3xl font-bold">{String(count)}</p></div>)}
      </div>}
      {users.data && <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: "Users", count: users.data.length },
          { label: "Awaiting approval", count: users.data.filter((user) => !user.is_approved).length },
          { label: "Active users", count: users.data.filter((user) => user.is_active).length },
        ].map((item) => <div key={item.label} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{item.label}</p><p className="mt-2 text-3xl font-bold">{item.count}</p></div>)}
      </div>}
      <div className="flex flex-wrap gap-3">
        <Link className="rounded-lg bg-indigo-600 px-4 py-2 text-white" to="/admin">Manage users</Link>
        <Link className="rounded-lg border border-slate-300 px-4 py-2" to="/admin/activity">Generation activity</Link>
        <Link className="rounded-lg border border-slate-300 px-4 py-2" to="/admin/audit">Audit logs</Link>
        <Link className="rounded-lg border border-slate-300 px-4 py-2" to="/monitoring">View monitoring</Link>
      </div>
    </div>
  );
}

export default function AdminPage() {
  const queryClient = useQueryClient();
  const users = useQuery({ queryKey: ["admin-users"], queryFn: adminApi.listUsers });
  const approval = useMutation({
    mutationFn: ({ id, approved }: { id: string; approved: boolean }) =>
      adminApi.setApproval(id, approved),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });
  const activation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      adminApi.setActivation(id, active),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Administration</h1>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        {users.data?.map((user) => (
          <div key={user.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 last:border-0">
            <div>
              <p className="font-semibold">{user.full_name}</p>
              <p className="text-sm text-slate-500">{user.email} · {user.role}</p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={user.is_approved ? "completed" : "needs_review"} />
              <button
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium"
                onClick={() => approval.mutate({ id: user.id, approved: !user.is_approved })}
              >
                {user.is_approved ? "Revoke approval" : "Approve"}
              </button>
              <button
                className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700"
                onClick={() => {
                  if (!window.confirm(user.is_active ? "Deactivate this account?" : "Activate this account?")) return;
                  activation.mutate({ id: user.id, active: !user.is_active });
                }}
              >
                {user.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function GenerationActivityPage() {
  const [status, setStatus] = useState("");
  const activity = useQuery({
    queryKey: ["admin-generation-activity", status],
    queryFn: () => adminApi.generationActivity(status || undefined, 0, 50),
  });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Generation Activity</h1>
      <label className="text-sm">Status
        <select className="ml-2 rounded-lg border border-slate-300 p-2" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">All</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="needs_review">Needs review</option>
          <option value="running">Running</option>
        </select>
      </label>
      {activity.isLoading && <p>Loading activity...</p>}
      {activity.isError && <p role="alert">Generation activity is unavailable.</p>}
      <div className="space-y-3">
        {activity.data?.map((item) => (
          <article key={String(item.id)} className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold">{String(item.title)}</p>
                <p className="text-sm text-slate-500">{String(item.status)} · {String(item.provider ?? "N/A")} / {String(item.model ?? "N/A")}</p>
              </div>
              <p className="text-sm">{item.duration_seconds == null ? "Duration N/A" : `${String(item.duration_seconds)} s`}</p>
            </div>
            <p className="mt-2 text-sm text-slate-600">
              Logical calls: {String(item.llm_call_count)} · Provider requests: {String(item.outbound_request_count)} · Retries: {String(item.retry_count)} · Repairs: {String(item.repair_attempt_count)} · Revisions: {String(item.completed_revisions)} / {String(item.revision_count)}
            </p>
          </article>
        ))}
        {activity.data?.length === 0 && <p className="text-sm text-slate-500">No generation activity matches this filter.</p>}
      </div>
    </div>
  );
}

export function AuditLogsPage() {
  const audit = useQuery({
    queryKey: ["admin-audit-events"],
    queryFn: () => adminApi.auditEvents(undefined, undefined, 0, 100),
  });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Audit Logs</h1>
      {audit.isLoading && <p>Loading audit events...</p>}
      {audit.isError && <p role="alert">Audit events are unavailable.</p>}
      <div className="space-y-3">
        {audit.data?.map((event) => (
          <article key={String(event.id)} className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="font-semibold">{String(event.event_type)}</p>
            <p className="text-sm text-slate-500">
              Outcome: {String(event.outcome)} · Actor: {String(event.actor_id ?? "N/A")}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {event.created_at ? new Date(String(event.created_at)).toLocaleString() : "N/A"}
            </p>
          </article>
        ))}
        {audit.data?.length === 0 && <p className="text-sm text-slate-500">No audit events have been recorded.</p>}
      </div>
    </div>
  );
}

export function AccessSettingsPage() {
  const settings = useQuery({
    queryKey: ["admin-settings"],
    queryFn: adminApi.settings.get,
  });
  const [registrationMode, setRegistrationMode] = useState("manual_approval");
  const [publicRegistration, setPublicRegistration] = useState(true);
  const [dailyOperations, setDailyOperations] = useState(5);
  const [perUserConcurrent, setPerUserConcurrent] = useState(1);
  const [applicationConcurrent, setApplicationConcurrent] = useState(3);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");


  const save = async () => {
    setError("");
    setMessage("");
    try {
      await adminApi.settings.update({
        access_policy: {
          registration_mode: registrationMode,
          public_registration: publicRegistration,
        },
        ai_limits: {
          daily_operations: dailyOperations,
          per_user_concurrent: perUserConcurrent,
          application_concurrent: applicationConcurrent,
        },
      });
      await settings.refetch();
      setMessage("Registration and AI usage settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings.");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Registration &amp; AI Limits</h1>
      {settings.isLoading && <p>Loading settings...</p>}
      {settings.isError && <p role="alert">Settings could not be loaded.</p>}
      {message && <p role="status" className="text-sm text-emerald-700">{message}</p>}
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">Registration policy</h2>
          <label className="mt-4 block text-sm">Approval mode
            <select className="mt-1 w-full rounded-lg border border-slate-300 p-2" value={registrationMode} onChange={(event) => setRegistrationMode(event.target.value)}>
              <option value="manual_approval">Manual administrator approval</option>
              <option value="invitation_only">Invitation-only registration</option>
            </select>
          </label>
          <label className="mt-4 flex items-center gap-2 text-sm">
            <input type="checkbox" checked={publicRegistration} onChange={(event) => setPublicRegistration(event.target.checked)} />
            Allow public registration
          </label>
          <p className="mt-3 text-sm text-slate-500">Email verification cannot be enabled until an email delivery provider is configured.</p>
        </section>
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold">AI operation limits</h2>
          <label className="mt-4 block text-sm">Operations per user per day
            <input className="mt-1 w-full rounded-lg border border-slate-300 p-2" type="number" min={1} max={100} value={dailyOperations} onChange={(event) => setDailyOperations(Number(event.target.value))} />
          </label>
          <label className="mt-4 block text-sm">Concurrent operations per user
            <input className="mt-1 w-full rounded-lg border border-slate-300 p-2" type="number" min={1} max={10} value={perUserConcurrent} onChange={(event) => setPerUserConcurrent(Number(event.target.value))} />
          </label>
          <label className="mt-4 block text-sm">Application-wide concurrent operations
            <input className="mt-1 w-full rounded-lg border border-slate-300 p-2" type="number" min={1} max={50} value={applicationConcurrent} onChange={(event) => setApplicationConcurrent(Number(event.target.value))} />
          </label>
        </section>
      </div>
      <button className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" onClick={save}>Save settings</button>
    </div>
  );
}
