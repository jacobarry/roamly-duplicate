// frontend/src/components/Dashboard/widgets/BucketListWidget.jsx
import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";

function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

export default function BucketListWidget({
  endpoint = "/users/api/profile/widgets-data/bucketlist/",
  draftMode = true,
}) {
  const [items, setItems] = useState([]);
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
        setItems(arr);
      })
      .catch(() => {});
    return () => (ignore = true);
  }, [endpoint]);

  function addRow() {
    setItems((prev) => [...prev, ""]);
  }
  function upd(i, val) {
    setItems((prev) => prev.map((x, idx) => (idx === i ? val : x)));
  }
  function del(i) {
    setItems((prev) => prev.filter((_, idx) => idx !== i));
  }
  function move(i, dir) {
    setItems((prev) => {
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
      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRF(),
        },
        body: JSON.stringify(items),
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
        <h3 className="text-xl font-semibold">Bucket List</h3>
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

      {items.length ? (
        <div className="flex flex-wrap gap-2">
          {items.map((x, i) => (
            <span key={`${x}-${i}`} className="px-3 py-1 bg-gray-200 rounded-full text-sm">
              {x}
            </span>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 text-sm">No items yet.</p>
      )}

      {open && (
        <div
          className="fixed inset-0 bg-black/50 z-50 flex items-start justify-center"
          onClick={() => setOpen(false)}
        >
          <div
            className="bg-white rounded-lg w-full max-w-2xl m-4 p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Edit Bucket List</h4>
              <button
                className="text-gray-400 hover:text-gray-600"
                onClick={() => setOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="space-y-2">
              {items.map((val, i) => (
                <div key={i} className="grid grid-cols-12 gap-2 items-center">
                  <input
                    className="col-span-8 border rounded p-2"
                    placeholder="Destination or experience"
                    value={val}
                    onChange={(e) => upd(i, e.target.value)}
                  />
                  <div className="col-span-4 flex justify-end gap-1">
                    <button
                      className="px-2 py-1 border rounded text-xs"
                      onClick={() => move(i, -1)}
                      title="Move up"
                    >
                      ↑
                    </button>
                    <button
                      className="px-2 py-1 border rounded text-xs"
                      onClick={() => move(i, +1)}
                      title="Move down"
                    >
                      ↓
                    </button>
                    <button
                      className="px-2 py-1 border rounded text-xs"
                      onClick={() => del(i)}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))}
              <button className="px-3 py-2 border rounded mt-1" onClick={addRow}>
                + Add item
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

BucketListWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
