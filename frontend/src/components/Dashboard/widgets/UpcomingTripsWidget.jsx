// frontend/src/components/Dashboard/widgets/UpcomingTripsWidget.jsx
import React, { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";

/* Read csrftoken from cookies (fallback safe) */
function getCSRFToken() {
  const name = "csrftoken=";
  const cookies = document.cookie.split("; ");
  for (let c of cookies) {
    if (c.startsWith(name)) return c.substring(name.length);
  }
  return "";
}

function fmtDate(d) {
  // Input is ISO (YYYY-MM-DD) or null. Keep simple, avoid timezones.
  if (!d) return "—";
  try {
    const parts = d.split("-");
    if (parts.length === 3) {
      const dt = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
      return dt.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    }
    // Fallback for full ISO string
    const dt = new Date(d);
    if (!isNaN(dt)) {
      return dt.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
    }
  } catch (_) {}
  return d;
}

export default function UpcomingTripsWidget({
  endpoint = "/users/api/profile/trips/",
  updateEndpoint = "/users/api/profile/trips/update/",
  draftMode = true,
}) {
  const [tripsRaw, setTripsRaw] = useState([]);   // current list backing the visible cards (usually server-filtered)
  const [selection, setSelection] = useState(new Set()); // ids of selected trips
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Normalize payload from server: array OR {items, selected}
  const seedFromPayload = (json) => {
    if (Array.isArray(json)) {
      setTripsRaw(json);
      setSelection(new Set(json.map((t) => t.id)));
    } else if (json && Array.isArray(json.items)) {
      setTripsRaw(json.items);
      const sel = json.selected && json.selected.length
        ? new Set(json.selected)
        : new Set(json.items.map((t) => t.id));
      setSelection(sel);
    } else {
      setTripsRaw([]);
      setSelection(new Set());
    }
  };

  // 1) Initial fetch (server may already filter to selected)
  useEffect(() => {
    setLoading(true);
    fetch(endpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then(seedFromPayload)
      .catch((err) => {
        console.error(err);
        setError("Failed to load trips.");
      })
      .finally(() => setLoading(false));
  }, [endpoint]);

  // 2) Visible = intersection of tripsRaw with current selection
  const visibleTrips = useMemo(
    () => tripsRaw.filter((t) => selection.has(t.id)),
    [tripsRaw, selection]
  );

  // 3) Toggle one trip in modal
  function toggleTrip(id) {
    setSelection((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  // 4) Open modal (refresh with ?all=1 to always show the full candidate list)
  const openModal = async () => {
    setModalOpen(true);
    try {
      const r = await fetch(endpoint + (endpoint.includes("?") ? "&all=1" : "?all=1"), {
        credentials: "same-origin",
      });
      const json = await r.json();
      // Keep current selection if server doesn't return selected field
      const hadSelection = selection.size > 0;
      seedFromPayload(json);
      if (hadSelection && (!json.selected || json.selected.length === 0)) {
        setSelection(new Set(Array.from(selection)));
      }
    } catch (e) {
      console.warn("Could not refresh all trips:", e);
    }
  };

  // 5) Save selection
  async function handleSave() {
    setSaving(true);
    setError("");
    try {
      const res = await fetch(updateEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRFToken(),
        },
        body: JSON.stringify({ trip_ids: Array.from(selection) }),
      });
      if (!res.ok) throw new Error(`Save failed (${res.status})`);

      setMessage("✅ Upcoming trips updated!");
      setTimeout(() => setMessage(""), 3000);
      setModalOpen(false);

      // Refresh the main list (respecting server's filtering)
      const r = await fetch(endpoint, { credentials: "same-origin" });
      const json = await r.json();
      seedFromPayload(json);
    } catch (err) {
      console.error(err);
      setError(err.message || "Failed to save selection.");
    } finally {
      setSaving(false);
    }
  }

  // 6) Bulk helpers
  const selectAll = () => setSelection(new Set(tripsRaw.map((t) => t.id)));
  const clearAll = () => setSelection(new Set());

  return (
    <div className="flex flex-col h-full">
      {/* Toast */}
      {message && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded shadow">
          {message}
        </div>
      )}

      {/* Header */}
      <div className="flex justify-between items-center mb-3">
        <h3 className="text-xl font-semibold text-gray-800">
          Upcoming Trips ({visibleTrips.length})
        </h3>
        {draftMode && (
          <button
            draggable={false}
            onMouseDown={(e) => e.stopPropagation()}
            onClick={openModal}
            className="text-sm font-medium text-[var(--soft-teal)] hover:underline"
          >
            Edit
          </button>
        )}
      </div>

      {/* Body */}
      {loading ? (
        <p className="text-sm text-gray-400">Loading…</p>
      ) : error ? (
        <p className="text-sm text-red-600">{error}</p>
      ) : visibleTrips.length === 0 ? (
        <p className="text-sm text-gray-500">No upcoming trips.</p>
      ) : (
        <ul className="space-y-2">
          {visibleTrips.map((t) => (
            <li
              key={t.id}
              className="flex justify-between items-center bg-white p-3 rounded-lg shadow-sm"
            >
              <span className="font-medium">{t.destination}</span>
              <span className="text-gray-500 text-sm">
                {fmtDate(t.start_date)} – {fmtDate(t.end_date)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {/* Modal */}
      {modalOpen && (
        <div
          className="fixed inset-0 bg-black bg-opacity-50 flex items-start justify-center z-50 overflow-auto"
          onClick={() => setModalOpen(false)}
        >
          <div
            className="bg-white rounded-lg shadow-lg w-full max-w-md max-h-[90vh] overflow-y-auto p-6 m-4"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal header */}
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Select Trips</h4>
              <button
                draggable={false}
                onMouseDown={(e) => e.stopPropagation()}
                onClick={() => setModalOpen(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ✕
              </button>
            </div>

            {/* Bulk actions */}
            <div className="flex justify-between items-center mb-3">
              <div className="flex gap-3">
                <button onClick={selectAll} className="text-sm underline">
                  Select all
                </button>
                <button onClick={clearAll} className="text-sm underline">
                  Clear all
                </button>
              </div>
              <span className="text-xs text-gray-500">
                Showing {tripsRaw.length} trips
              </span>
            </div>

            {/* Checklist */}
            <div className="space-y-2 mb-4">
              {tripsRaw.map((t) => (
                <label
                  key={t.id}
                  className="flex items-center space-x-2 cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={selection.has(t.id)}
                    onChange={() => toggleTrip(t.id)}
                    disabled={saving}
                    className="h-4 w-4"
                  />
                  <span>
                    {t.destination} ({fmtDate(t.start_date)} – {fmtDate(t.end_date)})
                  </span>
                </label>
              ))}
            </div>

            {/* Errors */}
            {error && <p className="text-sm text-red-600 mb-2">{error}</p>}

            {/* Actions */}
            <div className="flex justify-end space-x-2 border-t pt-4">
              <button
                draggable={false}
                onMouseDown={(e) => e.stopPropagation()}
                onClick={() => setModalOpen(false)}
                disabled={saving}
                className="px-4 py-2 border rounded hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                draggable={false}
                onMouseDown={(e) => e.stopPropagation()}
                onClick={handleSave}
                disabled={saving}
                className="px-4 py-2 bg-[var(--soft-teal)] text-white rounded hover:bg-teal-700"
              >
                {saving ? "Saving…" : "Save"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

UpcomingTripsWidget.propTypes = {
  endpoint: PropTypes.string,
  updateEndpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
