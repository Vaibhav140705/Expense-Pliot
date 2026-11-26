import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute, GuestOnlyRoute } from "../components/auth/ProtectedRoute";
import MainLayout from "../components/layout/MainLayout";
import Home from "../pages/Home/Home";
import Login from "../pages/Login/Login";
import Register from "../pages/Login/Register";
const Settings = lazy(() => import("../pages/Settings/Settings"));
const Profile = lazy(() => import("../pages/Profile/Profile"));
const Reports = lazy(() => import("../pages/Reports/Reports"));
const Expenses = lazy(() => import("../pages/Expenses/Expenses"));
const AddExpense = lazy(() => import("../pages/Dashboard/AddExpense"));
const EditExpense = lazy(() => import("../pages/Expenses/EditExpense"));
const Receipts = lazy(() => import("../pages/Receipts/Receipts"));
const Dashboard = lazy(() => import("../pages/Dashboard/Dashboard"));
const RecurringExpenses = lazy(() => import("../pages/Recurring/RecurringExpenses"));

function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div role="status" className="grid min-h-64 place-items-center text-sm text-slate-600">Loading workspace…</div>}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route element={<GuestOnlyRoute />}>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<MainLayout><Dashboard /></MainLayout>} />
          <Route path="/expenses" element={<MainLayout><Expenses /></MainLayout>} />
          <Route path="/recurring-expenses" element={<MainLayout><RecurringExpenses /></MainLayout>} />
          <Route path="/receipts" element={<MainLayout><Receipts /></MainLayout>} />
          <Route path="/expenses/new" element={<MainLayout><AddExpense /></MainLayout>} />
          <Route path="/expenses/:id/edit" element={<MainLayout><EditExpense /></MainLayout>} />
          <Route path="/reports" element={<MainLayout><Reports /></MainLayout>} />
          <Route path="/profile" element={<MainLayout><Profile /></MainLayout>} />
          <Route path="/settings" element={<MainLayout><Settings /></MainLayout>} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default AppRouter;
