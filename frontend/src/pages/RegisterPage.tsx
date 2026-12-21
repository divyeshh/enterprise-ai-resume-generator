import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { register as registerUser } from "../api/auth";
import ErrorMessage from "../components/ErrorMessage";

const schema = z.object({
  fullName: z.string().min(2, "Full name is required"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(12, "Use at least 12 characters"),
});

export default function RegisterPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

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
        {message && <div role="status" className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">{message}</div>}
        <form className="mt-6 space-y-4" onSubmit={form.handleSubmit(submit)}>
          {error && <ErrorMessage message={error} />}
          <label className="block text-sm font-medium">Full name<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" {...form.register("fullName")} /></label>
          <label className="block text-sm font-medium">Email<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="email" {...form.register("email")} /></label>
          <label className="block text-sm font-medium">Password<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5" type="password" {...form.register("password")} /></label>
          <button className="focus-ring w-full rounded-lg bg-indigo-600 px-4 py-2.5 font-semibold text-white" type="submit">Register</button>
        </form>
        <p className="mt-5 text-center text-sm">Already registered? <Link className="font-semibold text-indigo-700" to="/login">Sign in</Link></p>
      </div>
    </main>
  );
}
