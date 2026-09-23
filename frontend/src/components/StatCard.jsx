function StatCard({
  title,
  value,
  unit,
  description,
  icon,
  type = "default",
}) {
  return (
    <div className="stat-card">

      <div className="stat-card-top">

        <div>
          <div className="stat-title">
            {title}
          </div>

          <div className="stat-value">
            {value}
            {unit && (
              <span className="stat-unit">
                {unit}
              </span>
            )}
          </div>
        </div>

        <div className={`stat-icon ${type}`}>
          {icon}
        </div>

      </div>

      <div className="stat-description">
        {description}
      </div>

    </div>
  );
}

export default StatCard;