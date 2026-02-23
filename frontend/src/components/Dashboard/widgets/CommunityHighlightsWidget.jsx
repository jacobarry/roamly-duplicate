// frontend/src/components/Dashboard/widgets/CommunityHighlightsWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';
import { Link } from 'react-router-dom';

export default function CommunityHighlightsWidget({ recentReviews }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--burnt-orange)] mb-4">
        Community Highlights
      </h3>
      {recentReviews.length ? (
        <ul className="space-y-3">
          {recentReviews.map((rev) => (
            <li key={rev.id} className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-800">
                  <strong>{rev.userName}</strong> wrote a review for{' '}
                  <em>{rev.placeName}</em>
                </p>
                <p className="text-xs text-gray-500">
                  {new Date(rev.createdAt).toLocaleDateString('en-US', {
                    month: 'short',
                    day: 'numeric',
                    year: 'numeric',
                  })}
                </p>
              </div>
              <Link
                to={`/reviews/${rev.id}`}
                className="text-[var(--soft-teal)] hover:underline text-sm font-semibold"
              >
                View →
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-gray-500 text-sm">
          No recent activity from people you follow.
        </p>
      )}
    </div>
  );
}

CommunityHighlightsWidget.propTypes = {
  recentReviews: PropTypes.arrayOf(
    PropTypes.shape({
      id:        PropTypes.number.isRequired,
      userName:  PropTypes.string.isRequired,
      placeName: PropTypes.string.isRequired,
      createdAt: PropTypes.string.isRequired,
    })
  ).isRequired,
};
