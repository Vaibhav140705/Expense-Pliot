import { z } from "zod";
import { currencyCodes } from "../constants/currencyCodes";

export const expenseSchema = z.object({
  merchant: z.string().trim().min(1, "Merchant name is required").max(255, "Merchant name is too long."),
  category: z.string().trim().min(1, "Category is required").max(100, "Category must be 100 characters or fewer."),
  amount: z
    .number({
      error: "Amount is required",
    })
    .finite("Enter a valid amount.")
    .positive("Amount must be greater than 0.")
    .max(99_999_999.99, "Amount is above the supported limit.")
    .refine((value) => Math.abs(value * 100 - Math.round(value * 100)) < 1e-7, "Use no more than two decimal places."),
  currency_code: z.string().refine((value) => value === "" || currencyCodes.includes(value), "Choose a supported currency code."),
  expense_date: z.iso.date("Enter a valid date."),
  notes: z.string().max(5000, "Notes must be 5,000 characters or fewer.").optional(),
});

export const expenseCreateSchema = expenseSchema.superRefine((data, context) => {
  if (!data.currency_code) context.addIssue({ code: "custom", path: ["currency_code"], message: "Currency is required for new expenses." });
});

export type ExpenseFormData = z.infer<typeof expenseSchema>;
