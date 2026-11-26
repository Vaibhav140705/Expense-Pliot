import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import toast from "react-hot-toast";
import { useAuth } from "../../auth/useAuth";
import { passwordChangeSchema, type PasswordChangeFields } from "../../schemas/profileSchema";
import { getApiErrorMessage } from "../../utils/apiError";

function Settings() {
  const { completePasswordChange } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<PasswordChangeFields>({
    resolver: zodResolver(passwordChangeSchema),
    defaultValues: { currentPassword: "", newPassword: "", confirmPassword: "" },
  });

  const onSubmit = handleSubmit(async ({ currentPassword, newPassword }) => {
    setServerError(null);
    try {
      await completePasswordChange(currentPassword, newPassword);
      reset();
      toast.success("Password changed. Please sign in with your new password.");
      navigate("/login", { replace: true });
    } catch (error) {
      setServerError(getApiErrorMessage(error, "We couldn’t change your password. Check your current password and try again."));
    }
  });

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header><p className="text-sm font-semibold text-blue-700">Account security</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Settings</h1><p className="mt-2 text-sm text-slate-600">Manage security options supported by your account.</p></header>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8">
        <div className="mb-6"><h2 className="text-lg font-semibold text-slate-900">Change password</h2><p className="mt-1 text-sm leading-6 text-slate-600">A successful password change revokes refresh sessions. You’ll need to sign in again.</p></div>
        <form onSubmit={onSubmit} noValidate className="max-w-xl space-y-5">
          {serverError && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{serverError}</p>}
          <div><label htmlFor="current-password" className="mb-1.5 block text-sm font-medium text-slate-800">Current password</label><input id="current-password" type="password" autoComplete="current-password" {...register("currentPassword")} aria-invalid={Boolean(errors.currentPassword)} aria-describedby={errors.currentPassword ? "current-password-error" : undefined} className="min-h-11 w-full rounded-xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" />{errors.currentPassword && <p id="current-password-error" role="alert" className="mt-1 text-sm text-red-700">{errors.currentPassword.message}</p>}</div>
          <div><label htmlFor="new-password" className="mb-1.5 block text-sm font-medium text-slate-800">New password</label><input id="new-password" type="password" autoComplete="new-password" {...register("newPassword")} aria-invalid={Boolean(errors.newPassword)} aria-describedby="new-password-help new-password-error" className="min-h-11 w-full rounded-xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /><p id="new-password-help" className="mt-1 text-xs text-slate-500">Use 12–128 characters and choose a password you have not used here before.</p>{errors.newPassword && <p id="new-password-error" role="alert" className="mt-1 text-sm text-red-700">{errors.newPassword.message}</p>}</div>
          <div><label htmlFor="confirm-password" className="mb-1.5 block text-sm font-medium text-slate-800">Confirm new password</label><input id="confirm-password" type="password" autoComplete="new-password" {...register("confirmPassword")} aria-invalid={Boolean(errors.confirmPassword)} aria-describedby={errors.confirmPassword ? "confirm-password-error" : undefined} className="min-h-11 w-full rounded-xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" />{errors.confirmPassword && <p id="confirm-password-error" role="alert" className="mt-1 text-sm text-red-700">{errors.confirmPassword.message}</p>}</div>
          <button type="submit" disabled={isSubmitting} className="min-h-11 rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60">{isSubmitting ? "Updating password…" : "Change password"}</button>
        </form>
      </section>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8"><h2 className="text-lg font-semibold text-slate-900">Preferences</h2><p className="mt-2 text-sm leading-6 text-slate-600">No additional account preferences are available yet. Currency settings will be added only after the product defines a safe policy for existing records.</p></section>
    </div>
  );
}

export default Settings;
