// frontend/src/components/Dashboard/widgets/MyInsightsWidget.jsx
import React, { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";

// CSRF helper
function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

/**
 * Expected GET payload from /users/api/profile/insights/:
 * [
 *   { id, title, excerpt, created_at, url, imageUrl? }
 * ]
 *
 * POST /users/api/profile/insights/update/ accepts:
 * { visible_ids: [ids], max_items: number, show_dates: boolean }
 */
export default function MyInsightsWidget({
  endpoint = "/users/api/profile/insights/",
  updateEndpoint = "/users/api/profile/insights/update/",
  defaultMax = 6,
  draftMode = true,
}) {
  const [all, setAll] = useState([]);
  const [visibleIds, setVisibleIds] = useState(new Set());
  const [maxItems, setMaxItems] = useState(defaultMax);
  const [showDates, setShowDates] = useState(true);

  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  // Load insights
  useEffect(() => {
    fetch(endpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((rows) => {
        const sorted = (Array.isArray(rows) ? rows : []).sort((a, b) => {
          const ta = Date.parse(a.created_at || "") || 0;
          const tb = Date.parse(b.created_at || "") || 0;
          return tb - ta;
        });
        setAll(sorted);
        setVisibleIds(new Set(sorted.map((i) => i.id)));
      })
      .catch(console.error);
  }, [endpoint]);

  const visible = useMemo(() => {
    const chosen = all.filter((i) => visibleIds.has(i.id));
    return chosen.slice(0, maxItems);
  }, [all, visibleIds, maxItems]);

  function toggle(id) {
    setVisibleIds((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  async function save() {
    setSaving(true);
    try {
      const res = await fetch(updateEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
        body: JSON.stringify({
          visible_ids: Array.from(visibleIds),
          max_items: maxItems,
          show_dates: showDates,
        }),
      });
      if (!res.ok) throw new Error(`Save failed (${res.status})`);
      setMsg("Saved!");
      setTimeout(() => setMsg(""), 2000);
      setOpen(false);
    } catch (e) {
      alert(e.message || "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xl font-semibold text-gray-800">My Insights</h3>
        {draftMode && (
          <button
            className="text-sm font-medium text-[var(--soft-teal)] hover:underline"
            onClick={() => setOpen(true)}
          >
            Edit
          </button>
        )}
      </div>

      {/* Success toast */}
      {msg && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded shadow">
          {msg}
        </div>
      )}

      {/* Content */}
      {visible.length === 0 ? (
        <p className="text-gray-500 text-sm">No insights yet.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {visible.map((ins) => (
            <a
              key={ins.id}
              href={ins.url || "#"}
              className="block bg-white rounded-lg border shadow-sm hover:shadow-md overflow-hidden"
            >
              {ins.imageUrl && (
                <img
                  src={ins.imageUrl}
                  alt={ins.title}
                  className="w-full h-36 object-cover"
                />
              )}
              <div className="p-4">
                <h4 className="font-semibold text-gray-900 line-clamp-2">
                  {ins.title}
                </h4>
                {showDates && (
                  <p className="text-xs text-gray-500 mt-1">
                    {ins.created_at
                      ? new Date(ins.created_at).toLocaleDateString()
                      : ""}
                  </p>
                )}
                {ins.excerpt && (
                  <p className="text-sm text-gray-700 mt-2 line-clamp-3">
                    {ins.excerpt}
                  </p>
                )}
              </div>
            </a>
          ))}
        </div>
      )}

      {/* Editor Modal (scrollable) */}
      {open && (
        <div
          className="fixed inset-0 z-50 bg-black/40 flex items-start justify-center p-4"
          onClick={() => setOpen(false)}
        >
          <div
            className="bg-white rounded-lg shadow-xl w-full max-w-2xl max-h-[90vh] flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Sticky header */}
            <div className="px-5 py-3 border-b flex items-center justify-between">
              <h4 className="text-lg font-semibold">My Insights • Display Settings</h4>
              <button
                onClick={() => setOpen(false)}
                className="text-gray-500 hover:text-gray-700"
              >
                ✕
              </button>
            </div>

            {/* Scrollable body */}
            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
              {/* Options */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showDates}
                    onChange={(e) => setShowDates(e.target.checked)}
                  />
                  <span className="text-sm">Show dates</span>
                </label>

                <label className="flex items-center gap-2">
                  <span className="text-sm">Max items:</span>
                  <input
                    type="number"
                    min={1}
                    max={12}
                    value={maxItems}
                    onChange={(e) => setMaxItems(Math.min(12, Math.max(1, Number(e.target.value) || 1)))}
                    className="w-20 border rounded px-2 py-1 text-sm"
                  />
                </label>
              </div>

              {/* Checklist */}
              <div>
                <p className="text-sm font-medium mb-2">Choose insights to show</p>
                <div className="space-y-2">
                  {all.length ? (
                    all.map((ins) => (
                      <label key={ins.id} className="flex items-start gap-2">
                        <input
                          type="checkbox"
                          checked={visibleIds.has(ins.id)}
                          onChange={() => toggle(ins.id)}
                          className="mt-1"
                          disabled={saving}
                        />
                        <div>
                          <p className="text-sm font-medium">{ins.title}</p>
                          {ins.created_at && (
                            <p className="text-xs text-gray-500">
                              {new Date(ins.created_at).toLocaleString()}
                            </p>
                          )}
                          {ins.excerpt && (
                            <p className="text-xs text-gray-600 line-clamp-2">
                              {ins.excerpt}
                            </p>
                          )}
                        </div>
                      </label>
                    ))
                  ) : (
                    <p className="text-sm text-gray-500">No insights found.</p>
                  )}
                </div>
              </div>
            </div>

            {/* Sticky footer */}
            <div className="px-5 py-3 border-t flex items-center justify-end gap-2">
              <button
                className="px-3 py-1.5 border rounded"
                onClick={() => setOpen(false)}
                disabled={saving}
              >
                Cancel
              </button>
              <button
                className="px-4 py-1.5 bg-[var(--soft-teal)] text-white rounded disabled:opacity-50"
                onClick={save}
                disabled={saving}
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

MyInsightsWidget.propTypes = {
  endpoint:       PropTypes.string,
  updateEndpoint: PropTypes.string,
  defaultMax:     PropTypes.number,
  draftMode:      PropTypes.bool,
};
