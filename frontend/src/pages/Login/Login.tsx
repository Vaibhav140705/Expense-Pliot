import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import AuthShell from "../../components/auth/AuthShell";
import { loginSchema, type LoginFields } from "../../schemas/authSchemas";
import { getApiErrorMessage } from "../../utils/apiError";

function Login() {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const returnPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/dashboard";
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginFields>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await signIn(values);
      navigate(returnPath, { replace: true });
    } catch (error) {
      setServerError(getApiErrorMessage(error, "We could not sign you in. Check your details and try again."));
    }
  });

  return (
    <AuthShell title="Welcome back" description="Sign in to review and manage your business expenses.">
      <form className="space-y-5" onSubmit={onSubmit} noValidate>
        {serverError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{serverError}</div>}
        <div>
          <label htmlFor="login-email" className="mb-1.5 block text-sm font-medium text-slate-800">Email address</label>
          <input id="login-email" type="email" autoComplete="email" autoFocus {...register("email")} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "login-email-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="you@business.com" />
          {errors.email && <p id="login-email-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.email.message}</p>}
        </div>
        <div>
          <label htmlFor="login-password" className="mb-1.5 block text-sm font-medium text-slate-800">Password</label>
          <div className="relative">
            <input id="login-password" type={showPassword ? "text" : "password"} autoComplete="current-password" {...register("password")} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "login-password-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 pr-12 text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="Your password" />
            <button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-slate-500 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-blue-600">
              {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
            </button>
          </div>
          {errors.password && <p id="login-password-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.password.message}</p>}
        </div>
        <button type="submit" disabled={isSubmitting} className="w-full rounded-xl bg-blue-700 px-4 py-3 font-semibold text-white shadow-sm transition hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-60">
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
        <p className="text-center text-sm text-slate-600">New to ExpensePilot? <Link to="/register" className="font-semibold text-blue-700 underline-offset-4 hover:underline">Create an account</Link></p>
      </form>
    </AuthShell>
  );
}

export default Login;
