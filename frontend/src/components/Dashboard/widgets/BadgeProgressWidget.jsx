// frontend/src/components/Dashboard/widgets/BadgeProgressWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';

export default function BadgeProgressWidget({ totalReviews, nextMilestone, progressPct }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--burnt-orange)] mb-4">
        Next Badge Progress
      </h3>
      <p className="text-sm text-gray-700 mb-2">
        {totalReviews} / {nextMilestone} reviews
      </p>
      <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
        <div
          className="h-3 bg-[var(--soft-teal)]"
          style={{ width: `${progressPct}%` }}
        />
      </div>
      <p className="text-xs text-gray-500 mt-2">{progressPct}% complete</p>
    </div>
  );
}

BadgeProgressWidget.propTypes = {
  totalReviews:    PropTypes.number.isRequired,
  nextMilestone:   PropTypes.number.isRequired,
  progressPct:     PropTypes.number.isRequired,
};
