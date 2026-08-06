import {
  BrowserRouter,
  Routes,
  Route,
} from "react-router-dom";

import Home from "../pages/Home/Home";
import Login from "../pages/Login/Login";
import Dashboard from "../pages/Dashboard/Dashboard";
import Settings from "../pages/Settings/Settings";
import Profile from "../pages/Profile/Profile";
import Reports from "../pages/Reports/Reports";
import Expenses from "../pages/Expenses/Expenses";
import AddExpense from "../pages/Dashboard/AddExpense";
import EditExpense from "../pages/Expenses/EditExpense";

function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />

        <Route path="/login" element={<Login />} />

        <Route
          path="/dashboard"
          element={<Dashboard />}
        />

        <Route path="/expenses" element={<Expenses />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/settings" element={<Settings />} />

        <Route path="/expenses/new" element={<AddExpense />} />

        <Route path="/expenses/:id/edit" element={<EditExpense />} />
      </Routes>
    </BrowserRouter>
  );
}

export default AppRouter;