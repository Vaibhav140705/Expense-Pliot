import api from "./client";
import type { DashboardSummary } from "../types/expense";

export const getDashboardSummary = async (): Promise<DashboardSummary> => {
  const { data } = await api.get<DashboardSummary>("/dashboard/summary");
  return data;
};
