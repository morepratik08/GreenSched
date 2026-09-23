function Sidebar({ activePage, setActivePage }) {
  const menuItems = [
    {
      name: "Dashboard",
      icon: "⌂",
    },
    {
      name: "Simulation",
      icon: "▶",
    },
    {
      name: "Servers",
      icon: "▦",
    },
    {
      name: "Jobs",
      icon: "▤",
    },
    {
      name: "Comparison",
      icon: "↗",
    },
  ];

  return (
    <aside className="sidebar">

      <div className="brand">
        <div className="brand-icon">G</div>

        <div>
          <div className="brand-name">GreenSched</div>
          <div className="brand-subtitle">Smart Data Center</div>
        </div>
      </div>

      <div className="sidebar-section-title">
        WORKSPACE
      </div>

      <nav className="sidebar-nav">
        {menuItems.map((item) => (
          <button
            key={item.name}
            className={`nav-item ${
              activePage === item.name ? "active" : ""
            }`}
            onClick={() => setActivePage(item.name)}
          >
            <span className="nav-icon">{item.icon}</span>
            <span>{item.name}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-bottom">

        <div className="system-status">
          <div className="status-dot"></div>

          <div>
            <div className="status-title">
              System Online
            </div>

            <div className="status-text">
              Simulation engine ready
            </div>
          </div>
        </div>

        <div className="sidebar-footer">
          GreenSched v1.0
        </div>

      </div>

    </aside>
  );
}

export default Sidebar;