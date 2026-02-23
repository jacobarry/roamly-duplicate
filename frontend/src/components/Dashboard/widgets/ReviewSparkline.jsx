// frontend/src/components/Dashboard/widgets/ReviewsSparkline.jsx
import React from 'react';
import PropTypes from 'prop-types';

/**
 * A simple sparkline chart for the last N months of review counts.
 * Expects:
 *  - labels: array of month abbreviations, e.g. ["Jan", "Feb", ...]
 *  - data:   array of integers, same length as labels
 */
export default function ReviewsSparkline({ labels, data }) {
  const WIDTH = 200;
  const HEIGHT = 50;
  const PADDING = 4;

  // find min/max to scale Y
  const maxCount = Math.max(...data, 1);
  const minCount = Math.min(...data, 0);

  const points = data.map((count, i) => {
    const x = (i / (data.length - 1)) * (WIDTH - 2 * PADDING) + PADDING;
    // invert Y (SVG origin is top-left)
    const y =
      HEIGHT -
      PADDING -
      ((count - minCount) / (maxCount - minCount || 1)) * (HEIGHT - 2 * PADDING);
    return `${x},${y}`;
  }).join(' ');

  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--soft-teal)] mb-2">
        Reviews Over Time
      </h3>
      <svg
        width="100%"
        height={HEIGHT}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="block mx-auto"
      >
        {/* baseline */}
        <line
          x1={PADDING}
          y1={HEIGHT - PADDING}
          x2={WIDTH - PADDING}
          y2={HEIGHT - PADDING}
          stroke="#e2e8f0"
          strokeWidth="1"
        />
        {/* sparkline path */}
        <polyline
          fill="none"
          stroke="var(--soft-teal)"
          strokeWidth="2"
          points={points}
        />
      </svg>
      <div className="flex justify-between text-xs text-gray-500 mt-2">
        {labels.map((lbl, idx) => (
          <span key={idx}>{lbl}</span>
        ))}
      </div>
    </div>
  );
}

ReviewsSparkline.propTypes = {
  labels: PropTypes.arrayOf(PropTypes.string).isRequired,
  data: PropTypes.arrayOf(PropTypes.number).isRequired,
};
