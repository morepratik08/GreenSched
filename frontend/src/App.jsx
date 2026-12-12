import { useState, useSyncExternalStore } from "react";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import Dashboard from "./pages/Dashboard";
import Simulation from "./pages/Simulation";
import Servers from "./pages/Servers";
import Jobs from "./pages/Jobs";
import Comparison from "./pages/Comparison";
import { readLatestResult } from "./simulationResult";
import "./App.css";

const pages = ["Dashboard", "Simulation", "Servers", "Jobs", "Comparison"];
function currentPage() {
  return pages.find((page) => "#" + page.toLowerCase() === window.location.hash) || "Dashboard";
}

function subscribeToPage(onChange) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function navigate(page) {
  window.location.hash = page.toLowerCase();
}

export default function App() {
  const activePage = useSyncExternalStore(subscribeToPage, currentPage);
  const [results, setResults] = useState(readLatestResult);
  const content = {
    Dashboard: <Dashboard results={results} onJobs={() => navigate("Jobs")} />,
    Simulation: <Simulation onResult={setResults} />,
    Servers: <Servers results={results} />,
    Jobs: <Jobs results={results} />,
    Comparison: <Comparison />,
  };
  return (
    <div className="app">
      <Sidebar activePage={activePage} setActivePage={navigate} />
      <div className="main-area">
        <Header activePage={activePage} />
        <main className="page-content">{content[activePage]}</main>
      </div>
    </div>
  );
}
