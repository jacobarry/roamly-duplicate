// frontend/src/components/Dashboard/widgets/GearWidget.jsx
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

/**
 * Data shape (GET/POST):
 * [
 *   {"category":"camera","item":"Sony a7C II + 35mm","note":"Small & light","url":"https://..."},
 *   {"category":"drone","item":"DJI Mini 4 Pro","note":""}
 * ]
 */
export default function GearWidget({
  endpoint = "/users/api/profile/widgets-data/gear/",
  draftMode = true,
}) {
  const [gear, setGear] = useState([]);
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
        setGear(
          arr.map((g) => ({
            category: g?.category || "",
            item: g?.item || "",
            note: g?.note || "",
            url: g?.url || "",
          }))
        );
      })
      .catch(() => {});
    return () => (ignore = true);
  }, [endpoint]);

  function addRow() {
    setGear((prev) => [...prev, { category: "", item: "", note: "", url: "" }]);
  }
  function upd(i, patch) {
    setGear((prev) => prev.map((g, idx) => (idx === i ? { ...g, ...patch } : g)));
  }
  function del(i) {
    setGear((prev) => prev.filter((_, idx) => idx !== i));
  }
  function move(i, dir) {
    setGear((prev) => {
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
      const payload = gear.map((g) => ({
        category: (g.category || "").trim(),
        item: (g.item || "").trim(),
        note: (g.note || "").trim(),
        url: (g.url || "").trim(),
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

  // Group by category for display
  const grouped = gear.reduce((acc, g) => {
    const k = g.category || "other";
    acc[k] = acc[k] || [];
    acc[k].push(g);
    return acc;
  }, {});

  const orderedCats = Object.keys(grouped).sort((a, b) => a.localeCompare(b));

  return (
    <div className="flex flex-col h-full">
      {msg && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-3 py-2 rounded shadow">
          {msg}
        </div>
      )}

      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xl font-semibold">Gear Loadout</h3>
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

      {orderedCats.length ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {orderedCats.map((cat) => (
            <div key={cat} className="bg-white rounded shadow-sm p-3">
              <h4 className="text-sm font-semibold text-gray-600 mb-2">
                {cat.charAt(0).toUpperCase() + cat.slice(1)}
              </h4>
              <ul className="space-y-2">
                {grouped[cat].map((g, i) => (
                  <li key={`${cat}-${i}`} className="text-sm">
                    <div className="font-medium">
                      {g.url ? (
                        <a
                          href={g.url}
                          className="text-[var(--soft-teal)] hover:underline"
                          target="_blank"
                          rel="noreferrer"
                        >
                          {g.item || "—"}
                        </a>
                      ) : (
                        g.item || "—"
                      )}
                    </div>
                    {g.note && <div className="text-gray-600">{g.note}</div>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-gray-500 text-sm">No gear added yet.</p>
      )}

      {open && (
        <div
          className="fixed inset-0 bg-black/50 z-50 flex items-start justify-center"
          onClick={() => setOpen(false)}
        >
          <div
            className="bg-white rounded-lg w-full max-w-5xl m-4 p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Edit Gear</h4>
              <button className="text-gray-400 hover:text-gray-600" onClick={() => setOpen(false)}>
                ✕
              </button>
            </div>

            <div className="space-y-2">
              {gear.map((g, i) => (
                <div key={i} className="grid grid-cols-12 gap-2 items-center">
                  <input
                    className="col-span-2 border rounded p-2"
                    placeholder="Category (e.g., camera)"
                    value={g.category}
                    onChange={(e) => upd(i, { category: e.target.value })}
                  />
                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="Item"
                    value={g.item}
                    onChange={(e) => upd(i, { item: e.target.value })}
                  />
                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="One-line rationale (optional)"
                    value={g.note}
                    onChange={(e) => upd(i, { note: e.target.value })}
                  />
                  <div className="col-span-2 flex justify-end gap-1">
                    <input
                      className="border rounded p-2 w-full"
                      placeholder="Link (optional)"
                      value={g.url}
                      onChange={(e) => upd(i, { url: e.target.value })}
                    />
                  </div>
                  <div className="col-span-12 flex justify-end gap-1">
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
                + Add gear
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

GearWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
