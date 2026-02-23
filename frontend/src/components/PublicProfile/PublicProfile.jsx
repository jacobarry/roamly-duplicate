// PublicProfile.jsx — full editor (drag/drop, add/remove, autosave)
import React, { useEffect, useMemo, useRef, useState } from "react";
import GridLayout from "react-grid-layout";
import "react-grid-layout/css/styles.css";
import "react-resizable/css/styles.css";

import { getWidgetConfig, SIDEBAR_ITEMS } from "../Dashboard/widgets/WidgetRegistry.jsx";

// ---- helpers ---------------------------------------------------------------
const csrfToken =
  (typeof window !== "undefined" && (window.CSRF_TOKEN || getCookie("csrftoken"))) || "";

function getCookie(name) {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : null;
}

function normalizeLayout(saved) {
  if (!Array.isArray(saved)) return [];
  return saved.map((w, idx) => {
    const i = String(w.i || w.key || `${w.type || "item"}-${idx}`);
    const type = String(w.type || w.key || "placeholder");
    const x = Number.isFinite(w.x) ? w.x : 0;
    const y = Number.isFinite(w.y) ? w.y : idx * 4;
    const wv = Number.isFinite(w.w) ? w.w : (getWidgetConfig(type).defaultSize?.w ?? 4);
    const hv = Number.isFinite(w.h) ? w.h : (getWidgetConfig(type).defaultSize?.h ?? 4);
    return { i, type, x, y, w: wv, h: hv };
  });
}

function pick(obj, keys) {
  const out = {};
  keys.forEach((k) => (out[k] = obj[k]));
  return out;
}

function defaultFirstLayout() {
  // A sensible first-time layout
  return normalizeLayout([
    { i: "hero-1", type: "hero", x: 0, y: 0, w: 12, h: 10 },
    { i: "stats-1", type: "stats", x: 0, y: 10, w: 12, h: 4 },
    { i: "review-carousel-1", type: "review-carousel", x: 0, y: 14, w: 12, h: 8 },
  ]);
}

// ---- component -------------------------------------------------------------
export default function PublicProfileEditor() {
  const containerRef = useRef(null);
  const [gridWidth, setGridWidth] = useState(1200);

  const [layout, setLayout] = useState([]);
  const [isSaving, setIsSaving] = useState(false);
  const [saveErr, setSaveErr] = useState("");

  // Measure container width (so grid isn’t fixed at 1200)
  useEffect(() => {
    if (!containerRef.current) return;
    const ro = new ResizeObserver(() => {
      setGridWidth(containerRef.current.clientWidth || 1200);
    });
    ro.observe(containerRef.current);
    setGridWidth(containerRef.current.clientWidth || 1200);
    return () => ro.disconnect();
  }, []);

  // Load layout
  useEffect(() => {
    let ignore = false;
    fetch("/users/api/profile/layout/", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : []))
      .then((saved) => {
        if (ignore) return;
        const norm = normalizeLayout(saved);
        setLayout(norm.length ? norm : defaultFirstLayout());
      })
      .catch(() => {
        if (!ignore) setLayout(defaultFirstLayout());
      });
    return () => {
      ignore = true;
    };
  }, []);

  // Debounced autosave
  useEffect(() => {
    if (!layout.length) return;
    const id = setTimeout(async () => {
      try {
        setIsSaving(true);
        setSaveErr("");
        await fetch("/users/api/profile/layout/", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
          },
          body: JSON.stringify(layout),
        }).then((r) => {
          if (!r.ok) throw new Error("Save failed");
        });
      } catch (e) {
        setSaveErr("Couldn’t save. Changes are kept locally until next attempt.");
      } finally {
        setIsSaving(false);
      }
    }, 500);
    return () => clearTimeout(id);
  }, [layout]);

  // Merge pos/size from RGL back into our typed layout
  function onLayoutChange(newLayout) {
    setLayout((prev) =>
      newLayout.map((nl) => {
        const found = prev.find((x) => x.i === nl.i) || { i: nl.i, type: "placeholder" };
        return { ...found, ...pick(nl, ["x", "y", "w", "h", "i"]) };
      })
    );
  }

  function addWidget(type) {
    const cfg = getWidgetConfig(type);
    const countOfType = layout.filter((l) => l.type === type).length;
    const i = `${type}-${countOfType + 1}`;
    const size = cfg.defaultSize || { w: 4, h: 4 };
    const maxY = layout.reduce((m, it) => Math.max(m, it.y + it.h), 0);
    setLayout((prev) => [
      ...prev,
      { i, type, x: 0, y: maxY, w: size.w, h: size.h },
    ]);
  }

  function removeWidget(id) {
    setLayout((prev) => prev.filter((it) => it.i !== id));
  }

  const hasHero = useMemo(
    () => layout.some((w) => (w.type || "").toLowerCase() === "hero"),
    [layout]
  );

  return (
    <div className="flex gap-4">
      {/* Sidebar: widget palette */}
      <aside className="hidden md:block w-64 shrink-0">
        <div className="sticky top-4 space-y-3">
          <div className="rounded-xl border p-3 bg-white shadow-sm">
            <div className="font-semibold mb-2">Add widgets</div>
            <div className="grid grid-cols-1 gap-2">
              {SIDEBAR_ITEMS.map((it) => (
                <button
                  key={it.type}
                  onClick={() => addWidget(it.type)}
                  className="text-left rounded-lg border px-3 py-2 hover:bg-gray-50 active:scale-[0.99]"
                >
                  + {it.label}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-xl border p-3 bg-white shadow-sm">
            <div className="text-sm text-gray-600">
              Drag cards to rearrange. Drag edges to resize. Changes auto-save.
            </div>
          </div>
        </div>
      </aside>

      {/* Canvas */}
      <main ref={containerRef} className="flex-1">
        <GridLayout
          className="layout"
          layout={layout.map(({ i, x, y, w, h }) => ({ i, x, y, w, h }))}
          cols={12}
          rowHeight={30}
          width={gridWidth}
          margin={[12, 12]}
          containerPadding={[0, 0]}
          isDraggable
          isResizable
          onLayoutChange={onLayoutChange}
          compactType="vertical"
        >
          {layout.map((item) => {
            const cfg = getWidgetConfig(item.type);
            const Widget = cfg.Component || (() => <div>Unknown widget</div>);
            return (
              <div
                key={item.i}
                data-grid={{ i: item.i, x: item.x, y: item.y, w: item.w, h: item.h }}
                className="bg-white rounded-xl shadow overflow-hidden border"
              >
                <div className="flex items-center justify-between px-3 py-2 border-b bg-gray-50">
                  <div className="text-sm font-medium">{cfg.label || item.type}</div>
                  <button
                    onClick={() => removeWidget(item.i)}
                    className="text-xs rounded-md border px-2 py-1 hover:bg-white active:scale-[0.98]"
                    aria-label={`Remove ${cfg.label || item.type}`}
                  >
                    Remove
                  </button>
                </div>
                <div className="h-full p-3 overflow-auto">
                  <Widget draftMode />
                </div>
              </div>
            );
          })}
        </GridLayout>

        {/* Save banner */}
        <div className="fixed right-4 bottom-4">
          <div
            className={`rounded-full px-4 py-2 shadow text-sm ${
              isSaving ? "bg-yellow-100 text-yellow-800" : saveErr ? "bg-red-100 text-red-800" : "bg-emerald-100 text-emerald-800"
            }`}
          >
            {isSaving ? "Saving…" : saveErr ? saveErr : "All changes saved"}
          </div>
        </div>
      </main>
    </div>
  );
}