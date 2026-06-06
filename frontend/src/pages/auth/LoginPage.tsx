import { Link } from "react-router-dom";
import { LoginForm } from "@/components/auth/LoginForm";
import { GoogleOAuthButton } from "@/components/auth/GoogleOAuthButton";
import { ROUTES } from "@/lib/constants";
import { DEMO_CREDENTIALS } from "@/lib/demoData";

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg)] px-4 py-8 sm:px-6 lg:px-8">
      <div className="w-full max-w-sm sm:max-w-md">
        {/* Logo */}
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--primary)] text-lg font-bold text-white shadow-lg">
            S
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Welcome back
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Sign in to your Foresignal account
          </p>
        </div>

        {/* Card */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-sm sm:p-6">
          {/* Google OAuth */}
          <GoogleOAuthButton />

          {/* Divider */}
          <div className="my-5 flex items-center gap-3">
            <div className="h-px flex-1 bg-[var(--border)]" />
            <span className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">
              or
            </span>
            <div className="h-px flex-1 bg-[var(--border)]" />
          </div>

          {/* Form */}
          <LoginForm />

          <div className="mt-5 rounded-lg border border-[var(--primary)]/25 bg-[var(--primary)]/10 px-4 py-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-[var(--primary)]">
              Demo Workspace
            </p>
            <p className="mt-1 text-sm text-[var(--text-primary)]">
              {DEMO_CREDENTIALS.company} on the {DEMO_CREDENTIALS.plan} plan
            </p>
            <p className="mt-2 text-xs text-[var(--text-secondary)]">
              {DEMO_CREDENTIALS.email} / {DEMO_CREDENTIALS.password}
            </p>
          </div>
        </div>

        {/* Footer link */}
        <p className="mt-6 text-center text-sm text-[var(--text-secondary)]">
          Don&apos;t have an account?{" "}
          <Link
            to={ROUTES.signup}
            className="font-semibold text-[var(--primary)] hover:underline"
          >
            Sign up
          </Link>
        </p>
      </div>
    </div>
  );
}
