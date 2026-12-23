export type User = {
  id: string;
  full_name: string;
  email: string;
  role: "user" | "admin";
  is_active: boolean;
  is_approved: boolean;
  created_at: string;
  updated_at: string;
};

export type Profile = {
  id: string;
  title: string;
  profile: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  is_master?: boolean;
  is_archived?: boolean;
};

export type Job = {
  id: string;
  title: string;
  company: string | null;
  location: string | null;
  raw_description: string;
  employment_type: string | null;
  seniority_level: string | null;
  source_url: string | null;
  created_at: string;
  updated_at: string;
};

export type Resume = {
  id: string;
  candidate_profile_id: string;
  job_description_id: string;
  title: string;
  template_id?: string;
  generation_status: "pending" | "running" | "completed" | "needs_review" | "failed";
  resume_json: Record<string, unknown> | null;
  ats_evaluation: Record<string, unknown> | null;
  review_results: Record<string, unknown> | null;
  failure_info: Record<string, unknown> | null;
  current_stage: string | null;
  execution_metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
};

export type ResumeVersion = {
  id: string;
  resume_id: string;
  change_type: string;
  resume_json: Record<string, unknown>;
  ats_evaluation: Record<string, unknown> | null;
  review_results: Record<string, unknown> | null;
  template_id: string;
  created_at: string;
};

export type MonitoringRange = "5m" | "1h" | "6h" | "24h";

export type MonitoringResponse = {
  services: {
    database_ready: boolean;
    provider: string;
    model: string;
    rag_enabled: boolean;
    rag_ready: boolean;
    rag_documents: number;
    rag_chunks: number;
  };
  prometheus: {
    status: "available" | "partial" | "unavailable";
    range: MonitoringRange;
    observed_at: string;
    metrics: Record<string, number | null>;
    series: Record<string, { timestamp: number; value: number }[]>;
    alerts: {
      name: string;
      severity: "critical" | "warning" | "info" | "unknown";
      state: "firing" | "pending";
      active_at: string | null;
    }[];
    alerts_available: boolean;
    unavailable_queries: string[];
  };
};
