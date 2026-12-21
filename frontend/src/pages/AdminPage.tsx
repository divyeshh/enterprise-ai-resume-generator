import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { adminApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";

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
