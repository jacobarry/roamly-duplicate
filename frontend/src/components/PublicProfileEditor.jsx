// frontend/src/components/PublicProfileEditor.jsx
import React, { useCallback, useEffect, useMemo, useState } from "react";
import RGL, { WidthProvider } from "react-grid-layout";
import "react-grid-layout/css/styles.css";
import "react-resizable/css/styles.css";

import { getWidgetConfig, SIDEBAR_ITEMS } from "./Dashboard/widgets/WidgetRegistry.jsx";
import HeroCardWidget from "./Dashboard/widgets/HeroCardWidget.jsx";

const ReactGridLayout = WidthProvider(RGL);

/* Old → new type aliases (so previously-saved layouts still render) */
const TYPE_ALIASES = {
  "media-gallery": "media",
  "travel-style-dial": "style-dial",
  "ask-me": "topics",
  "countries": "country-map",
  "countries-visited": "country-map",
  "hero-card": "hero",
};

/* CSRF from cookie (Django) */
function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

/* Normalize saved rows */
function normalizeLayout(saved) {
  if (!Array.isArray(saved)) return [];
  return saved.map((w, idx) => {
    const rawType = w.type || w.widgetType || "placeholder";
    const type = TYPE_ALIASES[rawType] || rawType;
    const def = getWidgetConfig(type)?.defaultSize || { w: 4, h: 4 };
    return {
      i: w.i || w.key || `${type}-${idx}`,
      x: Number.isFinite(w.x) ? w.x : 0,
      y: Number.isFinite(w.y) ? w.y : idx * 4,
      w: Number.isFinite(w.w) ? w.w : def.w,
      h: Number.isFinite(w.h) ? w.h : def.h,
      type,
    };
  });
}

/* Unique ids */
function nextId(prefix, items) {
  let n = 1;
  const ids = new Set(items.map((it) => it.i));
  while (ids.has(`${prefix}-${n}`)) n++;
  return `${prefix}-${n}`;
}

/* Sidebar palette (no hero here) */
const PALETTE = SIDEBAR_ITEMS.filter((it) => it.type !== "hero");

