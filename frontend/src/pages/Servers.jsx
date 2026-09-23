import ServerCard from "../components/ServerCard";

function Servers() {
  const servers = [
    {
      id: 1,
      cpu: 72,
      memory: 51,
      jobs: 4,
      status: "Online",
    },
    {
      id: 2,
      cpu: 48,
      memory: 40,
      jobs: 2,
      status: "Online",
    },
    {
      id: 3,
      cpu: 91,
      memory: 73,
      jobs: 6,
      status: "Busy",
    },
    {
      id: 4,
      cpu: 64,
      memory: 58,
      jobs: 3,
      status: "Online",
    },
    {
      id: 5,
      cpu: 57,
      memory: 44,
      jobs: 3,
      status: "Online",
    },
    {
      id: 6,
      cpu: 38,
      memory: 31,
      jobs: 1,
      status: "Online",
    },
    {
      id: 7,
      cpu: 82,
      memory: 69,
      jobs: 5,
      status: "Busy",
    },
    {
      id: 8,
      cpu: 29,
      memory: 24,
      jobs: 1,
      status: "Online",
    },
  ];

  return (
    <div>

      <div className="page-heading">
        <div>
          <h2>Server Infrastructure</h2>
          <p>
            Monitor CPU, memory and workload distribution.
          </p>
        </div>

        <div className="server-summary">
          8 / 10 Servers Active
        </div>
      </div>

      <div className="server-grid">

        {servers.map((server) => (
          <ServerCard
            key={server.id}
            {...server}
          />
        ))}

      </div>

    </div>
  );
}

export default Servers;