import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import AuthShell from "../../components/auth/AuthShell";
import { registrationSchema, type RegistrationFields } from "../../schemas/authSchemas";
import { getApiErrorMessage } from "../../utils/apiError";

function Register() {
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<RegistrationFields>({
    resolver: zodResolver(registrationSchema),
    defaultValues: { name: "", email: "", password: "", confirmPassword: "" },
  });

  const onSubmit = handleSubmit(async ({ name, email, password }) => {
    setServerError(null);
    try {
      await signUp({ name, email, password });
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setServerError(getApiErrorMessage(error, "We could not create your account. Please try again."));
    }
  });

  return (
    <AuthShell title="Create your account" description="Start keeping your business expenses organized.">
      <form className="space-y-4" onSubmit={onSubmit} noValidate>
        {serverError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{serverError}</div>}
        <div>
          <label htmlFor="register-name" className="mb-1.5 block text-sm font-medium text-slate-800">Your name</label>
          <input id="register-name" autoComplete="name" {...register("name")} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "register-name-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="Alex Morgan" />
          {errors.name && <p id="register-name-error" role="alert" className="mt-1 text-sm text-red-700">{errors.name.message}</p>}
        </div>
        <div>
          <label htmlFor="register-email" className="mb-1.5 block text-sm font-medium text-slate-800">Email address</label>
          <input id="register-email" type="email" autoComplete="email" {...register("email")} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "register-email-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="you@business.com" />
          {errors.email && <p id="register-email-error" role="alert" className="mt-1 text-sm text-red-700">{errors.email.message}</p>}
        </div>
        <div>
          <label htmlFor="register-password" className="mb-1.5 block text-sm font-medium text-slate-800">Password</label>
          <div className="relative">
            <input id="register-password" type={showPassword ? "text" : "password"} autoComplete="new-password" {...register("password")} aria-invalid={Boolean(errors.password)} aria-describedby="password-help register-password-error" className="w-full rounded-xl border border-slate-300 px-4 py-3 pr-12 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="At least 12 characters" />
            <button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-slate-500 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-blue-600">
              {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
            </button>
          </div>
          <p id="password-help" className="mt-1 text-xs text-slate-500">Use 12–128 characters.</p>
          {errors.password && <p id="register-password-error" role="alert" className="mt-1 text-sm text-red-700">{errors.password.message}</p>}
        </div>
        <div>
          <label htmlFor="register-confirm" className="mb-1.5 block text-sm font-medium text-slate-800">Confirm password</label>
          <input id="register-confirm" type="password" autoComplete="new-password" {...register("confirmPassword")} aria-invalid={Boolean(errors.confirmPassword)} aria-describedby={errors.confirmPassword ? "register-confirm-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="Enter your password again" />
          {errors.confirmPassword && <p id="register-confirm-error" role="alert" className="mt-1 text-sm text-red-700">{errors.confirmPassword.message}</p>}
        </div>
        <button type="submit" disabled={isSubmitting} className="w-full rounded-xl bg-blue-700 px-4 py-3 font-semibold text-white transition hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-60">
          {isSubmitting ? "Creating account…" : "Create account"}
        </button>
        <p className="text-center text-sm text-slate-600">Already have an account? <Link to="/login" className="font-semibold text-blue-700 underline-offset-4 hover:underline">Sign in</Link></p>
      </form>
    </AuthShell>
  );
}

export default Register;
