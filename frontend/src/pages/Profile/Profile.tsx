import { useEffect } from "react";
import { Link } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import toast from "react-hot-toast";
import { useAuth } from "../../auth/useAuth";
import { profileSchema, type ProfileFields } from "../../schemas/profileSchema";
import { getApiErrorMessage } from "../../utils/apiError";

function Profile() {
  const { user, updateName } = useAuth();
  const { register, handleSubmit, reset, setError, formState: { errors, isSubmitting } } = useForm<ProfileFields>({
    resolver: zodResolver(profileSchema),
    defaultValues: { name: user?.name ?? "" },
  });

  useEffect(() => reset({ name: user?.name ?? "" }), [user?.id, user?.name, reset]);

  const onSubmit = handleSubmit(async ({ name }) => {
    try {
      await updateName(name);
      toast.success("Profile updated.");
    } catch (error) {
      setError("root.server", { message: getApiErrorMessage(error, "We couldn’t update your profile.") });
    }
  });

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header><p className="text-sm font-semibold text-blue-700">Your account</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Profile</h1><p className="mt-2 text-sm text-slate-600">Manage the account information used for your ExpensePilot workspace.</p></header>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8">
        <div className="mb-7 flex items-center gap-4 border-b border-slate-100 pb-6"><span className="grid size-14 place-items-center rounded-2xl bg-blue-100 text-xl font-bold text-blue-800" aria-hidden="true">{user?.name.trim().charAt(0).toUpperCase()}</span><div><h2 className="text-lg font-semibold text-slate-900">Account details</h2><p className="text-sm text-slate-500">Your account is private to you.</p></div></div>
        <form onSubmit={onSubmit} noValidate className="space-y-5">
          {errors.root?.server && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{errors.root.server.message}</p>}
          <div><label htmlFor="profile-name" className="mb-1.5 block text-sm font-medium text-slate-800">Name</label><input id="profile-name" maxLength={100} {...register("name")} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "profile-name-error" : undefined} className="min-h-11 w-full rounded-xl border border-slate-300 px-4 py-2.5 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" />{errors.name && <p id="profile-name-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.name.message}</p>}</div>
          <div><label htmlFor="profile-email" className="mb-1.5 block text-sm font-medium text-slate-800">Email address</label><input id="profile-email" value={user?.email ?? ""} readOnly className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-slate-600" /><p className="mt-1 text-xs text-slate-500">Email changes are not available in the current account API.</p></div>
          <div className="grid gap-4 sm:grid-cols-2"><div><p className="text-sm font-medium text-slate-800">Account role</p><p className="mt-2 inline-flex rounded-full bg-slate-100 px-3 py-1 text-sm capitalize text-slate-700">{user?.role}</p></div><div><p className="text-sm font-medium text-slate-800">Member since</p><p className="mt-2 text-sm text-slate-600">{user?.created_at ? new Date(user.created_at).toLocaleDateString() : "—"}</p></div></div>
          <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between"><Link to="/settings" className="text-sm font-semibold text-blue-700 hover:underline">Change password</Link><button type="submit" disabled={isSubmitting} className="min-h-11 rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{isSubmitting ? "Saving…" : "Save profile"}</button></div>
        </form>
      </section>
    </div>
  );
}

export default Profile;
