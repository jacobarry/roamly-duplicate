// frontend/src/components/Dashboard/widgets/BadgesWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';

export default function BadgesWidget({ badges, totalReviews, nextMilestone }) {
  // Calculate progress percentage toward the next badge
  const progressPct = Math.min(
    Math.floor((totalReviews / nextMilestone) * 100),
    100
  );

  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--burnt-orange)] mb-4">
        Badges & Progress
      </h3>

      {/* Earned Badges */}
      <div className="flex flex-wrap gap-2 mb-4">
        {badges.length > 0 ? (
          badges.map((badge) => (
            <span
              key={badge}
              className="px-3 py-1 bg-[var(--soft-teal)] bg-opacity-20 text-[var(--charcoal-gray)] rounded-full text-sm"
            >
              {badge}
            </span>
          ))
        ) : (
          <p className="text-gray-500 text-sm">No badges earned yet.</p>
        )}
      </div>

      {/* Progress Toward Next Badge */}
      <p className="text-sm text-gray-600 mb-2">
        Next badge at <strong>{nextMilestone}</strong> reviews
      </p>
      <div className="w-full bg-gray-200 rounded-full h-2 mb-1">
        <div
          className="bg-[var(--soft-teal)] h-2 rounded-full"
          style={{ width: `${progressPct}%` }}
        />
      </div>
      <p className="text-xs text-gray-500">{progressPct}% complete</p>
    </div>
  );
}

BadgesWidget.propTypes = {
  badges: PropTypes.arrayOf(PropTypes.string).isRequired,
  totalReviews: PropTypes.number.isRequired,
  nextMilestone: PropTypes.number.isRequired,
};
