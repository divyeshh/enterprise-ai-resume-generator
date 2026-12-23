import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { jobsApi, profilesApi } from "../api/resources";
import JobsPage from "../pages/JobsPage";
import ProfilesPage from "../pages/ProfilesPage";
import type { Job, Profile } from "../types";

vi.mock("../api/resources", () => ({
  profilesApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn() },
  jobsApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn() },
}));

const profile: Profile = {
  id: "profile-1",
  title: "Synthetic profile",
  profile: {
    contact: { full_name: "Synthetic Candidate", email: "candidate@example.com" },
    employment: [{ employer: "Synthetic Company", job_title: "Engineer", start_date: "2020-01-01", end_date: "2022-01-01", is_current: false, responsibilities: ["Built services"], achievements: [], technologies: [] }],
    education: [],
    technical_skills: { Languages: ["Python"] },
    projects: [],
    certifications: [],
    career_preferences: { target_role: "Engineer", preferred_locations: [], employment_types: [], work_preferences: [] },
  },
  created_at: "2026-01-01",
  updated_at: "2026-01-01",
};
const job: Job = {
  id: "job-1",
  title: "Synthetic engineer",
  company: "Synthetic Company",
  location: "Remote",
  raw_description: "Develop synthetic software services.",
  employment_type: "full_time",
  seniority_level: "senior",
  source_url: null,
  created_at: "2026-01-01",
  updated_at: "2026-01-01",
};

function renderPage(page: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{page}</QueryClientProvider>);
}

beforeEach(() => {
  vi.mocked(profilesApi.list).mockResolvedValue([profile]);
  vi.mocked(jobsApi.list).mockResolvedValue([job]);
  vi.mocked(profilesApi.update).mockResolvedValue(profile);
  vi.mocked(profilesApi.create).mockResolvedValue(profile);
  vi.mocked(jobsApi.update).mockResolvedValue(job);
});

test("creates a profile using structured fields and employment details", async () => {
  const user = userEvent.setup();
  renderPage(<ProfilesPage />);
  expect(screen.queryByLabelText("Profile JSON")).not.toBeInTheDocument();
  await user.type(screen.getByLabelText("Profile name *"), "My profile");
  await user.type(screen.getByLabelText("Contact Full name *"), "Synthetic Candidate");
  await user.type(screen.getByLabelText("Contact Email *"), "candidate@example.com");
  await user.type(screen.getByLabelText("Career Target role *"), "Engineer");
  await user.click(screen.getByRole("button", { name: "Add employment" }));
  await user.type(screen.getByLabelText("Employment 1 Company *"), "Example Company");
  await user.type(screen.getByLabelText("Employment 1 Job title *"), "Engineer");
  await user.type(screen.getByLabelText("Employment 1 Start date *"), "2020-01-01");
  await user.click(screen.getByLabelText("Employment 1 Currently working here"));
  await user.click(screen.getByRole("button", { name: "Add employment 1 responsibilities" }));
  await user.type(screen.getByLabelText("Employment 1 Responsibilities 1"), "Built software");
  await user.click(screen.getByRole("button", { name: "Create Profile" }));
  await waitFor(() => expect(profilesApi.create).toHaveBeenCalledWith(expect.objectContaining({
    title: "My profile",
    profile: expect.objectContaining({
      employment: [expect.objectContaining({
        employer: "Example Company", start_date: "2020-01-01", end_date: null,
        is_current: true, responsibilities: ["Built software"],
      })],
    }),
  })));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.resetAllMocks();
});

test("edits a profile without losing its other sections", async () => {
  const user = userEvent.setup();
  renderPage(<ProfilesPage />);
  await user.click(await screen.findByRole("button", { name: "Edit Synthetic profile" }));
  const editor = screen.getByLabelText("Contact Full name *");
  await user.clear(editor);
  await user.type(editor, "Updated Candidate");
  await user.click(screen.getByRole("button", { name: "Save Changes" }));
  await waitFor(() => expect(profilesApi.update).toHaveBeenCalledWith("profile-1", {
    title: profile.title,
    profile: { ...profile.profile, contact: { ...profile.profile.contact as object, full_name: "Updated Candidate" } },
  }));
  expect(await screen.findByRole("status")).toHaveTextContent("Profile updated successfully");
});

test("validates required fields and warns before discarding edits", async () => {
  const user = userEvent.setup();
  vi.spyOn(window, "confirm").mockReturnValue(true);
  renderPage(<ProfilesPage />);
  await user.click(await screen.findByRole("button", { name: "Edit Synthetic profile" }));
  const editor = screen.getByLabelText("Contact Full name *");
  await user.clear(editor);
  await user.click(screen.getByRole("button", { name: "Save Changes" }));
  expect(editor).toBeInvalid();
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(window.confirm).toHaveBeenCalledWith("Discard unsaved profile changes?");
  expect(profilesApi.update).not.toHaveBeenCalled();
  expect(screen.getByRole("heading", { name: "Create profile" })).toBeInTheDocument();
});

test("edits job fields and preserves other supported values", async () => {
  const user = userEvent.setup();
  renderPage(<JobsPage />);
  await user.click(await screen.findByRole("button", { name: "Edit Synthetic engineer" }));
  await user.clear(screen.getByLabelText("Company"));
  await user.type(screen.getByLabelText("Company"), "Edited Company");
  await user.click(screen.getByRole("button", { name: "Save Changes" }));
  await waitFor(() => expect(jobsApi.update).toHaveBeenCalledWith("job-1", {
    title: job.title,
    company: "Edited Company",
    location: job.location,
    raw_description: job.raw_description,
    employment_type: job.employment_type,
    seniority_level: job.seniority_level,
    source_url: null,
  }));
  expect(await screen.findByRole("status")).toHaveTextContent("Job updated successfully");
});

test("validates job edits and cancels without saving", async () => {
  const user = userEvent.setup();
  renderPage(<JobsPage />);
  await user.click(await screen.findByRole("button", { name: "Edit Synthetic engineer" }));
  await user.clear(screen.getByLabelText("Job title"));
  await user.click(screen.getByRole("button", { name: "Save Changes" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Job title must contain");
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(jobsApi.update).not.toHaveBeenCalled();
  expect(screen.getByRole("heading", { name: "Create job" })).toBeInTheDocument();
});
