// Sign up route (TASK-5.6): `POST /api/v1/auth/signup` (§8.0.1).
"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { AuthShell } from "@/components/auth/AuthShell";
import { GuestOnly } from "@/components/layout/GuestOnly";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { resolvePostAuthPath } from "@/hooks/useRedirectIntent";
import { ApiError } from "@/services/apiClient";
import { userService } from "@/services/userService";

export default function SignupPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent): Promise<void> {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await userService.signup({ email, password });
      // Full reload so every provider (SessionProvider included) bootstraps
      // fresh against the now-set session cookie, same as `RequireAuth`'s
      // own redirect — landing on whichever page the visitor was headed to.
      window.location.href = resolvePostAuthPath();
    } catch (cause) {
      setIsSubmitting(false);
      setError(
        cause instanceof ApiError
          ? cause.message
          : "Unable to create your account. Please try again.",
      );
    }
  }

  return (
    <GuestOnly>
      <AuthShell
        eyebrow="Sign up"
        heading="Create your account"
        description="One account keeps your questionnaire, photo, and reports together — start when you’re ready."
      >
        <div className="flex flex-col gap-lg w-full">
          <form className="flex flex-col gap-md" onSubmit={(event) => void handleSubmit(event)}>
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              required
              placeholder="john.doe@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <PasswordInput
              label="Password"
              autoComplete="new-password"
              minLength={8}
              required
              placeholder="********"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="-mt-sm text-sm text-slate">At least 8 characters.</p>
            {error && <ErrorMessage message={error} />}
            <Button type="submit" disabled={isSubmitting} fullWidth>
              {isSubmitting ? "Creating account..." : "Sign up"}
            </Button>
          </form>
          <p className="text-slate text-sm text-center m-0">
            Already have an account?{" "}
            <Link href="/signin" className="text-bloom underline-offset-[3px] hover:text-bloom-hover">
              Sign in
            </Link>
          </p>
        </div>
      </AuthShell>
    </GuestOnly>
  );
}
