// frontend/src/components/Dashboard/widgets/FavoritesWidget.jsx

import React, { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";

/* ---------------- helpers ---------------- */
function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

function titleFromKey(k) {
  if (!k) return "";
  return k
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (m) => m.toUpperCase());
}

// Safe reorder utilities
function move(arr, from, to) {
  const next = [...arr];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

/* Normalize server payload to an internal structure:
   Server: { cities: ["Kyoto", "Lisbon"], coffee: [{name, url}], hotels: [{name, city}] }
   Internal: [{ key, label, items: [{name, city, url}] }]
*/
function normalizeFavorites(obj) {
  const out = [];
  if (!obj || typeof obj !== "object") return out;
  for (const [key, items] of Object.entries(obj)) {
    const normalizedItems = (items || []).map((v) => {
      if (typeof v === "string") return { name: v, city: "", url: "" };
      const name = v.name || v.title || "";
      return {
        name,
        city: v.city || v.note || "",
        url: v.url || "",
      };
    });
    out.push({ key, label: titleFromKey(key), items: normalizedItems });
  }
  // keep order stable by label asc if server doesn't define it
  return out.sort((a, b) => a.label.localeCompare(b.label));
}

// Convert internal back to server shape. We keep objects for consistency.
function denormalizeFavorites(list) {
  const out = {};
  (list || []).forEach(({ key, items }) => {
    out[key] = (items || []).map(({ name, city, url }) => {
      const obj = { name: name || "" };
      if (city) obj.city = city;
      if (url) obj.url = url;
      return obj;
    });
  });
  return out;
}

/* ---------------- component ---------------- */
export default function FavoritesWidget({
  endpoint = "/users/api/profile/favorites/",
  draftMode = true,
}) {
  // Display config
  const [layoutStyle, setLayoutStyle] = useState("pills"); // 'pills' | 'cards'
  const [showUrls, setShowUrls] = useState(true);
  const [showCategoryHeaders, setShowCategoryHeaders] = useState(true);
  const [maxPerCategory, setMaxPerCategory] = useState(8);

  // Data
  const [categories, setCategories] = useState([]); // [{key,label,items:[{name,city,url}]}]
  const [loading, setLoading] = useState(true);

  // Editor
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  // Load favorites from server
  useEffect(() => {
    setLoading(true);
    fetch(endpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data) => {
        // Accept either {favorites, config} or the raw favorites object
        const favs = data?.favorites || data || {};
        const cfg = data?.config || {};
        setCategories(normalizeFavorites(favs));
        if (cfg.layoutStyle) setLayoutStyle(cfg.layoutStyle);
        if (typeof cfg.showUrls === "boolean") setShowUrls(cfg.showUrls);
        if (typeof cfg.showCategoryHeaders === "boolean")
          setShowCategoryHeaders(cfg.showCategoryHeaders);
        if (Number.isFinite(cfg.maxPerCategory)) setMaxPerCategory(cfg.maxPerCategory);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [endpoint]);

  const previewData = useMemo(() => {
    // Limit items per category for the display
    return categories.map((c) => ({
      ...c,
      items: (c.items || []).slice(0, Math.max(1, maxPerCategory)),
    }));
  }, [categories, maxPerCategory]);

  /* ---------- editor actions ---------- */
  const addCategory = () => {
    // Create a unique key
    let base = "category";
    let idx = 1;
    const existing = new Set(categories.map((c) => c.key));
    while (existing.has(`${base}-${idx}`)) idx += 1;
    const key = `${base}-${idx}`;
    setCategories((prev) => [...prev, { key, label: "New Category", items: [] }]);
  };

  const removeCategory = (ci) => {
    setCategories((prev) => prev.filter((_, i) => i !== ci));
  };

  const renameCategory = (ci, newLabel) => {
    setCategories((prev) =>
      prev.map((c, i) => (i === ci ? { ...c, label: newLabel } : c))
    );
  };

  const setCategoryKey = (ci, newKey) => {
    setCategories((prev) =>
      prev.map((c, i) => (i === ci ? { ...c, key: newKey } : c))
    );
  };

  const moveCategoryUp = (ci) => {
    if (ci <= 0) return;
    setCategories((prev) => move(prev, ci, ci - 1));
  };

  const moveCategoryDown = (ci) => {
    if (ci >= categories.length - 1) return;
    setCategories((prev) => move(prev, ci, ci + 1));
  };

  const addItem = (ci) => {
    setCategories((prev) =>
      prev.map((c, i) =>
        i === ci ? { ...c, items: [...(c.items || []), { name: "", city: "", url: "" }] } : c
      )
    );
  };

  const removeItem = (ci, ii) => {
    setCategories((prev) =>
      prev.map((c, i) =>
        i === ci ? { ...c, items: (c.items || []).filter((_, j) => j !== ii) } : c
      )
    );
  };

  const updateItemField = (ci, ii, field, value) => {
    setCategories((prev) =>
      prev.map((c, i) =>
        i === ci
          ? {
              ...c,
              items: (c.items || []).map((it, j) =>
                j === ii ? { ...it, [field]: value } : it
              ),
            }
          : c
      )
    );
  };

  const moveItemUp = (ci, ii) => {
    setCategories((prev) =>
      prev.map((c, i) =>
        i === ci ? { ...c, items: move(c.items || [], ii, ii - 1) } : c
      )
    );
  };

  const moveItemDown = (ci, ii) => {
    setCategories((prev) =>
      prev.map((c, i) =>
        i === ci ? { ...c, items: move(c.items || [], ii, ii + 1) } : c
      )
    );
  };

  /* ---------- save ---------- */
  async function handleSave() {
    setSaving(true);
    try {
      const payload = {
        favorites: denormalizeFavorites(categories),
        config: {
          layoutStyle,
          showUrls,
          showCategoryHeaders,
          maxPerCategory,
        },
      };
      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
        body: JSON.stringify(payload),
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

  /* ---------- render ---------- */
  if (loading) {
    return <p className="text-sm text-gray-500">Loading favorites…</p>;
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xl font-semibold text-gray-800">Favorites</h3>
        {draftMode && (
          <button
            className="text-sm font-medium text-[var(--soft-teal)] hover:underline"
            onClick={() => setOpen(true)}
          >
            Edit
          </button>
        )}
      </div>

      {/* Toast */}
      {msg && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded shadow">
          {msg}
        </div>
      )}

      {/* Content */}
      {previewData.length === 0 ? (
        <p className="text-gray-500 text-sm">No favorites yet.</p>
      ) : (
        <div className="space-y-6">
          {previewData.map((cat) => (
            <section key={cat.key}>
              {showCategoryHeaders && (
                <h4 className="text-sm font-semibold text-gray-600 uppercase tracking-wide mb-2">
                  {cat.label || titleFromKey(cat.key)}
                </h4>
              )}

              {layoutStyle === "pills" ? (
                <div className="flex flex-wrap gap-2">
                  {cat.items.map((it, idx) => (
                    <a
                      key={`${cat.key}-${idx}`}
                      href={showUrls && it.url ? it.url : undefined}
                      target={showUrls && it.url ? "_blank" : undefined}
                      rel={showUrls && it.url ? "noopener noreferrer" : undefined}
                      className="px-3 py-1 rounded-full bg-[var(--soft-teal)]/15 text-[var(--charcoal-gray)] text-sm hover:bg-[var(--soft-teal)]/25"
                    >
                      {it.name}
                      {it.city ? <span className="text-gray-500"> — {it.city}</span> : null}
                    </a>
                  ))}
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {cat.items.map((it, idx) => (
                    <div
                      key={`${cat.key}-card-${idx}`}
                      className="bg-white border rounded-lg shadow-sm p-3"
                    >
                      <p className="font-medium text-gray-900">{it.name || "—"}</p>
                      {it.city && <p className="text-xs text-gray-500">{it.city}</p>}
                      {showUrls && it.url && (
                        <a
                          href={it.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-xs text-[var(--soft-teal)] hover:underline mt-1 inline-block break-all"
                        >
                          {it.url}
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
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
            className="bg-white rounded-lg shadow-xl w-full max-w-3xl max-h-[90vh] flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Sticky header */}
            <div className="px-5 py-3 border-b flex items-center justify-between">
              <h4 className="text-lg font-semibold">Favorites • Edit</h4>
              <button
                onClick={() => setOpen(false)}
                className="text-gray-500 hover:text-gray-700"
              >
                ✕
              </button>
            </div>

            {/* Scrollable body */}
            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-6">
              {/* Display options */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <label className="text-sm flex items-center gap-2">
                  <span>Layout:</span>
                  <select
                    value={layoutStyle}
                    onChange={(e) => setLayoutStyle(e.target.value)}
                    className="border rounded px-2 py-1 text-sm"
                  >
                    <option value="pills">Pills</option>
                    <option value="cards">Cards</option>
                  </select>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showUrls}
                    onChange={(e) => setShowUrls(e.target.checked)}
                  />
                  <span>Show links</span>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showCategoryHeaders}
                    onChange={(e) => setShowCategoryHeaders(e.target.checked)}
                  />
                  <span>Show headers</span>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <span>Max per group:</span>
                  <input
                    type="number"
                    min={1}
                    max={24}
                    value={maxPerCategory}
                    onChange={(e) =>
                      setMaxPerCategory(
                        Math.min(24, Math.max(1, Number(e.target.value) || 1))
                      )
                    }
                    className="w-20 border rounded px-2 py-1 text-sm"
                  />
                </label>
              </div>

              {/* Category controls */}
              <div className="flex items-center justify-between">
                <h5 className="text-sm font-semibold text-gray-700">Categories</h5>
                <button
                  className="px-3 py-1.5 text-sm bg-gray-100 border rounded hover:bg-gray-200"
                  onClick={addCategory}
                >
                  + Add Category
                </button>
              </div>

              {/* Category list */}
              <div className="space-y-5">
                {categories.length === 0 && (
                  <p className="text-sm text-gray-500">No categories yet.</p>
                )}

                {categories.map((cat, ci) => (
                  <div key={cat.key} className="border rounded-lg">
                    <div className="px-4 py-2 border-b bg-gray-50 flex items-center gap-2">
                      <input
                        type="text"
                        value={cat.label}
                        onChange={(e) => renameCategory(ci, e.target.value)}
                        placeholder="Category label (e.g., Cities, Coffee)"
                        className="flex-1 border rounded px-2 py-1 text-sm"
                      />
                      <input
                        type="text"
                        value={cat.key}
                        onChange={(e) => setCategoryKey(ci, e.target.value.trim())}
                        placeholder="key (used in API)"
                        className="w-40 border rounded px-2 py-1 text-xs"
                        title="API key used to save this category"
                      />
                      <div className="flex items-center gap-1">
                        <button
                          className="px-2 py-1 text-xs border rounded"
                          onClick={() => moveCategoryUp(ci)}
                          disabled={ci === 0}
                          title="Move up"
                        >
                          ↑
                        </button>
                        <button
                          className="px-2 py-1 text-xs border rounded"
                          onClick={() => moveCategoryDown(ci)}
                          disabled={ci === categories.length - 1}
                          title="Move down"
                        >
                          ↓
                        </button>
                        <button
                          className="px-2 py-1 text-xs border rounded text-red-600"
                          onClick={() => removeCategory(ci)}
                          title="Remove category"
                        >
                          Remove
                        </button>
                      </div>
                    </div>

                    {/* Items */}
                    <div className="p-4 space-y-3">
                      {(cat.items || []).map((it, ii) => (
                        <div
                          key={`${cat.key}-${ii}`}
                          className="grid grid-cols-1 md:grid-cols-12 gap-2 items-start"
                        >
                          <input
                            type="text"
                            value={it.name}
                            onChange={(e) =>
                              updateItemField(ci, ii, "name", e.target.value)
                            }
                            placeholder="Name (e.g., Kyoto / Verve Shibuya / The Hoxton)"
                            className="md:col-span-4 border rounded px-2 py-1 text-sm"
                          />
                          <input
                            type="text"
                            value={it.city}
                            onChange={(e) =>
                              updateItemField(ci, ii, "city", e.target.value)
                            }
                            placeholder="City / Note (optional)"
                            className="md:col-span-3 border rounded px-2 py-1 text-sm"
                          />
                          <input
                            type="url"
                            value={it.url}
                            onChange={(e) =>
                              updateItemField(ci, ii, "url", e.target.value)
                            }
                            placeholder="https://… (optional)"
                            className="md:col-span-4 border rounded px-2 py-1 text-sm"
                          />
                          <div className="md:col-span-1 flex gap-1 justify-end">
                            <button
                              className="px-2 py-1 text-xs border rounded"
                              onClick={() => moveItemUp(ci, ii)}
                              disabled={ii === 0}
                              title="Move up"
                            >
                              ↑
                            </button>
                            <button
                              className="px-2 py-1 text-xs border rounded"
                              onClick={() => moveItemDown(ci, ii)}
                              disabled={ii === (cat.items?.length || 0) - 1}
                              title="Move down"
                            >
                              ↓
                            </button>
                            <button
                              className="px-2 py-1 text-xs border rounded text-red-600"
                              onClick={() => removeItem(ci, ii)}
                              title="Remove"
                            >
                              ✕
                            </button>
                          </div>
                        </div>
                      ))}

                      <div className="pt-2">
                        <button
                          className="px-3 py-1.5 text-sm border rounded hover:bg-gray-50"
                          onClick={() => addItem(ci)}
                        >
                          + Add Item
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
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
                onClick={handleSave}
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

FavoritesWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};
