import { useQuery } from "@tanstack/react-query";

import { healthApi } from "../api/resources";
import StatusBadge from "../components/StatusBadge";

export default function HealthPage() {
  const general = useQuery({ queryKey: ["health-general"], queryFn: healthApi.general });
  const llm = useQuery({ queryKey: ["health-llm"], queryFn: healthApi.llm });
  const rag = useQuery({ queryKey: ["health-rag"], queryFn: healthApi.rag });
  const mcp = useQuery({ queryKey: ["health-mcp"], queryFn: healthApi.mcp });

  const cards = [
    { title: "Application", data: general.data, status: general.data?.status ?? "loading" },
    { title: "Ollama / LLM", data: llm.data, status: llm.data?.ready ? "completed" : "failed" },
    { title: "RAG", data: rag.data, status: rag.data?.ready ? "completed" : "failed" },
    { title: "MCP", data: mcp.data, status: mcp.data?.ready ? "completed" : "failed" },
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">System Health</h1>
      <div className="grid gap-4 md:grid-cols-2">
        {cards.map((card) => (
          <div key={card.title} className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{card.title}</h2>
              <StatusBadge status={String(card.status)} />
            </div>
            {card.data ? (
              <dl className="mt-4 space-y-2 text-sm">
                {Object.entries(card.data).map(([key, value]) => (
                  <div key={key} className="flex justify-between gap-4 border-t border-slate-100 pt-2">
                    <dt className="text-slate-500">{key}</dt>
                    <dd className="text-right font-medium">{typeof value === "object" ? JSON.stringify(value) : String(value)}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-4 text-sm text-slate-500">Unavailable or loading.</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
