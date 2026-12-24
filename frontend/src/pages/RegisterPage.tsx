import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { register as registerUser, registrationPolicy } from "../api/auth";
import ErrorMessage from "../components/ErrorMessage";

const schema = z.object({
  fullName: z.string().min(2, "Full name is required").max(200, "Use at most 200 characters")
    .refine((value) => value.trim().length > 0, "Full name is required"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(12, "Use at least 12 characters").max(128, "Use at most 128 characters")
    .refine(
      (value) => /[A-Z]/.test(value) && /[a-z]/.test(value) &&
        /\d/.test(value) && /[^A-Za-z0-9]/.test(value),
      "Use an uppercase letter, a lowercase letter, a number, and a special character",
    ),
});

export default function RegisterPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [policy, setPolicy] = useState<Record<string, boolean | string> | null>(null);
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  useEffect(() => {
    void registrationPolicy().then(setPolicy).catch(() => setPolicy(null));
  }, []);

  const submit = async (values: z.infer<typeof schema>) => {
    setError("");
    setMessage("");
    try {
      await registerUser(values.fullName, values.email, values.password);
      setMessage("Registration received. An administrator must approve your account before login.");
      form.reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-slate-950">Create account</h1>
        {policy?.public_registration === false && <div role="alert" className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">Public registration is disabled. Contact an administrator for access.</div>}
        {policy?.registration_mode === "invitation_only" && <div role="status" className="mt-4 rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">Invitation-only registration is currently enabled.</div>}
        {message && <div role="status" className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">{message}</div>}
        <form className="mt-6 space-y-4" noValidate onSubmit={form.handleSubmit(submit)}>
          {error && <ErrorMessage message={error} />}
          <label className="block text-sm font-medium">Full name<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" aria-invalid={!!form.formState.errors.fullName} aria-describedby={form.formState.errors.fullName ? "full-name-error" : undefined} {...form.register("fullName")} /></label>
          {form.formState.errors.fullName && <p id="full-name-error" role="alert" className="text-xs text-red-600">{form.formState.errors.fullName.message}</p>}
          <label className="block text-sm font-medium">Email<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="email" aria-invalid={!!form.formState.errors.email} aria-describedby={form.formState.errors.email ? "email-error" : undefined} {...form.register("email")} /></label>
          {form.formState.errors.email && <p id="email-error" role="alert" className="text-xs text-red-600">{form.formState.errors.email.message}</p>}
          <label className="block text-sm font-medium">Password<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="password" aria-invalid={!!form.formState.errors.password} aria-describedby={form.formState.errors.password ? "password-error" : undefined} {...form.register("password")} /></label>
          {form.formState.errors.password && <p id="password-error" role="alert" className="text-xs text-red-600">{form.formState.errors.password.message}</p>}
          <button className="focus-ring w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white" type="submit" disabled={policy?.public_registration === false}>Register</button>
        </form>
        <p className="mt-5 text-center text-sm">Already registered? <Link className="font-semibold text-indigo-700" to="/login">Sign in</Link></p>
      </div>
    </main>
  );
}