export default function PublicProfileEditor() {
  const [layout, setLayout] = useState([]);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState("");

  // Load from server
  useEffect(() => {
    let ignore = false;
    fetch("/users/api/profile/layout/", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : []))
      .then((saved) => {
        if (!ignore) setLayout(normalizeLayout(saved));
      })
      .catch(() => {
        if (!ignore) setLayout([]);
      });
    return () => {
      ignore = true;
    };
  }, []);

  // RGL layout shape
  const rglLayout = useMemo(
    () => layout.map(({ i, x, y, w, h }) => ({ i, x, y, w, h })),
    [layout]
  );

  // Sync drag/resize back into our state
  const onLayoutChange = useCallback((next) => {
    setLayout((prev) =>
      prev.map((it) => {
        const found = next.find((n) => n.i === it.i);
        return found ? { ...it, ...found } : it;
      })
    );
  }, []);

  // Add/remove
  const addWidget = (type, xy) => {
    const cfg = getWidgetConfig(type);
    const def = cfg?.defaultSize || { w: 4, h: 4 };
    const id = nextId(type, layout);
    setLayout((prev) => [
      ...prev,
      {
        i: id,
        type,
        x: xy?.x ?? 0,
        y: xy?.y ?? Infinity,
        w: def.w,
        h: def.h,
      },
    ]);
  };
  const removeWidget = (id) => setLayout((prev) => prev.filter((w) => w.i !== id));

  // Reload from server
  const refresh = () => {
    fetch("/users/api/profile/layout/", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : []))
      .then((saved) => setLayout(normalizeLayout(saved)))
      .catch(() => {});
  };

  // Save to server
  const publish = async () => {
    try {
      setSaving(true);
      setStatus("Saving…");
      const res = await fetch("/users/api/profile/layout/", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRF(),
        },
        body: JSON.stringify(layout),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setStatus("Saved!");
    } catch (e) {
      console.error(e);
      setStatus("Save failed");
    } finally {
      setSaving(false);
      setTimeout(() => setStatus(""), 1800);
    }
  };

  // ===== Drag from sidebar → drop onto grid =====
  // Sidebar drag payload
  const onPaletteDragStart = (e, type) => {
    e.dataTransfer.setData("application/x-widget-type", type);
    e.dataTransfer.effectAllowed = "move";
  };

  // Tell RGL how big the dragging item is
  const onDropDragOver = (e) => {
    const type =
      e.dataTransfer.getData("application/x-widget-type") ||
      e.dataTransfer.getData("text/plain");
    const def = getWidgetConfig(type)?.defaultSize || { w: 4, h: 4 };
    return def; // { w, h }
  };

  // When dropped, RGL gives us grid x/y — add the widget there
  const onDrop = (currentLayout, dropped, e) => {
    const type =
      e.dataTransfer.getData("application/x-widget-type") ||
      e.dataTransfer.getData("text/plain");
    if (!type) return;
    addWidget(type, { x: dropped.x, y: dropped.y });
  };

  return (
    <div className="mx-auto max-w-screen-2xl px-6 lg:px-8 py-6 space-y-6">
      {/* Fixed hero */}
      <HeroCardWidget draftMode />

      {/* Editor */}
      <div className="grid gap-6 md:[grid-template-columns:320px_1fr]">
        {/* Sidebar */}
        <aside className="bg-white rounded-lg shadow p-4 h-max">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold">Add Widgets</h2>
            <button className="text-sm px-2 py-1 rounded border" onClick={refresh} type="button">
              Refresh
            </button>
          </div>

          <div className="space-y-2">
            {PALETTE.map((p) => (
              <button
                key={p.type}
                type="button"
                className="w-full text-left px-3 py-2 rounded border bg-white hover:bg-slate-50"
                onClick={() => addWidget(p.type)}
                draggable
                onDragStart={(e) => onPaletteDragStart(e, p.type)}
                title="Drag onto the canvas or click to add"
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

            <a
              href="/users/profile/public/react/"
              className="block text-center w-full px-4 py-2 rounded border bg-white hover:bg-slate-50"
            >
              Switch to Preview
            </a>

            {status && (
              <p className="text-xs text-slate-500 mt-1" aria-live="polite">
                {status}
              </p>
            )}
          </div>
        </aside>

        {/* Canvas */}
        <section className="bg-white rounded-lg shadow p-4 overflow-hidden">
          <ReactGridLayout
            layout={rglLayout}
            cols={12}
            rowHeight={30}
            margin={[12, 12]}
            containerPadding={[0, 0]}
            isBounded
            isDraggable
            isResizable
            draggableHandle=".widget-drag-handle"
            onLayoutChange={onLayoutChange}
            /* external drag-to-add */
            isDroppable
            onDropDragOver={onDropDragOver}
            onDrop={onDrop}
          >
            {layout.map((item) => {
              const cfg = getWidgetConfig(item.type || "");
              const Widget =
                cfg?.Component ||
                (() => (
                  <div className="p-3 text-sm text-slate-500">
                    Unknown widget: <code>{item.type}</code>
                  </div>
                ));
              return (
                <div
                  key={item.i}
                  data-grid={{ i: item.i, x: item.x, y: item.y, w: item.w, h: item.h }}
                  className="bg-white border rounded h-full overflow-hidden flex flex-col"
                >
                  <div className="widget-drag-handle cursor-move px-3 py-2 border-b bg-slate-50 flex items-center justify-between">
                    <span className="font-medium">{cfg?.label || "Widget"}</span>
                    <button
                      aria-label="Remove widget"
                      className="text-xs px-2 py-1 rounded border hover:bg-slate-100"
                      type="button"
                      onMouseDown={(e) => e.stopPropagation()}
                      onPointerDown={(e) => e.stopPropagation()}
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