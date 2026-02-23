// frontend/src/components/PublicProfileEditor.jsx
import React, { useCallback, useEffect, useMemo, useState } from "react";
import RGL, { WidthProvider } from "react-grid-layout";
import "react-grid-layout/css/styles.css";
import "react-resizable/css/styles.css";
import { getWidgetConfig } from "./Dashboard/widgets/WidgetRegistry.jsx";

const ReactGridLayout = WidthProvider(RGL);

function normalizeLayout(saved) {
  if (!Array.isArray(saved)) return [];
  return saved.map((w, idx) => {
    const i  = w.i || w.key || `${w.type || "item"}-${idx}`;
    const x  = Number.isFinite(w.x) ? w.x : 0;
    const y  = Number.isFinite(w.y) ? w.y : idx * 4;
    const ww = Number.isFinite(w.w) ? w.w : 4;
    const hh = Number.isFinite(w.h) ? w.h : 4;
    const type = w.type || w.widgetType || "placeholder";
    return { i, x, y, w: ww, h: hh, type };
  });
}
function nextId(prefix, items) {
  let n = 1;
  const ids = new Set(items.map(it => it.i));
  while (ids.has(`${prefix}-${n}`)) n++;
  return `${prefix}-${n}`;
}
const PALETTE = [
  { type: "upcoming-trips",  label: "Upcoming Trips",       w: 6, h: 8 },
  { type: "review-carousel", label: "Review Carousel",      w: 6, h: 8 },
  { type: "saved-guides",    label: "Saved Guides",         w: 6, h: 8 },
  { type: "favorites",       label: "Favorites",            w: 6, h: 6 },
  { type: "bucket-list",     label: "Bucket List",          w: 6, h: 6 },
  { type: "hidden-gems",     label: "Hidden Gems",          w: 6, h: 6 },
  { type: "travel-style-dial", label: "Travel Style Dial",  w: 4, h: 6 },
  { type: "media-gallery",   label: "Media Gallery",        w: 6, h: 8 },
  { type: "my-insights",     label: "My Insights",          w: 6, h: 8 },
  { type: "tips",            label: "Tips & Do/Don't",      w: 6, h: 8 },
  { type: "ask-me",          label: "Ask Me About…",        w: 4, h: 4 },
  { type: "badges",          label: "Badges & Milestones",  w: 4, h: 4 },
];

export default function PublicProfileEditor() {
  const [layout, setLayout] = useState([]);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState("");

  useEffect(() => {
    let ignore = false;
    fetch("/users/api/profile/layout/", { credentials: "same-origin" })
      .then(r => (r.ok ? r.json() : []))
      .then(saved => { if (!ignore) setLayout(normalizeLayout(saved)); })
      .catch(() => { if (!ignore) setLayout([]); });
    return () => { ignore = true; };
  }, []);

  const rglLayout = useMemo(
    () => layout.map(({ i, x, y, w, h }) => ({ i, x, y, w, h })),
    [layout]
  );

  const onLayoutChange = useCallback((next) => {
    setLayout(prev => prev.map(it => {
      const found = next.find(n => n.i === it.i);
      return found ? { ...it, ...found } : it;
    }));
  }, []);

  const addWidget = (type) => {
    const def = PALETTE.find(p => p.type === type) || { w: 4, h: 4 };
    const id = nextId(type, layout);
    setLayout(prev => [...prev, { i: id, type, x: 0, y: Infinity, w: def.w, h: def.h }]);
  };
  const removeWidget = (id) => setLayout(prev => prev.filter(w => w.i !== id));
  const refresh = () => {
    fetch("/users/api/profile/layout/", { credentials: "same-origin" })
      .then(r => (r.ok ? r.json() : []))
      .then(saved => setLayout(normalizeLayout(saved)))
      .catch(() => {});
  };
  const publish = async () => {
    try {
      setSaving(true);
      setStatus("Saving…");
      const csrf = window.CSRF_TOKEN || "";
      const res = await fetch("/users/api/profile/layout/", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", ...(csrf ? { "X-CSRFToken": csrf } : {}) },
        body: JSON.stringify(layout),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setStatus("Saved!");
    } catch (e) {
      console.error(e);
      setStatus("Save failed");
    } finally {
      setSaving(false);
      setTimeout(() => setStatus(""), 2000);
    }
  };

  return (
    <div className="mx-auto max-w-screen-2xl px-6 lg:px-8 py-6">
      <div className="grid gap-6 md:[grid-template-columns:320px_1fr]">
        {/* Palette / Controls */}
        <aside className="bg-white rounded-lg shadow p-4 h-max">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold">Add Widgets</h2>
            <button className="text-sm px-2 py-1 rounded border" onClick={refresh} type="button">
              Refresh
            </button>
          </div>

          <div className="space-y-2">
            {PALETTE.map(p => (
              <button
                key={p.type}
                type="button"
                className="w-full text-left px-3 py-2 rounded border bg-white hover:bg-slate-50"
                onClick={() => addWidget(p.type)}
              >
                {p.label}
              </button>
            ))}
          </div>

          <div className="mt-6 space-y-2">
            <button
              type="button"
              onClick={publish}
              disabled={saving}
              className="w-full bg-[var(--soft-teal)] text-white px-4 py-2 rounded shadow hover:opacity-90 disabled:opacity-60"
            >
              {saving ? "Publishing…" : "Publish Profile"}
            </button>

            <a href="/users/profile/public/react/" className="block text-center w-full px-4 py-2 rounded border bg-white hover:bg-slate-50">
              Switch to Preview
            </a>

            {status && <p className="text-xs text-slate-500 mt-1" aria-live="polite">{status}</p>}
          </div>
        </aside>

        {/* Canvas */}
        <section className="bg-white rounded-lg shadow p-4 overflow-visible">
          <ReactGridLayout
            className="rgl"
            layout={rglLayout}
            cols={12}
            rowHeight={30}
            margin={[12, 12]}
            containerPadding={[0, 0]}
            isBounded
            isDraggable
            isResizable
            compactType="vertical"
            preventCollision={false}
            draggableHandle=".widget-drag-handle"
            useCSSTransforms
            onLayoutChange={onLayoutChange}
          >
            {layout.map(item => {
              const cfg = getWidgetConfig(item.type || "");
              const Widget = cfg?.Component || (() =>
                <div className="p-3 text-sm text-slate-500">Unknown widget: <code>{item.type}</code></div>
              );
              return (
                <div
                  key={item.i}
                  data-grid={{ i: item.i, x: item.x, y: item.y, w: item.w, h: item.h }}
                  className="bg-white border rounded h-full overflow-hidden flex flex-col min-w-0"
                >
                  <div
                    className="widget-drag-handle cursor-move px-3 py-2 border-b bg-slate-50 flex items-center justify-between select-none"
                    style={{ touchAction: "none" }}
                  >
                    <span className="font-medium capitalize">{(item.type || "").replace(/-/g, " ") || "Widget"}</span>
                    <button
                      aria-label="Remove widget"
                      className="text-xs px-2 py-1 rounded border hover:bg-slate-100"
                      type="button"
                      onClick={() => removeWidget(item.i)}
                    >
                      Remove
                    </button>
                  </div>
                  <div className="p-3 flex-1 overflow-auto">
                    <Widget draftMode />
                  </div>
                </div>
              );
            })}
          </ReactGridLayout>

          {layout.length === 0 && (
            <div className="text-center text-sm text-slate-500 py-12">
              Add widgets on the left, then drag/resize them here.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}