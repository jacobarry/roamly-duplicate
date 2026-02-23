// frontend/src/components/Dashboard/widgets/StatsStripWidget.jsx
import React, { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";
import { createPortal } from "react-dom";

/* CSRF helper for Django */
function getCSRF() {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith("csrftoken="))
      ?.split("=")[1] || ""
  );
}

/** Labels & formatters */
const METRICS = {
  total_reviews:        { label: "Reviews",        format: (v) => `${v}` },
  avg_worthiness:       { label: "Avg Worthiness", format: (v) => (v ?? 0).toFixed(1) },
  countries_count:      { label: "Countries",      format: (v) => `${v}` },
  upcoming_trips_count: { label: "Upcoming Trips", format: (v) => `${v}` },
};

const DEFAULT_ORDER = ["total_reviews", "avg_worthiness", "countries_count", "upcoming_trips_count"];

/** Simple body scroll lock when a modal is open */
function useBodyScrollLock(locked) {
  useEffect(() => {
    if (!locked) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = prev; };
  }, [locked]);
}

export default function StatsStripWidget({
  statsEndpoint  = "/users/api/profile/stats/",
  configEndpoint = "/users/api/profile/widgets-data/stats-strip/",
  draftMode      = true,
}) {
  // live stats
  const [stats, setStats] = useState({
    total_reviews: 0,
    avg_worthiness: 0,
    countries_count: 0,
    upcoming_trips_count: 0,
  });

  // widget config (owner editable)
  const [cfg, setCfg] = useState({
    order: [...DEFAULT_ORDER],
    enabled: {
      total_reviews: true,
      avg_worthiness: true,
      countries_count: true,
      upcoming_trips_count: true,
    },
    style: "pill",    // 'pill' | 'minimal'
    dense: false,     // compact typography
    align: "center",  // 'left' | 'center' | 'right'
  });

  // UI
  const [open, setOpen]   = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState("");

  // Fetch stats
  useEffect(() => {
    let ignore = false;
    fetch(statsEndpoint, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data) => {
        if (ignore) return;
        setStats({
          total_reviews: Number(data.total_reviews ?? data.review_count ?? 0),
          avg_worthiness: Number(
            data.avg_worthiness ??
              data.avg_trip_worthiness ??
              data.average ??
              0
          ),
          countries_count: Number(data.countries_count ?? data.countries ?? 0),
          upcoming_trips_count: Number(data.upcoming_trips_count ?? data.upcoming ?? 0),
        });
      })
      .catch(() => {});
    return () => { ignore = true; };
  }, [statsEndpoint]);

  // Fetch saved config
  useEffect(() => {
    let ignore = false;
    fetch(configEndpoint, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (ignore || !data || typeof data !== "object") return;

        const order = Array.isArray(data.order)
          ? data.order.filter((k) => METRICS[k])
          : DEFAULT_ORDER;

        const enabled = { ...cfg.enabled, ...(data.enabled || {}) };
        for (const k of Object.keys(METRICS)) {
          if (typeof enabled[k] !== "boolean") enabled[k] = true;
        }

        setCfg((c) => ({
          ...c,
          order: order.length ? order : DEFAULT_ORDER,
          enabled,
          style: ["pill", "minimal"].includes(data.style) ? data.style : c.style,
          dense: typeof data.dense === "boolean" ? data.dense : c.dense,
          align: ["left", "center", "right"].includes(data.align) ? data.align : c.align,
        }));
      })
      .catch(() => {});
    return () => { ignore = true; };
  }, [configEndpoint]);

  const visibleKeys = useMemo(
    () => cfg.order.filter((k) => cfg.enabled[k]),
    [cfg.order, cfg.enabled]
  );

  const alignClass =
    cfg.align === "left" ? "justify-start"
      : cfg.align === "right" ? "justify-end"
      : "justify-center";

  return (
    <div className="relative w-full">
      {/* success toast */}
      {toast && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-3 py-2 rounded shadow">
          {toast}
        </div>
      )}

      {/* Card */}
      <div className="w-full bg-white rounded-xl shadow p-3 sm:p-4">
        {/* Header with title + edit */}
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-gray-700">Stats</h3>
          {draftMode && (
            <button
              className="px-3 py-1.5 text-sm bg-white border rounded shadow-sm hover:bg-gray-50"
              onClick={() => setOpen(true)}
              type="button"
              draggable={false}
              onMouseDown={(e) => e.stopPropagation()}
              onPointerDown={(e) => e.stopPropagation()}
              aria-label="Edit stats"
            >
              Edit
            </button>
          )}
        </div>

        {/* Strip */}
        <div className={`flex flex-wrap gap-2 sm:gap-3 ${alignClass}`}>
          {visibleKeys.length === 0 ? (
            <span className="text-sm text-gray-500">No metrics selected.</span>
          ) : (
            visibleKeys.map((key) => {
              const m = METRICS[key];
              const val = m.format(stats[key] ?? 0);
              const isPill = cfg.style === "pill";
              const textSize = cfg.dense ? "text-xs" : "text-sm";
              return (
                <div
                  key={key}
                  className={
                    isPill
                      ? `px-3 py-2 bg-gray-50 rounded-full border border-gray-200 flex items-baseline gap-1 ${textSize}`
                      : `px-1 py-0.5 flex items-baseline gap-1 ${textSize}`
                  }
                >
                  <span className="text-gray-500">{m.label}</span>
                  <span className="font-semibold text-gray-900">{val}</span>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Editor modal via PORTAL (readable, not scaled by grid) */}
      {draftMode && open && (
        <StatsStripEditorPortal
          cfg={cfg}
          setCfg={setCfg}
          onClose={() => setOpen(false)}
          onSave={async () => {
            setSaving(true);
            try {
              const order = cfg.order.filter((k) => METRICS[k]);
              const body = {
                order: order.length ? order : DEFAULT_ORDER,
                enabled: cfg.enabled,
                style: cfg.style,
                dense: !!cfg.dense,
                align: cfg.align,
              };
              const res = await fetch(configEndpoint, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                  "Content-Type": "application/json",
                  "X-CSRFToken": getCSRF(),
                },
                body: JSON.stringify(body),
              });
              if (!res.ok) throw new Error("Save failed");
              setOpen(false);
              setToast("Saved!");
              setTimeout(() => setToast(""), 2000);
            } catch (e) {
              alert(e.message || "Save failed");
            } finally {
              setSaving(false);
            }
          }}
          saving={saving}
        />
      )}
    </div>
  );
}

