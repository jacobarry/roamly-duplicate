// frontend/src/components/Dashboard/widgets/TravelPreferencesWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';

export default function TravelPreferencesWidget({ travelTypes }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--soft-teal)] mb-4">
        Your Travel Styles
      </h3>
      {travelTypes.length ? (
        <div className="flex flex-wrap gap-2">
          {travelTypes.map((type) => (
            <span
              key={type}
              className="px-3 py-1 bg-[var(--burnt-orange)] bg-opacity-20 text-[var(--charcoal-gray)] rounded-full text-sm"
            >
              {type.charAt(0).toUpperCase() + type.slice(1)}
            </span>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 text-sm">No preferences set.</p>
      )}
    </div>
  );
}

TravelPreferencesWidget.propTypes = {
  travelTypes: PropTypes.arrayOf(PropTypes.string).isRequired,
};
