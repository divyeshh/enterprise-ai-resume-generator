import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { login } from "../api/auth";
import { useAuth } from "../app/auth-context";
import ErrorMessage from "../components/ErrorMessage";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});

export default function LoginPage() {
  const [error, setError] = useState("");
  const submitting = useRef(false);
  const { setSession } = useAuth();
  const navigate = useNavigate();
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
  });

  const submit = async (values: z.infer<typeof schema>) => {
    if (submitting.current) return;
    submitting.current = true;
    setError("");
    try {
      const result = await login(values.email, values.password);
      await setSession(result.access_token);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      submitting.current = false;
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-slate-950">Sign in to ResumeForge AI</h1>
        <form className="mt-6 space-y-4" onSubmit={(event) => { void form.handleSubmit(submit)(event); }}>
          {error && <ErrorMessage message={error} />}
          <label className="block text-sm font-medium text-slate-700">
            Email
            <input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="email" {...form.register("email")} />
          </label>
          {form.formState.errors.email && <p className="text-xs text-red-600">{form.formState.errors.email.message}</p>}
          <label className="block text-sm font-medium text-slate-700">
            Password
            <input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="password" {...form.register("password")} />
          </label>
          {form.formState.errors.password && <p className="text-xs text-red-600">{form.formState.errors.password.message}</p>}
          <button className="focus-ring w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white hover:bg-indigo-700 disabled:opacity-50" type="submit" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <p className="mt-5 text-center text-sm text-slate-600">
          No account? <Link className="font-semibold text-indigo-700" to="/register">Register</Link>
        </p>
      </div>
    </main>
  );
}
