function Sidebar() {
  return (
    <aside className="w-64 bg-slate-900 text-white p-6">
      <h1 className="text-2xl font-bold mb-10">
        Expense Pilot
      </h1>

      <nav>
        <ul className="space-y-4">
          <li>Dashboard</li>
          <li>Expenses</li>
          <li>Reports</li>
          <li>Profile</li>
          <li>Settings</li>
        </ul>
      </nav>
    </aside>
  );
}

export default Sidebar;