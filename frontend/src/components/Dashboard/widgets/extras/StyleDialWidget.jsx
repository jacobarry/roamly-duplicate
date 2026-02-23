// frontend/src/components/Dashboard/widgets/extras/StyleDialWidget.jsx
import React, { useEffect, useState } from "react";

function Gauge({ label, value = 0, max = 100 }) {
  const pct = Math.max(0, Math.min(100, Math.round((value / max) * 100)));
  const radius = 28, stroke = 6, c = 2 * Math.PI * radius;
  const dash = (pct / 100) * c;

  return (
    <div className="flex items-center gap-3">
      <svg width="72" height="72" viewBox="0 0 72 72">
        <circle cx="36" cy="36" r={radius} stroke="#e5e7eb" strokeWidth={stroke} fill="none" />
        <circle
          cx="36" cy="36" r={radius} stroke="var(--soft-teal)" strokeWidth={stroke} fill="none"
          strokeDasharray={`${dash} ${c - dash}`} strokeLinecap="round"
          transform="rotate(-90 36 36)"
        />
        <text x="36" y="40" textAnchor="middle" fontSize="14" fill="#111827">{pct}</text>
      </svg>
      <div>
        <div className="text-sm font-medium">{label}</div>
        <div className="text-xs text-gray-500">{value} / {max}</div>
      </div>
    </div>
  );
}

export default function StyleDialWidget({
  endpoint = "/users/api/profile/widgets-data/style/",
}) {
  const [style, setStyle] = useState({ pace: 50, adventure: 50, comfort: 50, budget: 50 });

  useEffect(() => {
    fetch(endpoint, { credentials: "same-origin" })
      .then(r => r.json())
      .then(v => setStyle({ ...style, ...(v || {}) }))
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint]);

  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-semibold mb-3">Travel Style</h3>
      <div className="grid grid-cols-2 gap-4">
        <Gauge label="Pace" value={Number(style.pace) || 0} />
        <Gauge label="Adventure" value={Number(style.adventure) || 0} />
        <Gauge label="Comfort" value={Number(style.comfort) || 0} />
        <Gauge label="Budget" value={Number(style.budget) || 0} />
      </div>
    </div>
  );
}
