import { useState } from "react";

import Sidebar from "./components/Sidebar";
import Header from "./components/Header";

import Dashboard from "./pages/Dashboard";
import Simulation from "./pages/Simulation";
import Servers from "./pages/Servers";
import Jobs from "./pages/Jobs";
import Comparison from "./pages/Comparison";

import "./App.css";

function App() {
  const [activePage, setActivePage] = useState(
    () => window.location.hash === "#comparison" ? "Comparison" : "Dashboard",
  );

  const renderPage = () => {
    switch (activePage) {
      case "Dashboard":
        return <Dashboard />;
      case "Simulation":
        return <Simulation />;
      case "Servers":
        return <Servers />;
      case "Jobs":
        return <Jobs />;
      case "Comparison":
        return <Comparison />;
      default:
        return <Dashboard />;
    }
  };

  return (
    <div className="app">
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
      />

      <div className="main-area">
        <Header activePage={activePage} />

        <main className="page-content">
          {renderPage()}
        </main>
      </div>
    </div>
  );
}

export default App;
