function Header({ activePage }) {
  return (
    <header className="top-header">

      <div>
        <div className="breadcrumb">
          GreenSched / {activePage}
        </div>

        <h1 className="header-title">
          {activePage}
        </h1>
      </div>

      <div className="header-right">

        <div className="simulation-status">
          <span className="status-dot"></span>
          Simulator Ready
        </div>

        <div className="profile">
          <div className="profile-avatar">
            GS
          </div>

          <div className="profile-info">
            <span>GreenSched</span>
            <small>Research Prototype</small>
          </div>
        </div>

      </div>

    </header>
  );
}

export default Header;