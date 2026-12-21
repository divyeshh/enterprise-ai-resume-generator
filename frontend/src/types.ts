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
