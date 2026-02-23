// frontend/src/components/Dashboard/widgets/HiddenGemsWidget.jsx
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

export default function HiddenGemsWidget({
  endpoint = "/users/api/profile/widgets-data/hidden_gems/",
  draftMode = true,
}) {
  const [gems, setGems] = useState([]);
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
        setGems(arr);
      })
      .catch(() => {});
    return () => (ignore = true);
  }, [endpoint]);

  function addRow() {
    setGems((prev) => [
      ...prev,
      { title: "", city: "", note: "", url: "", photoUrl: "", lat: "", lng: "" },
    ]);
  }
  function upd(i, field, value) {
    setGems((prev) => prev.map((g, idx) => (idx === i ? { ...g, [field]: value } : g)));
  }
  function del(i) {
    setGems((prev) => prev.filter((_, idx) => idx !== i));
  }
  function move(i, dir) {
    setGems((prev) => {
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
      const payload = gems.map((g) => ({
        title: g.title || "",
        city: g.city || "",
        note: g.note || "",
        url: g.url || "",
        photoUrl: g.photoUrl || "",
        // allow numeric or empty
        lat: g.lat === "" ? "" : Number(g.lat),
        lng: g.lng === "" ? "" : Number(g.lng),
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
        <h3 className="text-xl font-semibold">Hidden Gems</h3>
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

      {gems.length ? (
        <ul className="space-y-3">
          {gems.map((g, i) => (
            <li key={i} className="bg-white rounded shadow-sm p-3">
              <div className="flex gap-3">
                {g.photoUrl ? (
                  <img
                    src={g.photoUrl}
                    alt={g.title || "Gem photo"}
                    className="w-24 h-24 object-cover rounded"
                  />
                ) : null}
                <div className="flex-1">
                  <div className="font-medium">
                    {g.title || "Untitled"}{" "}
                    {g.city && <span className="text-gray-500">— {g.city}</span>}
                  </div>
                  {g.note && <div className="text-sm text-gray-600 mt-1">{g.note}</div>}
                  {g.url && (
                    <a
                      href={g.url}
                      className="text-sm text-[var(--soft-teal)] hover:underline mt-1 inline-block"
                      target="_blank"
                      rel="noreferrer"
                    >
                      More →
                    </a>
                  )}
                  {(g.lat || g.lng) && (
                    <div className="text-xs text-gray-400 mt-1">
                      {g.lat || "—"}, {g.lng || "—"}
                    </div>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-gray-500 text-sm">No gems yet.</p>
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
              <h4 className="text-lg font-semibold">Edit Hidden Gems</h4>
              <button
                className="text-gray-400 hover:text-gray-600"
                onClick={() => setOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className="space-y-3">
              {gems.map((g, i) => (
                <div key={i} className="grid grid-cols-12 gap-2 items-center">
                  <input
                    className="col-span-3 border rounded p-2"
                    placeholder="Title"
                    value={g.title || ""}
                    onChange={(e) => upd(i, "title", e.target.value)}
                  />
                  <input
                    className="col-span-2 border rounded p-2"
                    placeholder="City (optional)"
                    value={g.city || ""}
                    onChange={(e) => upd(i, "city", e.target.value)}
                  />
                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="Short note"
                    value={g.note || ""}
                    onChange={(e) => upd(i, "note", e.target.value)}
                  />
                  <div className="col-span-3 flex justify-end gap-1">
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

                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="Link (optional)"
                    value={g.url || ""}
                    onChange={(e) => upd(i, "url", e.target.value)}
                  />
                  <input
                    className="col-span-4 border rounded p-2"
                    placeholder="Photo URL (optional)"
                    value={g.photoUrl || ""}
                    onChange={(e) => upd(i, "photoUrl", e.target.value)}
                  />
                  <input
                    className="col-span-2 border rounded p-2"
                    placeholder="Lat"
                    value={g.lat ?? ""}
                    onChange={(e) => upd(i, "lat", e.target.value)}
                  />
                  <input
                    className="col-span-2 border rounded p-2"
                    placeholder="Lng"
                    value={g.lng ?? ""}
                    onChange={(e) => upd(i, "lng", e.target.value)}
                  />
                </div>
              ))}

              <button className="px-3 py-2 border rounded mt-1" onClick={addRow}>
                + Add gem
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

HiddenGemsWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
