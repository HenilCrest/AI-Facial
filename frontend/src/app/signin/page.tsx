// Sign in route (TASK-5.6): `POST /api/v1/auth/signin` (§8.0.2).
"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthShell } from "@/components/auth/AuthShell";
import { GuestOnly } from "@/components/layout/GuestOnly";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { resolvePostAuthPath } from "@/hooks/useRedirectIntent";
import { useSession } from "@/hooks/useSession";
import { ApiError } from "@/services/apiClient";
import { userService } from "@/services/userService";

export default function SigninPage() {
  const router = useRouter();
  const { setUser } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent): Promise<void> {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const signedIn = await userService.signin({ email, password });
      setUser(signedIn);
      router.replace(resolvePostAuthPath());
    } catch (cause) {
      setIsSubmitting(false);
      setError(cause instanceof ApiError ? cause.message : "Unable to sign in. Please try again.");
    }
  }

  return (
    <GuestOnly>
      <AuthShell
        eyebrow="Sign in"
        heading="Welcome back"
        description="Sign in to continue your analysis or open reports you’ve already unlocked."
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
              autoComplete="current-password"
              required
              placeholder="********"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            {error && <ErrorMessage message={error} />}
            <Button type="submit" disabled={isSubmitting} fullWidth>
              {isSubmitting ? "Signing in..." : "Sign in"}
            </Button>
          </form>
          <p className="text-slate text-sm text-center m-0">
            Don&apos;t have an account?{" "}
            <Link href="/signup" className="text-bloom underline-offset-[3px] hover:text-bloom-hover">
              Sign up
            </Link>
          </p>
        </div>
      </AuthShell>
    </GuestOnly>
  );
}
