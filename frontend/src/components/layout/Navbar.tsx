function Navbar() {
  return (
    <header className="h-16 bg-white border-b flex items-center justify-between px-6">
      <h2 className="text-xl font-semibold">
        Dashboard
      </h2>

      <div className="flex items-center gap-3">
        <span>Welcome, Vaibhav 👋</span>
      </div>
    </header>
  );
}

export default Navbar;