function StatsStripEditorPortal({ cfg, setCfg, onClose, onSave, saving }) {
  useBodyScrollLock(true);

  useEffect(() => {
    function onKey(e) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const modal = (
    <div
      className="fixed inset-0 z-[1000] bg-black/50 flex items-start justify-center overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="bg-white rounded-lg w-full max-w-xl m-4 p-0 shadow-lg"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        {/* Header (sticky) */}
        <div className="sticky top-0 z-10 bg-white border-b px-6 py-4 flex items-center justify-between">
          <h4 className="text-lg font-semibold">Edit Stats Strip</h4>
          <button
            className="text-gray-400 hover:text-gray-600"
            onClick={onClose}
            type="button"
          >
            ✕
          </button>
        </div>

        {/* Scrollable content */}
        <div className="px-6 py-4 overflow-y-auto max-h-[70vh] text-base">
          {/* Metrics toggles */}
          <div className="mb-6">
            <h5 className="text-sm font-medium mb-2 text-gray-700">Metrics</h5>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {Object.keys(METRICS).map((k) => (
                <label key={k} className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    className="h-4 w-4"
                    checked={!!cfg.enabled[k]}
                    onChange={(e) =>
                      setCfg((c) => ({
                        ...c,
                        enabled: { ...c.enabled, [k]: e.target.checked },
                      }))
                    }
                  />
                  <span>{METRICS[k].label}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Order controls */}
          <div className="mb-6">
            <h5 className="text-sm font-medium mb-2 text-gray-700">Order</h5>
            <ul className="space-y-2">
              {cfg.order.map((k, idx) => (
                <li
                  key={k}
                  className="flex items-center justify-between border rounded px-3 py-2"
                >
                  <span>{METRICS[k]?.label || k}</span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="px-2 py-1 border rounded"
                      disabled={idx === 0}
                      onClick={() =>
                        setCfg((c) => {
                          const next = [...c.order];
                          [next[idx - 1], next[idx]] = [next[idx], next[idx - 1]];
                          return { ...c, order: next };
                        })
                      }
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      className="px-2 py-1 border rounded"
                      disabled={idx === cfg.order.length - 1}
                      onClick={() =>
                        setCfg((c) => {
                          const next = [...c.order];
                          [next[idx + 1], next[idx]] = [next[idx], next[idx + 1]];
                          return { ...c, order: next };
                        })
                      }
                    >
                      ↓
                    </button>
                  </div>
                </li>
              ))}
            </ul>
            <p className="text-sm text-gray-500 mt-2">
              Only enabled metrics render, but ordering applies to all.
            </p>
          </div>

          {/* Style & layout */}
          <div className="mb-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <h5 className="text-sm font-medium mb-2 text-gray-700">Style</h5>
              <div className="flex gap-2">
                {["pill", "minimal"].map((s) => (
                  <button
                    key={s}
                    type="button"
                    className={`px-3 py-1.5 border rounded ${
                      cfg.style === s ? "bg-gray-100 border-gray-600" : ""
                    }`}
                    onClick={() => setCfg((c) => ({ ...c, style: s }))}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <h5 className="text-sm font-medium mb-2 text-gray-700">Alignment</h5>
              <div className="flex gap-2">
                {["left", "center", "right"].map((a) => (
                  <button
                    key={a}
                    type="button"
                    className={`px-3 py-1.5 border rounded ${
                      cfg.align === a ? "bg-gray-100 border-gray-600" : ""
                    }`}
                    onClick={() => setCfg((c) => ({ ...c, align: a }))}
                  >
                    {a}
                  </button>
                ))}
              </div>
            </div>

            <div className="sm:col-span-2">
              <label className="flex items-center gap-3">
                <input
                  type="checkbox"
                  className="h-4 w-4"
                  checked={!!cfg.dense}
                  onChange={(e) => setCfg((c) => ({ ...c, dense: e.target.checked }))}
                />
                <span>Compact text</span>
              </label>
            </div>
          </div>
        </div>

        {/* Sticky footer actions */}
        <div className="sticky bottom-0 bg-white border-t px-6 py-3 flex justify-end gap-2">
          <button className="px-4 py-2 border rounded" onClick={onClose}>
            Cancel
          </button>
          <button
            className="px-4 py-2 bg-[var(--soft-teal)] text-white rounded"
            onClick={onSave}
            disabled={saving}
          >
            {saving ? "Saving…" : "Save"}
          </button>
        </div>
      </div>
    </div>
  );

  return createPortal(modal, document.body);
}

StatsStripEditorPortal.propTypes = {
  cfg: PropTypes.object.isRequired,
  setCfg: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired,
  onSave: PropTypes.func.isRequired,
  saving: PropTypes.bool,
};

StatsStripWidget.propTypes = {
  statsEndpoint:  PropTypes.string,
  configEndpoint: PropTypes.string,
  draftMode:      PropTypes.bool,
};
