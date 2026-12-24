import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryRouter, Link, RouterProvider } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { jobsApi, profilesApi } from "../api/resources";
import { AuthContext } from "../app/auth-context";
import AppLayout from "../layout/AppLayout";
import JobsPage from "../pages/JobsPage";
import ProfilesPage from "../pages/ProfilesPage";
import type { Job, Profile } from "../types";

vi.mock("../api/resources", () => ({
  profilesApi: { list: vi.fn(), master: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn(), importResume: vi.fn() },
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
  is_master: true,
  is_archived: false,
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
  const router = createMemoryRouter([
    { path: "/", element: <><Link to="/other">Leave page</Link>{page}</> },
    { path: "/other", element: <p>Other page</p> },
  ]);
  return render(<QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider>);
}

beforeEach(() => {
  vi.mocked(profilesApi.list).mockResolvedValue([profile]);
  vi.mocked(profilesApi.master).mockRejectedValue(new Error("Master profile not found"));
  vi.mocked(jobsApi.list).mockResolvedValue([job]);
  vi.mocked(profilesApi.update).mockResolvedValue(profile);
  vi.mocked(profilesApi.create).mockResolvedValue(profile);
  vi.mocked(profilesApi.importResume).mockResolvedValue({
    title: "Imported Resume",
    source_format: "pdf",
    profile: {
      contact: { full_name: "Synthetic Candidate", email: "synthetic@example.com", links: [] },
      professional_summary: "Synthetic software engineer.",
      technical_skills: { Technical: ["Python", "SQL"] },
      employment: [{ employer: "Synthetic Company", job_title: "Engineer", start_date: "2020-01-01", end_date: null, is_current: true, responsibilities: ["Built services"], achievements: [], technologies: ["Python"] }],
      education: [],
      projects: [],
      certifications: [],
      achievements: [],
      languages: [],
      career_preferences: { target_role: "AI Engineer", preferred_locations: [], employment_types: [], work_preferences: [] },
    },
    warnings: ["Review extracted employment dates."],
    unclassified_text: "Synthetic Candidate",
    review_required: true,
    persisted: false,
  });
  vi.mocked(jobsApi.update).mockResolvedValue(job);
});

test("uploads a resume and populates the structured review form", async () => {
  vi.spyOn(window, "confirm").mockReturnValue(true);
  const user = userEvent.setup();
  const { container } = renderPage(<ProfilesPage />);
  await user.click(screen.getByRole("button", { name: "Upload resume" }));
  const input = container.querySelector('input[type="file"]');
  expect(input).not.toBeNull();
  await user.upload(input as HTMLInputElement, new File(["synthetic"], "resume.pdf", { type: "application/pdf" }));
  expect(await screen.findByText("Resume extracted. Review every field before saving.")).toBeInTheDocument();
  expect(screen.getByLabelText("Contact Full name *")).toHaveValue("Synthetic Candidate");
  expect(screen.getByLabelText("Career Target role *")).toHaveValue("AI Engineer");
  expect(screen.getByText("Review extracted employment dates.")).toBeInTheDocument();
  expect(screen.getByText("Unclassified text")).toBeInTheDocument();
  await user.clear(screen.getByLabelText("Contact Full name *"));
  await user.type(screen.getByLabelText("Contact Full name *"), "Corrected Candidate");
  await user.click(screen.getByRole("button", { name: "Create Profile" }));
  await waitFor(() => expect(profilesApi.create).toHaveBeenCalledWith(expect.objectContaining({
    title: "Imported Resume",
    profile: expect.objectContaining({
      contact: expect.objectContaining({ full_name: "Corrected Candidate" }),
    }),
  })));
});

test("creates a profile using structured fields and employment details", async () => {
  const user = userEvent.setup();
  renderPage(<ProfilesPage />);
  expect(screen.queryByLabelText("Profile JSON")).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Profile name *"), { target: { value: "My profile" } });
  fireEvent.change(screen.getByLabelText("Contact Full name *"), { target: { value: "Synthetic Candidate" } });
  fireEvent.change(screen.getByLabelText("Contact Email *"), { target: { value: "candidate@example.com" } });
  fireEvent.change(screen.getByLabelText("Career Target role *"), { target: { value: "Engineer" } });
  await user.click(screen.getByRole("button", { name: "Add employment" }));
  fireEvent.change(screen.getByLabelText("Employment 1 Company *"), { target: { value: "Example Company" } });
  fireEvent.change(screen.getByLabelText("Employment 1 Job title *"), { target: { value: "Engineer" } });
  fireEvent.change(screen.getByLabelText("Employment 1 Start date *"), { target: { value: "2020-01-01" } });
  await user.click(screen.getByLabelText("Employment 1 Currently working here"));
  await user.click(screen.getByRole("button", { name: "Add employment 1 responsibilities" }));
  fireEvent.change(screen.getByLabelText("Employment 1 Responsibilities 1"), { target: { value: "Built software" } });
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

test("keeps unsaved profile edits when in-app navigation is declined", async () => {
  const user = userEvent.setup();
  vi.spyOn(window, "confirm").mockReturnValue(false);
  renderPage(<ProfilesPage />);
  await user.type(screen.getByLabelText("Profile name *"), "Unsaved");
  await user.click(screen.getByRole("link", { name: "Leave page" }));
  expect(window.confirm).toHaveBeenCalledWith("Discard unsaved profile changes?");
  expect(screen.getByLabelText("Profile name *")).toHaveValue("Unsaved");
  expect(screen.queryByText("Other page")).not.toBeInTheDocument();
});

test("does not penalize a profile for absent optional sections", async () => {
  vi.mocked(profilesApi.list).mockResolvedValue([{
    ...profile,
    profile: {
      ...profile.profile,
      professional_summary: "Synthetic engineer.",
      employment: [],
      education: [],
      projects: [],
      certifications: [],
    },
  }]);
  renderPage(<ProfilesPage />);
  expect(await screen.findByText("Profile completeness: 100% (guidance only)")).toBeInTheDocument();
});

test("declining navigation to logout preserves the session and draft", async () => {
  const user = userEvent.setup();
  vi.spyOn(window, "confirm").mockReturnValue(false);
  const logout = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter([
    { path: "/", element: <AppLayout />, children: [{ path: "profiles", element: <ProfilesPage /> }] },
    { path: "/logout", element: <p>Signing out</p> },
  ], { initialEntries: ["/profiles"] });
  render(<QueryClientProvider client={client}><AuthContext.Provider value={{
    user: { id: "synthetic", full_name: "Synthetic User", email: "synthetic@example.com", role: "user", is_active: true, is_approved: true, created_at: "", updated_at: "" },
    loading: false, logout, setSession: vi.fn(),
  }}><RouterProvider router={router} /></AuthContext.Provider></QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Profile name *"), { target: { value: "Unsaved" } });
  await user.click(screen.getByRole("button", { name: "Logout" }));
  expect(logout).not.toHaveBeenCalled();
  expect(screen.getByLabelText("Profile name *")).toHaveValue("Unsaved");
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
