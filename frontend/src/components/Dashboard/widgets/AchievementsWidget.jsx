// frontend/src/components/Dashboard/widgets/AchievementsWidget.jsx

import React from "react";
import PropTypes from "prop-types";

export default function AchievementsWidget({ badges }) {
  return (
    <div className="flex flex-col h-full bg-white p-4 rounded-lg shadow">
      {/* Header */}
      <h3 className="text-lg font-semibold text-[var(--burnt-orange)] mb-4">
        Your Badges
      </h3>

      {/* Badge list or empty state */}
      {badges.length > 0 ? (
        <div className="flex flex-wrap gap-2 overflow-auto">
          {badges.map((badge) => (
            <span
              key={badge}
              className="px-3 py-1 bg-[var(--soft-teal)] bg-opacity-20 text-[var(--charcoal-gray)] rounded-full text-sm"
            >
              {badge}
            </span>
          ))}
        </div>
      ) : (
        <p className="text-sm text-gray-500">No badges earned yet.</p>
      )}
    </div>
  );
}

AchievementsWidget.propTypes = {
  badges: PropTypes.arrayOf(PropTypes.string).isRequired,
};
AchievementsWidget.defaultProps = {
  badges: [],
};
