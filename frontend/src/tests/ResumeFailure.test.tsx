import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import { resumesApi } from "../api/resources";
import ResumeDetailPage from "../pages/ResumeDetailPage";

vi.mock("../api/resources", () => ({ resumesApi: { get: vi.fn() } }));

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

test("shows the safe failure message without inventing a resume preview", async () => {
  vi.mocked(resumesApi.get).mockResolvedValueOnce({
    id: "synthetic-id",
    candidate_profile_id: "synthetic-profile",
    job_description_id: "synthetic-job",
    title: "Synthetic resume",
    generation_status: "failed",
    resume_json: null,
    ats_evaluation: null,
    review_results: null,
    failure_info: { message: "Profile analysis could not be completed." },
    current_stage: "failed",
    execution_metadata: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/resumes/synthetic-id"]}>
        <Routes><Route path="/resumes/:resumeId" element={<ResumeDetailPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Profile analysis could not be completed.",
  );
  expect(screen.getByText("No resume draft is available.")).toBeInTheDocument();
  expect(screen.queryByText("Synthetic Candidate")).not.toBeInTheDocument();
});

test("renders stored resume sections and blocks export for factual issues", async () => {
  vi.mocked(resumesApi.get).mockResolvedValueOnce({
    id: "synthetic-id",
    candidate_profile_id: "synthetic-profile",
    job_description_id: "synthetic-job",
    title: "Synthetic resume",
    generation_status: "needs_review",
    resume_json: {
      contact: { full_name: "Synthetic Candidate", email: "synthetic@example.com" },
      target_role: "Engineer",
      professional_summary: "Synthetic engineer.",
      technical_skills: [{ category: "Languages", skills: ["Python", "SQL"] }],
      employment: [{
        job_title: "Engineer", employer: "Synthetic Company",
        responsibilities: ["Built an API."], achievements: ["Improved testing."],
      }],
      projects: [{ name: "Synthetic Project", description: "Built a service." }],
      education: [{ institution: "Synthetic University", degree: "BS" }],
      certifications: [{ name: "Synthetic Certificate", issuer: "Synthetic Issuer" }],
    },
    ats_evaluation: {
      assessment_version: "consistency-v1",
      alignment_score: 35,
      required_coverage: { matched: 1, total: 2 },
      preferred_coverage: { matched: 0, total: 0 },
      requirements: [
        { identifier: "python", requirement: "Python", priority: "required", status: "matched", evidence: ["Candidate technical skill: Python"], explanation: "Matched." },
        { identifier: "sql", requirement: "SQL", priority: "required", status: "matched", evidence: ["Candidate technical skill: SQL"], explanation: "Matched." },
        { identifier: "kubernetes", requirement: "Kubernetes", priority: "required", status: "missing", evidence: [], explanation: "No explicit match." },
      ],
      matched_requirements: [{ requirement: "Python" }],
      missing_requirements: [{ requirement: "Kubernetes" }],
    },
    review_results: {
      approved: false,
      quality_assessment: "needs_revision",
      factual_issues: [{ severity: "blocking", message: "Remove unsupported certification." }],
      revision_instructions: ["Remove the certification."],
    },
    failure_info: null,
    current_stage: "needs_review",
    execution_metadata: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/resumes/synthetic-id"]}>
        <Routes><Route path="/resumes/:resumeId" element={<ResumeDetailPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(await screen.findByText("Built an API.")).toBeInTheDocument();
  expect(screen.getByText("Python, SQL")).toBeInTheDocument();
  expect(screen.getByText("Synthetic Project")).toBeInTheDocument();
  expect(screen.getByText(/Synthetic University/)).toBeInTheDocument();
  expect(screen.getByText(/Synthetic Certificate/)).toBeInTheDocument();
  expect(screen.getByText("Kubernetes (required)")).toBeInTheDocument();
  expect(screen.getAllByText("SQL (required)")).toHaveLength(1);
  expect(screen.getByText("Candidate technical skill: SQL")).toBeInTheDocument();
  expect(screen.getByText(/Remove unsupported certification/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Download PDF/ })).toBeDisabled();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
});

test("renders the three evidence-v2 score categories", async () => {
  vi.mocked(resumesApi.get).mockResolvedValueOnce({
    id: "synthetic-id",
    candidate_profile_id: "synthetic-profile",
    job_description_id: "synthetic-job",
    title: "Synthetic resume",
    generation_status: "completed",
    resume_json: {
      contact: { full_name: "Synthetic Candidate", email: "synthetic@example.com" },
      target_role: "Engineer",
      technical_skills: [],
      employment: [],
      projects: [],
      education: [],
      certifications: [],
    },
    ats_evaluation: {
      assessment_version: "evidence-v2",
      candidate_suitability_score: 82,
      resume_optimization_score: 88,
      resume_quality_score: 95,
      alignment_score: 82,
      score_categories: {
        professional_experience: { coverage: 90, contribution: 22.5 },
        resume_optimization: { coverage: 88 },
        resume_quality: { coverage: 95 },
      },
      requirements: [
        {
          identifier: "python",
          requirement: "Python",
          priority: "required",
          status: "matched",
          evidence: ["Candidate technical skill: Python"],
          explanation: "Matched.",
        },
      ],
    },
    review_results: {
      approved: true,
      quality_assessment: "good",
      factual_issues: [],
    },
    failure_info: null,
    current_stage: "completed",
    execution_metadata: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/resumes/synthetic-id"]}>
        <Routes><Route path="/resumes/:resumeId" element={<ResumeDetailPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(await screen.findByText("82")).toBeInTheDocument();
  expect(screen.getByText("88")).toBeInTheDocument();
  expect(screen.getByText("95")).toBeInTheDocument();
  expect(screen.getByText(/professional experience/i)).toBeInTheDocument();
});
