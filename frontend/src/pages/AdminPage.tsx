import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { adminApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";

export function AdminDashboard() {
  const users = useQuery({ queryKey: ["admin-users"], queryFn: adminApi.listUsers });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Administration Dashboard</h1>
      {users.isLoading && <p>Loading user statistics...</p>}
      {users.isError && <p role="alert">User statistics are unavailable.</p>}
      {users.data && <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: "Users", count: users.data.length },
          { label: "Awaiting approval", count: users.data.filter((user) => !user.is_approved).length },
          { label: "Active users", count: users.data.filter((user) => user.is_active).length },
        ].map((item) => <div key={item.label} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{item.label}</p><p className="mt-2 text-3xl font-bold">{item.count}</p></div>)}
      </div>}
      <div className="flex flex-wrap gap-3">
        <Link className="rounded-lg bg-indigo-600 px-4 py-2 text-white" to="/admin">Manage users</Link>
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
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
