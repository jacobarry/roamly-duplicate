// frontend/src/components/Dashboard/widgets/extras/MediaGalleryWidget.jsx
import React, { useEffect, useState } from "react";

export default function MediaGalleryWidget({
  endpoint = "/users/api/profile/widgets-data/media/",
  columns = 3,
}) {
  const [items, setItems] = useState([]);

  useEffect(() => {
    fetch(endpoint, { credentials: "same-origin" })
      .then(r => r.json())
      .then(v => setItems(Array.isArray(v) ? v : (v?.items || [])))
      .catch(() => {});
  }, [endpoint]);

  if (!items.length) {
    return (
      <div className="bg-white p-4 rounded-lg shadow">
        <h3 className="text-lg font-semibold mb-2">Media</h3>
        <p className="text-sm text-gray-500">No media yet.</p>
      </div>
    );
  }

  // simple CSS masonry using columns
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-semibold mb-3">Media</h3>
      <div style={{ columnCount: columns, columnGap: "0.75rem" }}>
        {items.map((m, i) => (
          <figure key={i} style={{ breakInside: "avoid" }} className="mb-3">
            {m.type === "video" ? (
              <video src={m.url} controls className="w-full rounded" />
            ) : (
              <img src={m.url} alt={m.caption || `media-${i}`} className="w-full rounded" />
            )}
            {m.caption && <figcaption className="text-xs text-gray-500 mt-1">{m.caption}</figcaption>}
          </figure>
        ))}
      </div>
    </div>
  );
}
