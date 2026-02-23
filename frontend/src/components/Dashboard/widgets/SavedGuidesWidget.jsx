// frontend/src/components/Dashboard/widgets/SavedGuidesWidget.jsx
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

export default function SavedGuidesWidget({
  /* If parent passes an array of guides, we’ll use it. Otherwise we’ll fetch. */
  savedGuides: savedGuidesProp,
  endpoint = "/users/api/profile/saved-guides/",
  updateEndpoint = "/users/api/profile/saved-guides/update/",
  draftMode = true,
  emptyStateText = "No saved guides yet.",
}) {
  const [guides, setGuides] = useState([]);           // full list of available guides (cards)
  const [selectedIds, setSelectedIds] = useState(new Set()); // which guides are visible
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(!Array.isArray(savedGuidesProp));
  const [error, setError] = useState("");

  // Helper to normalize input (supports array OR {items, selected})
  const seedFromPayload = (payload) => {
    if (Array.isArray(payload)) {
      setGuides(payload);
      setSelectedIds(new Set(payload.map((g) => g.id)));
    } else if (payload && Array.isArray(payload.items)) {
      setGuides(payload.items);
      const sel = payload.selected && payload.selected.length
        ? new Set(payload.selected)
        : new Set(payload.items.map((g) => g.id));
      setSelectedIds(sel);
    } else {
      setGuides([]);
      setSelectedIds(new Set());
    }
  };

  // 1) Seed from parent if provided; otherwise fetch once
  useEffect(() => {
    if (Array.isArray(savedGuidesProp) || (savedGuidesProp && savedGuidesProp.items)) {
      seedFromPayload(savedGuidesProp);
      setLoading(false);
    } else {
      // fetch our own
      setLoading(true);
      fetch(endpoint, { credentials: "same-origin" })
        .then((r) => r.json())
        .then(seedFromPayload)
        .catch((err) => {
          console.error(err);
          setError("Failed to load saved guides.");
        })
        .finally(() => setLoading(false));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint, savedGuidesProp]);

  // 2) Visible items = those selected
  const visibleGuides = useMemo(
    () => guides.filter((g) => selectedIds.has(g.id)),
    [guides, selectedIds]
  );

  // 3) Toggle one guide
  const toggleSelect = (id) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  // 4) Open modal (optionally refresh full list to be safe)
  const openModal = async () => {
    setModalOpen(true);
    try {
      const r = await fetch(endpoint + (endpoint.includes("?") ? "&all=1" : "?all=1"), {
        credentials: "same-origin",
      });
      const json = await r.json();
      // Preserve current selection if server returned none
      const hadSelection = selectedIds.size > 0;
      seedFromPayload(json);
      if (hadSelection && (!json.selected || json.selected.length === 0)) {
        // Reapply local selection on top of refreshed items
        setSelectedIds(new Set(Array.from(selectedIds)));
      }
    } catch (e) {
      // If refresh fails, keep current list; show a soft error
      console.warn("Could not refresh saved guides:", e);
    }
  };

  // 5) Persist selected IDs to server
  const handleSave = async () => {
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
        body: JSON.stringify({ guide_ids: Array.from(selectedIds) }),
      });
      if (!res.ok) throw new Error(`Save failed (${res.status})`);
      setMessage("Saved guides updated!");
      setTimeout(() => setMessage(""), 3000);
      setModalOpen(false);
    } catch (err) {
      console.error(err);
      setError(err.message || "Failed to save selection.");
    } finally {
      setSaving(false);
    }
  };

  // 6) Bulk select helpers
  const selectAll = () => setSelectedIds(new Set(guides.map((g) => g.id)));
  const clearAll = () => setSelectedIds(new Set());

  return (
    <div className="flex flex-col h-full">
      {/* Toast */}
      {message && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded shadow">
          {message}
        </div>
      )}

      {/* Header */}
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-xl font-semibold text-gray-800">Saved Guides</h3>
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

      {/* Content */}
      {loading ? (
        <p className="text-sm text-gray-400">Loading…</p>
      ) : error ? (
        <p className="text-sm text-red-600">{error}</p>
      ) : visibleGuides.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-4">
          {visibleGuides.map((g) => (
            <a
              key={g.id}
              href={`/guides/${g.id}/`}
              className="block bg-white rounded-lg shadow hover:shadow-md overflow-hidden"
            >
              {g.imageUrl && (
                <img
                  src={g.imageUrl}
                  alt={g.title}
                  className="w-full h-40 object-cover"
                />
              )}
              <div className="p-4">
                <p className="font-medium text-gray-900">{g.title}</p>
                {g.saved_at && (
                  <p className="mt-1 text-gray-500 text-sm">Saved: {g.saved_at}</p>
                )}
              </div>
            </a>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 mb-4">{emptyStateText}</p>
      )}

      {/* Modal */}
      {modalOpen && (
        <div
          className="fixed inset-0 bg-black bg-opacity-50 flex items-start justify-center z-50 overflow-auto"
          onClick={() => setModalOpen(false)}
        >
          <div
            className="bg-white rounded-lg shadow-lg w-full max-w-lg max-h-[90vh] overflow-y-auto p-6 m-4"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal header */}
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Select Guides to Show</h4>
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
                Showing {guides.length} guides
              </span>
            </div>

            {/* Checklist */}
            <div className="space-y-2 mb-4">
              {guides.map((g) => (
                <label key={g.id} className="flex items-center space-x-2">
                  <input
                    type="checkbox"
                    checked={selectedIds.has(g.id)}
                    onChange={() => toggleSelect(g.id)}
                    disabled={saving}
                    className="h-4 w-4"
                  />
                  <span>{g.title}</span>
                </label>
              ))}
            </div>

            {/* Errors */}
            {error && <p className="text-sm text-red-600 mb-2">{error}</p>}

            {/* Modal actions */}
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

SavedGuidesWidget.propTypes = {
  savedGuides: PropTypes.oneOfType([
    PropTypes.arrayOf(
      PropTypes.shape({
        id: PropTypes.number.isRequired,
        title: PropTypes.string.isRequired,
        saved_at: PropTypes.string,
        imageUrl: PropTypes.string,
      })
    ),
    PropTypes.shape({
      items: PropTypes.arrayOf(
        PropTypes.shape({
          id: PropTypes.number.isRequired,
          title: PropTypes.string.isRequired,
          saved_at: PropTypes.string,
          imageUrl: PropTypes.string,
        })
      ),
      selected: PropTypes.arrayOf(PropTypes.number),
    }),
  ]),
  endpoint: PropTypes.string,
  updateEndpoint: PropTypes.string,
  draftMode: PropTypes.bool,
  emptyStateText: PropTypes.string,
};
