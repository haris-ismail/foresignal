import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Loader2, User, Mail, Lock, Building2 } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";

const signupSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters"),
  email: z.string().email("Please enter a valid work email"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  company_name: z.string().min(1, "Company name is required"),
  agree_tos: z.literal(true, {
    errorMap: () => ({ message: "You must agree to the Terms of Service" }),
  }),
  agree_privacy: z.literal(true, {
    errorMap: () => ({ message: "You must agree to the Privacy Policy" }),
  }),
});

type SignupFormValues = z.infer<typeof signupSchema>;

export function SignupForm() {
  const { registerMutation } = useAuth();

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<SignupFormValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      full_name: "",
      email: "",
      password: "",
      company_name: "",
      agree_tos: false as unknown as true,
      agree_privacy: false as unknown as true,
    },
  });

  const agreeTos = watch("agree_tos");
  const agreePrivacy = watch("agree_privacy");
  const bothChecked = agreeTos === true && agreePrivacy === true;

  const onSubmit = (data: SignupFormValues) => {
    registerMutation.mutate({
      display_name: data.full_name,
      email: data.email,
      password: data.password,
      company_name: data.company_name,
      tos_accepted: data.agree_tos,
      privacy_accepted: data.agree_privacy,
    });
  };

  const inputClass =
    "block w-full rounded-lg border border-[var(--border)] bg-[var(--input)] py-2.5 pl-9 pr-3 text-sm text-[var(--text-primary)] outline-none placeholder:text-[var(--text-muted)] transition-colors focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20";

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
      {/* Full Name */}
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor="full_name"
          className="text-sm font-medium text-[var(--text-primary)]"
        >
          Full name
        </label>
        <div className="relative">
          <User
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
          />
          <input
            id="full_name"
            type="text"
            autoComplete="name"
            placeholder="Jane Smith"
            className={inputClass}
            {...register("full_name")}
          />
        </div>
        {errors.full_name && (
          <p className="text-xs text-[var(--danger)]">
            {errors.full_name.message}
          </p>
        )}
      </div>

      {/* Email */}
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor="signup_email"
          className="text-sm font-medium text-[var(--text-primary)]"
        >
          Work email
        </label>
        <div className="relative">
          <Mail
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
          />
          <input
            id="signup_email"
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            className={inputClass}
            {...register("email")}
          />
        </div>
        {errors.email && (
          <p className="text-xs text-[var(--danger)]">{errors.email.message}</p>
        )}
      </div>

      {/* Password */}
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor="signup_password"
          className="text-sm font-medium text-[var(--text-primary)]"
        >
          Password
        </label>
        <div className="relative">
          <Lock
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
          />
          <input
            id="signup_password"
            type="password"
            autoComplete="new-password"
            placeholder="Min. 8 characters"
            className={inputClass}
            {...register("password")}
          />
        </div>
        {errors.password && (
          <p className="text-xs text-[var(--danger)]">
            {errors.password.message}
          </p>
        )}
      </div>

      {/* Company Name */}
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor="company_name"
          className="text-sm font-medium text-[var(--text-primary)]"
        >
          Company name
        </label>
        <div className="relative">
          <Building2
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
          />
          <input
            id="company_name"
            type="text"
            autoComplete="organization"
            placeholder="Acme Inc."
            className={inputClass}
            {...register("company_name")}
          />
        </div>
        {errors.company_name && (
          <p className="text-xs text-[var(--danger)]">
            {errors.company_name.message}
          </p>
        )}
      </div>

      {/* Checkboxes */}
      <div className="flex flex-col gap-3 pt-1">
        <label className="flex items-start gap-3 cursor-pointer">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 shrink-0 rounded border-[var(--border)] text-[var(--primary)] accent-[var(--primary)]"
            {...register("agree_tos")}
          />
          <span className="text-sm text-[var(--text-secondary)]">
            I agree to the{" "}
            <a
              href="/terms"
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-[var(--primary)] hover:underline"
            >
              Terms of Service
            </a>
          </span>
        </label>
        {errors.agree_tos && (
          <p className="text-xs text-[var(--danger)] ml-7">
            {errors.agree_tos.message}
          </p>
        )}

        <label className="flex items-start gap-3 cursor-pointer">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 shrink-0 rounded border-[var(--border)] text-[var(--primary)] accent-[var(--primary)]"
            {...register("agree_privacy")}
          />
          <span className="text-sm text-[var(--text-secondary)]">
            I agree to the{" "}
            <a
              href="/privacy"
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-[var(--primary)] hover:underline"
            >
              Privacy Policy
            </a>
          </span>
        </label>
        {errors.agree_privacy && (
          <p className="text-xs text-[var(--danger)] ml-7">
            {errors.agree_privacy.message}
          </p>
        )}
      </div>

      {/* Submit */}
      <button
        type="submit"
        disabled={!bothChecked || registerMutation.isPending}
        className="mt-1 flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:cursor-not-allowed disabled:opacity-60"
      >
        {registerMutation.isPending ? (
          <>
            <Loader2 size={16} className="animate-spin" />
            Creating account...
          </>
        ) : (
          "Create account"
        )}
      </button>
    </form>
  );
}
