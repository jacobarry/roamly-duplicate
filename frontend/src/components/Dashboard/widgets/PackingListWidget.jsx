// frontend/src/components/Dashboard/widgets/PackingListsWidget.jsx
import React, { useEffect, useMemo, useState } from "react";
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
 * {
 *   "always": ["Compact umbrella","Water bottle"],
 *   "winter_japan": ["Heattech base layer","Yaktrax"]
 * }
 */
export default function PackingListsWidget({
  endpoint = "/users/api/profile/widgets-data/packing_kits/",
  draftMode = true,
}) {
  const [kits, setKits] = useState({});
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
        const obj = v && typeof v === "object" && !Array.isArray(v) ? v : {};
        // ensure arrays
        const normalized = Object.fromEntries(
          Object.entries(obj).map(([k, arr]) => [k, Array.isArray(arr) ? arr : []])
        );
        setKits(normalized);
      })
      .catch(() => {});
    return () => (ignore = true);
  }, [endpoint]);

  const sections = useMemo(() => Object.keys(kits), [kits]);

  function addSection() {
    let base = "kit";
    let i = 1;
    while (kits[`${base}_${i}`]) i++;
    const key = `${base}_${i}`;
    setKits((prev) => ({ ...prev, [key]: [] }));
  }
  function renameSection(oldKey, newKey) {
    if (!newKey || newKey === oldKey || kits[newKey]) return;
    setKits((prev) => {
      const { [oldKey]: val, ...rest } = prev;
      return { ...rest, [newKey]: val };
    });
  }
  function delSection(key) {
    setKits((prev) => {
      const next = { ...prev };
      delete next[key];
      return next;
    });
  }
  function addItem(key) {
    setKits((prev) => ({ ...prev, [key]: [...(prev[key] || []), ""] }));
  }
  function updItem(key, idx, val) {
    setKits((prev) => ({
      ...prev,
      [key]: prev[key].map((x, i) => (i === idx ? val : x)),
    }));
  }
  function delItem(key, idx) {
    setKits((prev) => ({
      ...prev,
      [key]: prev[key].filter((_, i) => i !== idx),
    }));
  }
  function moveItem(key, idx, dir) {
    setKits((prev) => {
      const arr = [...(prev[key] || [])];
      const j = idx + dir;
      if (j < 0 || j >= arr.length) return prev;
      [arr[idx], arr[j]] = [arr[j], arr[idx]];
      return { ...prev, [key]: arr };
    });
  }

  function downloadTxt() {
    const lines = [];
    const label = (k) =>
      k === "always" ? "Always bring" : k.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());
    sections.forEach((k) => {
      lines.push(`# ${label(k)}`);
      (kits[k] || []).forEach((item) => lines.push(`- [ ] ${item}`));
      lines.push(""); // blank line
    });
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "packing-lists.txt";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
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
        body: JSON.stringify(kits),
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
        <h3 className="text-xl font-semibold">Packing Lists</h3>
        <div className="flex items-center gap-3">
          <button
            className="text-sm underline"
            onClick={downloadTxt}
            draggable={false}
            title="Download as .txt"
          >
            Download
          </button>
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
      </div>

      {/* Public view */}
      {sections.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sections.map((key) => (
            <div key={key} className="bg-white rounded shadow-sm p-3">
              <h4 className="text-sm font-semibold text-gray-600 mb-2">
                {key === "always"
                  ? "Always bring"
                  : key.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase())}
              </h4>
              {(kits[key] || []).length ? (
                <ul className="space-y-1">
                  {kits[key].map((item, i) => (
                    <li key={`${key}-${i}`} className="text-sm flex items-center gap-2">
                      <span className="inline-block w-3 h-3 border rounded-sm" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-gray-500 text-sm">No items.</p>
              )}
            </div>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 text-sm">No kits yet.</p>
      )}

      {/* Editor modal */}
      {open && (
        <div
          className="fixed inset-0 bg-black/50 z-50 flex items-start justify-center"
          onClick={() => setOpen(false)}
        >
          <div
            className="bg-white rounded-lg w-full max-w-6xl m-4 p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Edit Packing Lists</h4>
              <button className="text-gray-400 hover:text-gray-600" onClick={() => setOpen(false)}>
                ✕
              </button>
            </div>

            <div className="mb-4">
              <button className="px-3 py-2 border rounded" onClick={addSection}>
                + Add kit
              </button>
            </div>

            <div className="space-y-4">
              {sections.map((key) => (
                <div key={key} className="border rounded-lg p-3">
                  <div className="flex items-center gap-2 mb-3">
                    <input
                      className="border rounded p-2 flex-1"
                      value={key}
                      onChange={(e) => renameSection(key, e.target.value.trim())}
                    />
                    <button className="px-2 py-1 border rounded text-xs" onClick={() => delSection(key)}>
                      Delete kit
                    </button>
                  </div>

                  <div className="space-y-2">
                    {(kits[key] || []).map((val, idx) => (
                      <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                        <input
                          className="col-span-9 border rounded p-2"
                          placeholder="Item"
                          value={val}
                          onChange={(e) => updItem(key, idx, e.target.value)}
                        />
                        <div className="col-span-3 flex justify-end gap-1">
                          <button
                            className="px-2 py-1 border rounded text-xs"
                            onClick={() => moveItem(key, idx, -1)}
                          >
                            ↑
                          </button>
                          <button
                            className="px-2 py-1 border rounded text-xs"
                            onClick={() => moveItem(key, idx, +1)}
                          >
                            ↓
                          </button>
                          <button
                            className="px-2 py-1 border rounded text-xs"
                            onClick={() => delItem(key, idx)}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    ))}

                    <button className="px-3 py-2 border rounded mt-1" onClick={() => addItem(key)}>
                      + Add item
                    </button>
                  </div>
                </div>
              ))}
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

PackingListsWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
