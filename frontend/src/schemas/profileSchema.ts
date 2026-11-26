import { z } from "zod";

export const profileSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(100, "Name must be 100 characters or fewer."),
});

export const passwordChangeSchema = z.object({
  currentPassword: z.string().min(1, "Enter your current password.").max(128),
  newPassword: z.string().min(12, "Use at least 12 characters.").max(128, "Password must be 128 characters or fewer."),
  confirmPassword: z.string(),
}).refine((fields) => fields.newPassword === fields.confirmPassword, {
  message: "Passwords do not match.",
  path: ["confirmPassword"],
}).refine((fields) => fields.currentPassword !== fields.newPassword, {
  message: "Choose a password different from your current one.",
  path: ["newPassword"],
});

export type ProfileFields = z.infer<typeof profileSchema>;
export type PasswordChangeFields = z.infer<typeof passwordChangeSchema>;
