// src/components/HeaderCard.jsx
import React from 'react';

export default function HeaderCard({ name, location, avatarUrl, disabled }) {
  return (
    <div
      className="flex items-center space-x-4 mb-6 p-4 bg-white rounded shadow"
      aria-label="Profile header"
    >
      <img
        src={avatarUrl || '/default-avatar.png'}
        alt={`${name || 'User'}’s avatar`}
        className="w-16 h-16 rounded-full object-cover"
      />
      <div>
        <h2 className="text-xl font-semibold">
          {name || 'Your Name'}
        </h2>
        <p className="text-gray-500">
          {location || 'Your Location'}
        </p>
      </div>
    </div>
  );
}
