// frontend/src/components/Dashboard/widgets/ReferralWidget.jsx
import React from 'react';
import PropTypes from 'prop-types';

export default function ReferralWidget({ referralCode, referralsCount }) {
  const shareUrl = `${window.location.origin}/?ref=${referralCode}`;
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--soft-teal)] mb-4">
        Refer & Earn
      </h3>
      <p className="text-sm text-gray-700 mb-2">
        Your code: <strong>{referralCode}</strong>
      </p>
      <p className="text-sm text-gray-700 mb-4">
        Referrals: <strong>{referralsCount}</strong>
      </p>
      <input
        type="text"
        readOnly
        value={shareUrl}
        className="w-full px-3 py-2 border rounded text-xs text-gray-600"
        onFocus={(e) => e.target.select()}
      />
    </div>
  );
}

ReferralWidget.propTypes = {
  referralCode:    PropTypes.string.isRequired,
  referralsCount:  PropTypes.number.isRequired,
};
