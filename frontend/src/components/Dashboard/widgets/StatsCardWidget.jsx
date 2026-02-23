// frontend/src/components/Dashboard/widgets/StatsCardsWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';

const cards = [
  { key: 'totalReviews',    label: 'Total Reviews',         unit: '' },
  { key: 'avgRating',       label: 'Avg Rating',            unit: '/5.0' },
  { key: 'approvalRate',    label: 'Approval Rate',         unit: '%' },
  { key: 'totalUpvotes',    label: 'Total Upvotes',         unit: '' },
  { key: 'totalDownvotes',  label: 'Total Downvotes',       unit: '' }
];

export default function StatsCardsWidget({ stats }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-5 gap-6">
      {cards.map(({ key, label, unit }) => (
        <div key={key} className="bg-white shadow rounded-lg p-4 flex flex-col items-center">
          <h2 className="text-sm text-gray-600">{label}</h2>
          <p className="text-2xl font-bold mt-2">
            {stats[key]}
            {unit}
          </p>
        </div>
      ))}
    </div>
  );
}

StatsCardsWidget.propTypes = {
  stats: PropTypes.shape({
    totalReviews:   PropTypes.number.isRequired,
    avgRating:      PropTypes.number.isRequired,
    approvalRate:   PropTypes.number.isRequired,
    totalUpvotes:   PropTypes.number.isRequired,
    totalDownvotes: PropTypes.number.isRequired,
  }).isRequired,
};
