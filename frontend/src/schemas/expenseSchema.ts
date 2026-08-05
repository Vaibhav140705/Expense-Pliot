import { z } from "zod";

export const expenseSchema = z.object({
  merchant: z.string().min(2, "Merchant name is required"),

  category: z.string().min(2, "Category is required"),

  amount: z
    .number({
      error: "Amount is required",
    })
    .positive("Amount must be greater than 0"),

  expense_date: z.string().min(1, "Date is required"),

  notes: z.string().optional(),
});

export type ExpenseFormData = z.infer<typeof expenseSchema>;