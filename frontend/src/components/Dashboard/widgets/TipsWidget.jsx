// frontend/src/components/Dashboard/widgets/TipsWidget.jsx
import React, { useEffect, useState, useMemo } from "react";
import PropTypes from "prop-types";

function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

/**
 * Data shape (GET/POST):
 * [
 *   { "text":"Buy IC card on arrival", "tags":["transport","Japan"], "pinned": true },
 *   { "text":"Avoid taxis in rush hour", "tags":["transport"], "pinned": false }
 * ]
 */
export default function TipsWidget({
  endpoint = "/users/api/profile/widgets-data/tips/",
  draftMode = true,
}) {
  const [tips, setTips] = useState([]);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    let ignore = false;
    fetch(endpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((v) => {
        if (ignore) return;
        const arr = Array.isArray(v) ? v : Array.isArray(v?.items) ? v.items : [];
        setTips(
          arr.map((t) => ({
            text: t?.text || "",
            tags: Array.isArray(t?.tags) ? t.tags : [],
            pinned: !!t?.pinned,
          }))
        );
      })
      .catch(() => {});
    return () => (ignore = true);
  }, [endpoint]);

  const sorted = useMemo(() => {
    // Pinned to top, then by text
    return [...tips].sort((a, b) => {
      if (a.pinned && !b.pinned) return -1;
      if (!a.pinned && b.pinned) return 1;
      return (a.text || "").localeCompare(b.text || "");
    });
  }, [tips]);

  function addRow() {
    setTips((prev) => [...prev, { text: "", tags: [], pinned: false }]);
  }
  function upd(i, patch) {
    setTips((prev) => prev.map((t, idx) => (idx === i ? { ...t, ...patch } : t)));
  }
  function del(i) {
    setTips((prev) => prev.filter((_, idx) => idx !== i));
  }
  function move(i, dir) {
    setTips((prev) => {
      const next = [...prev];
      const j = i + dir;
      if (j < 0 || j >= next.length) return next;
      [next[i], next[j]] = [next[j], next[i]];
      return next;
    });
  }

  async function save() {
    setSaving(true);
    setErr("");
    try {
      const payload = tips.map((t) => ({
        text: (t.text || "").trim(),
        tags: (t.tags || []).map((s) => String(s).trim()).filter(Boolean),
        pinned: !!t.pinned,
      }));
      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRF(),
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`Save failed (${res.status})`);
      setOpen(false);
      setMsg("Saved!");
      setTimeout(() => setMsg(""), 2200);
    } catch (e) {
      setErr(e.message || "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col h-full">
      {msg && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-3 py-2 rounded shadow">
          {msg}
        </div>
      )}

      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xl font-semibold">Tips & Do/Don’t</h3>
        {draftMode && (
          <button
            className="text-sm text-[var(--soft-teal)] hover:underline"
            onClick={() => setOpen(true)}
            draggable={false}
          >
            Edit
          </button>
        )}
      </div>

      {sorted.length ? (
        <ul className="space-y-2">
          {sorted.map((t, i) => (
            <li key={i} className="bg-white rounded shadow-sm p-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="text-sm text-gray-800">
                    {t.pinned && <span className="mr-2 text-yellow-600">★</span>}
                    {t.text || "—"}
                  </div>
                  {t.tags?.length ? (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {t.tags.map((tag, j) => (
                        <span
                          key={`${i}-${j}`}
                          className="px-2 py-0.5 rounded-full bg-gray-200 text-xs text-gray-700"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-gray-500 text-sm">No tips yet.</p>
      )}

      {open && (
        <div
          className="fixed inset-0 bg-black/50 z-50 flex items-start justify-center"
          onClick={() => setOpen(false)}
        >
          <div
            className="bg-white rounded-lg w-full max-w-4xl m-4 p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Edit Tips</h4>
              <button className="text-gray-400 hover:text-gray-600" onClick={() => setOpen(false)}>
                ✕
              </button>
            </div>

            <div className="space-y-2">
              {tips.map((t, i) => (
                <div key={i} className="grid grid-cols-12 gap-2 items-start">
                  <textarea
                    className="col-span-6 border rounded p-2"
                    placeholder="Tip text…"
                    rows={2}
                    value={t.text}
                    onChange={(e) => upd(i, { text: e.target.value })}
                  />
                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="Tags (comma-separated)"
                    value={(t.tags || []).join(", ")}
                    onChange={(e) =>
                      upd(i, {
                        tags: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      })
                    }
                  />
                  <div className="col-span-2 flex justify-end gap-1">
                    <label className="text-xs flex items-center gap-1 mr-auto">
                      <input
                        type="checkbox"
                        checked={!!t.pinned}
                        onChange={(e) => upd(i, { pinned: e.target.checked })}
                      />
                      Pinned
                    </label>
                    <button className="px-2 py-1 border rounded text-xs" onClick={() => move(i, -1)}>
                      ↑
                    </button>
                    <button className="px-2 py-1 border rounded text-xs" onClick={() => move(i, +1)}>
                      ↓
                    </button>
                    <button className="px-2 py-1 border rounded text-xs" onClick={() => del(i)}>
                      Delete
                    </button>
                  </div>
                </div>
              ))}
              <button className="px-3 py-2 border rounded mt-1" onClick={addRow}>
                + Add tip
              </button>
            </div>

            {err && <p className="text-sm text-red-600 mt-3">{err}</p>}

            <div className="flex justify-end gap-2 mt-5">
              <button className="px-4 py-2 border rounded" onClick={() => setOpen(false)}>
                Cancel
              </button>
              <button
                className="px-4 py-2 bg-[var(--soft-teal)] text-white rounded"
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

TipsWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
