// frontend/src/components/Dashboard/widgets/AskMeAboutWidget.jsx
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

function move(arr, from, to) {
  const next = [...arr];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

/** Normalize server payload.
 * Accepts:
 *   - { topics: ["Japan rail passes", ...], config: {...} }
 *   - { topics: [{ title, blurb?, icon? }, ...], config: {...} }
 *   - Or a bare array (legacy)
 */
function normalizeTopics(payload) {
  const base = Array.isArray(payload?.topics) ? payload.topics : Array.isArray(payload) ? payload : [];
  return base.map((t, idx) => {
    if (typeof t === "string") return { title: t, blurb: "", icon: "" };
    return {
      title: t?.title || "",
      blurb: t?.blurb || "",
      icon:  t?.icon  || "",
    };
  });
}

/* ---------------- component ---------------- */
export default function AskMeAboutWidget({
  endpoint = "/users/api/profile/topics/",
  draftMode = true,
  defaultLayout = "chips", // "chips" | "list" | "cards"
  defaultShowBlurb = true,
  defaultShowAskButtons = true,
  defaultMaxItems = 12,
  defaultCtaLabel = "Ask",
  defaultContactUrl = "/contact",
  openContactInNewTab = false,
}) {
  // Display config
  const [layout, setLayout] = useState(defaultLayout);
  const [showBlurb, setShowBlurb] = useState(defaultShowBlurb);
  const [showAskButtons, setShowAskButtons] = useState(defaultShowAskButtons);
  const [maxItems, setMaxItems] = useState(defaultMaxItems);
  const [ctaLabel, setCtaLabel] = useState(defaultCtaLabel);
  const [contactUrl, setContactUrl] = useState(defaultContactUrl);

  // Data
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(true);

  // UI state
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  // Load
  useEffect(() => {
    setLoading(true);
    fetch(endpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data) => {
        setTopics(normalizeTopics(data));
        const cfg = data?.config || {};
        if (cfg.layout) setLayout(cfg.layout);
        if (typeof cfg.showBlurb === "boolean") setShowBlurb(cfg.showBlurb);
        if (typeof cfg.showAskButtons === "boolean") setShowAskButtons(cfg.showAskButtons);
        if (Number.isFinite(cfg.maxItems)) setMaxItems(cfg.maxItems);
        if (typeof cfg.ctaLabel === "string") setCtaLabel(cfg.ctaLabel);
        if (typeof cfg.contactUrl === "string") setContactUrl(cfg.contactUrl);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [endpoint]);

  const preview = useMemo(
    () => (topics || []).slice(0, Math.max(1, maxItems)),
    [topics, maxItems]
  );

  function topicHref(title) {
    const q = encodeURIComponent(title || "");
    const url = contactUrl || "/contact";
    return `${url}${url.includes("?") ? "&" : "?"}topic=${q}`;
  }

  // editor actions
  const addTopic = () => {
    setTopics((prev) => [...prev, { title: "", blurb: "", icon: "" }]);
  };
  const removeTopic = (i) => {
    setTopics((prev) => prev.filter((_, idx) => idx !== i));
  };
  const updateField = (i, field, value) => {
    setTopics((prev) =>
      prev.map((t, idx) => (idx === i ? { ...t, [field]: value } : t))
    );
  };
  const moveUp = (i) => i > 0 && setTopics((prev) => move(prev, i, i - 1));
  const moveDown = (i) =>
    i < topics.length - 1 && setTopics((prev) => move(prev, i, i + 1));

  async function save() {
    setSaving(true);
    try {
      const payload = {
        topics: topics.map((t) => ({
          title: t.title || "",
          blurb: t.blurb || "",
          icon: t.icon || "",
        })),
        config: {
          layout,
          showBlurb,
          showAskButtons,
          maxItems,
          ctaLabel,
          contactUrl,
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
    return <p className="text-sm text-gray-500">Loading topics…</p>;
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xl font-semibold text-gray-800">Ask Me About…</h3>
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
      {preview.length === 0 ? (
        <p className="text-gray-500 text-sm">No topics yet.</p>
      ) : layout === "chips" ? (
        <div className="flex flex-wrap gap-2">
          {preview.map((t, i) => {
            const label = `${t.icon ? `${t.icon} ` : ""}${t.title || "—"}`;
            const href = topicHref(t.title);
            return (
              <a
                key={i}
                href={showAskButtons ? href : undefined}
                target={openContactInNewTab && showAskButtons ? "_blank" : undefined}
                rel={openContactInNewTab && showAskButtons ? "noopener noreferrer" : undefined}
                className="px-3 py-1 rounded-full bg-[var(--soft-teal)]/15 text-[var(--charcoal-gray)] text-sm hover:bg-[var(--soft-teal)]/25"
                title={t.blurb || t.title}
              >
                {label}
              </a>
            );
          })}
        </div>
      ) : layout === "list" ? (
        <ul className="space-y-2">
          {preview.map((t, i) => {
            const href = topicHref(t.title);
            return (
              <li
                key={i}
                className="flex items-center justify-between bg-white border rounded-lg p-3"
              >
                <div className="min-w-0">
                  <p className="font-medium text-gray-900 truncate">
                    {t.icon ? <span className="mr-1">{t.icon}</span> : null}
                    {t.title || "—"}
                  </p>
                  {showBlurb && t.blurb && (
                    <p className="text-sm text-gray-600 line-clamp-2">{t.blurb}</p>
                  )}
                </div>
                {showAskButtons && (
                  <a
                    href={href}
                    target={openContactInNewTab ? "_blank" : undefined}
                    rel={openContactInNewTab ? "noopener noreferrer" : undefined}
                    className="ml-3 shrink-0 px-3 py-1.5 text-sm bg-[var(--soft-teal)] text-white rounded hover:opacity-90"
                  >
                    {ctaLabel}
                  </a>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        // cards
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {preview.map((t, i) => {
            const href = topicHref(t.title);
            return (
              <div key={i} className="bg-white border rounded-lg p-4 shadow-sm flex flex-col">
                <p className="font-semibold text-gray-900">
                  {t.icon ? <span className="mr-1">{t.icon}</span> : null}
                  {t.title || "—"}
                </p>
                {showBlurb && t.blurb && (
                  <p className="text-sm text-gray-600 mt-1 line-clamp-3">{t.blurb}</p>
                )}
                {showAskButtons && (
                  <a
                    href={href}
                    target={openContactInNewTab ? "_blank" : undefined}
                    rel={openContactInNewTab ? "noopener noreferrer" : undefined}
                    className="mt-3 inline-flex items-center justify-center px-3 py-1.5 text-sm bg-[var(--soft-teal)] text-white rounded hover:opacity-90"
                  >
                    {ctaLabel}
                  </a>
                )}
              </div>
            );
          })}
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
              <h4 className="text-lg font-semibold">Ask Me About… • Edit</h4>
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
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <label className="text-sm flex items-center gap-2">
                  <span>Layout:</span>
                  <select
                    value={layout}
                    onChange={(e) => setLayout(e.target.value)}
                    className="border rounded px-2 py-1 text-sm"
                  >
                    <option value="chips">Chips</option>
                    <option value="list">List</option>
                    <option value="cards">Cards</option>
                  </select>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showBlurb}
                    onChange={(e) => setShowBlurb(e.target.checked)}
                  />
                  <span>Show blurb</span>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={showAskButtons}
                    onChange={(e) => setShowAskButtons(e.target.checked)}
                  />
                  <span>Show “Ask” buttons</span>
                </label>

                <label className="text-sm flex items-center gap-2">
                  <span>Max items:</span>
                  <input
                    type="number"
                    min={1}
                    max={24}
                    value={maxItems}
                    onChange={(e) =>
                      setMaxItems(Math.min(24, Math.max(1, Number(e.target.value) || 1)))
                    }
                    className="w-20 border rounded px-2 py-1 text-sm"
                  />
                </label>

                <label className="text-sm flex items-center gap-2">
                  <span>CTA label:</span>
                  <input
                    type="text"
                    value={ctaLabel}
                    onChange={(e) => setCtaLabel(e.target.value)}
                    className="border rounded px-2 py-1 text-sm"
                  />
                </label>

                <label className="text-sm flex items-center gap-2 col-span-full">
                  <span>Contact URL:</span>
                  <input
                    type="url"
                    value={contactUrl}
                    onChange={(e) => setContactUrl(e.target.value)}
                    placeholder="/contact"
                    className="flex-1 border rounded px-2 py-1 text-sm"
                  />
                </label>
              </div>

              {/* Topics list */}
              <div className="flex items-center justify-between">
                <h5 className="text-sm font-semibold text-gray-700">Topics</h5>
                <button
                  className="px-3 py-1.5 text-sm bg-gray-100 border rounded hover:bg-gray-200"
                  onClick={addTopic}
                >
                  + Add Topic
                </button>
              </div>

              <div className="space-y-4">
                {topics.length === 0 && (
                  <p className="text-sm text-gray-500">No topics yet.</p>
                )}

                {topics.map((t, i) => (
                  <div key={`topic-${i}`} className="border rounded-lg p-3">
                    <div className="grid grid-cols-1 md:grid-cols-12 gap-2">
                      <input
                        type="text"
                        value={t.icon}
                        onChange={(e) => updateField(i, "icon", e.target.value)}
                        placeholder="Emoji (e.g., 🚆)"
                        className="md:col-span-2 border rounded px-2 py-1 text-sm"
                        title="Optional emoji/icon"
                      />
                      <input
                        type="text"
                        value={t.title}
                        onChange={(e) => updateField(i, "title", e.target.value)}
                        placeholder="Topic title (e.g., Japan rail passes)"
                        className="md:col-span-5 border rounded px-2 py-1 text-sm"
                      />
                      <input
                        type="text"
                        value={t.blurb}
                        onChange={(e) => updateField(i, "blurb", e.target.value)}
                        placeholder="Short blurb (optional)"
                        className="md:col-span-4 border rounded px-2 py-1 text-sm"
                      />
                      <div className="md:col-span-1 flex gap-1 justify-end">
                        <button
                          className="px-2 py-1 text-xs border rounded"
                          onClick={() => moveUp(i)}
                          disabled={i === 0}
                          title="Move up"
                        >
                          ↑
                        </button>
                        <button
                          className="px-2 py-1 text-xs border rounded"
                          onClick={() => moveDown(i)}
                          disabled={i === topics.length - 1}
                          title="Move down"
                        >
                          ↓
                        </button>
                        <button
                          className="px-2 py-1 text-xs border rounded text-red-600"
                          onClick={() => removeTopic(i)}
                          title="Remove"
                        >
                          ✕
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

AskMeAboutWidget.propTypes = {
  endpoint: PropTypes.string,
  draftMode: PropTypes.bool,
  defaultLayout: PropTypes.oneOf(["chips", "list", "cards"]),
  defaultShowBlurb: PropTypes.bool,
  defaultShowAskButtons: PropTypes.bool,
  defaultMaxItems: PropTypes.number,
  defaultCtaLabel: PropTypes.string,
  defaultContactUrl: PropTypes.string,
  openContactInNewTab: PropTypes.bool,
};
