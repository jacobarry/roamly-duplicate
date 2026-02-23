// frontend/src/components/Dashboard/widgets/ReviewCarouselWidget.jsx
import React, { useEffect, useMemo, useRef, useState } from "react";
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

/** Small star row */
function Stars({ value = 0, outOf = 5 }) {
  const full = Math.max(0, Math.min(outOf, Math.round(value)));
  return (
    <div aria-label={`${value} out of ${outOf}`} className="flex items-center gap-0.5">
      {Array.from({ length: outOf }).map((_, i) => (
        <svg
          key={i}
          className={`w-4 h-4 ${i < full ? "text-yellow-500" : "text-gray-300"}`}
          viewBox="0 0 20 20"
          fill="currentColor"
          aria-hidden="true"
        >
          <path d="M10 15.27l5.18 3.04-1.64-5.81L18 8.63l-6-.52L10 2.5 8 8.11l-6 .52 4.46 3.87L4.82 18.3 10 15.27z" />
        </svg>
      ))}
    </div>
  );
}

Stars.propTypes = { value: PropTypes.number, outOf: PropTypes.number };

/** Body scroll lock for portal modals */
function useBodyScrollLock(locked) {
  useEffect(() => {
    if (!locked) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => (document.body.style.overflow = prev);
  }, [locked]);
}

export default function ReviewCarouselWidget({
  reviewsEndpoint = "/users/api/profile/reviews/",
  configEndpoint  = "/users/api/profile/widgets-data/review-carousel/",
  draftMode       = true,
}) {
  // All available reviews (we’ll ask for more via ?limit=50; backend can ignore gracefully)
  const [reviewsRaw, setReviewsRaw] = useState([]);
  const [loading, setLoading] = useState(true);

  // Widget config (owner-editable)
  const [cfg, setCfg] = useState({
    mode: "auto",             // 'auto' | 'manual'
    sort: "recent",           // 'recent' | 'top'
    max: 6,                   // max cards to show
    selectedIds: [],          // manual selection
  });

  // UI state
  const [open, setOpen]   = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState("");
  const [index, setIndex] = useState(0);
  const trackRef = useRef(null);

  // Load reviews
  useEffect(() => {
    let ignore = false;
    const url = reviewsEndpoint.includes("?") ? `${reviewsEndpoint}&limit=50` : `${reviewsEndpoint}?limit=50`;
    fetch(url, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data) => {
        if (ignore) return;
        // Normalize fields we might not have (imageUrl is optional)
        const norm = (data || []).map((r) => ({
          id: r.id,
          title: r.title || r.place_name || "Untitled",
          rating: Number(r.rating ?? r.trip_worthiness ?? 0),
          created_at: r.created_at || null,
          imageUrl: r.imageUrl || r.photoUrl || r.thumbnail_url || null,
          url: r.url || (r.id ? `/reviews/${r.id}/` : "#"),
        }));
        setReviewsRaw(norm);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
    return () => { ignore = true; };
  }, [reviewsEndpoint]);

  // Load saved config
  useEffect(() => {
    let ignore = false;
    fetch(configEndpoint, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (ignore || !data || typeof data !== "object") return;
        setCfg((c) => ({
          ...c,
          mode: ["auto", "manual"].includes(data.mode) ? data.mode : c.mode,
          sort: ["recent", "top"].includes(data.sort) ? data.sort : c.sort,
          max: Number.isFinite(data.max) ? Math.max(1, Math.min(12, data.max)) : c.max,
          selectedIds: Array.isArray(data.selectedIds) ? data.selectedIds : c.selectedIds,
        }));
      })
      .catch(() => {});
    return () => { ignore = true; };
  }, [configEndpoint]);

  // Compute the list to show
  const reviews = useMemo(() => {
    const byId = new Map(reviewsRaw.map((r) => [r.id, r]));
    function sortRecent(a, b) {
      const da = a.created_at ? Date.parse(a.created_at) : 0;
      const db = b.created_at ? Date.parse(b.created_at) : 0;
      return db - da;
    }
    function sortTop(a, b) {
      // no upvotes exposed; use rating desc then recent
      if ((b.rating || 0) !== (a.rating || 0)) return (b.rating || 0) - (a.rating || 0);
      return sortRecent(a, b);
    }

    let arr = [];
    if (cfg.mode === "manual" && cfg.selectedIds?.length) {
      // Respect selected order
      arr = cfg.selectedIds.map((id) => byId.get(id)).filter(Boolean);
    } else {
      arr = [...reviewsRaw].sort(cfg.sort === "top" ? sortTop : sortRecent);
    }
    return arr.slice(0, Math.max(1, Math.min(12, cfg.max || 6)));
  }, [reviewsRaw, cfg.mode, cfg.selectedIds, cfg.max, cfg.sort]);

  // Carousel controls
  const total = reviews.length;
  const canPrev = total > 1 && index > 0;
  const canNext = total > 1 && index < total - 1;

  function prev() { if (canPrev) setIndex((i) => i - 1); }
  function next() { if (canNext) setIndex((i) => i + 1); }

  // Reset index if list changes
  useEffect(() => { setIndex(0); }, [total]);

  return (
    <div className="relative w-full bg-white rounded-xl shadow overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 pt-3">
        <h3 className="text-sm font-semibold text-gray-700">Reviews</h3>
        {draftMode && (
          <button
            className="px-3 py-1.5 text-sm bg-white border rounded shadow-sm hover:bg-gray-50"
            onClick={() => setOpen(true)}
            type="button"
            draggable={false}
            onMouseDown={(e) => e.stopPropagation()}
            onPointerDown={(e) => e.stopPropagation()}
            aria-label="Edit review carousel"
          >
            Edit
          </button>
        )}
      </div>

      {/* Carousel viewport */}
      <div className="relative">
        {/* Track */}
        <div
          ref={trackRef}
          className="mt-3 flex transition-transform duration-300 ease-out"
          style={{ width: `${total * 100}%`, transform: `translateX(-${index * (100 / total || 100)}%)` }}
        >
          {loading ? (
            <div className="w-full flex justify-center py-10">
              <span className="text-gray-500 text-sm">Loading…</span>
            </div>
          ) : total === 0 ? (
            <div className="w-full flex justify-center py-10">
              <span className="text-gray-500 text-sm">No reviews yet.</span>
            </div>
          ) : (
            reviews.map((r) => (
              <div key={r.id} className="w-full flex-shrink-0 px-4 pb-4">
                <a
                  href={r.url}
                  className="block group rounded-lg border border-gray-200 overflow-hidden hover:shadow-md transition-shadow"
                >
                  {r.imageUrl ? (
                    <img
                      src={r.imageUrl}
                      alt={r.title}
                      className="w-full h-48 object-cover"
                    />
                  ) : (
                    <div className="w-full h-48 bg-gradient-to-br from-gray-200 to-gray-300" />
                  )}
                  <div className="p-4">
                    <div className="flex items-center justify-between">
                      <h4 className="font-medium text-gray-900 truncate">{r.title}</h4>
                      <div className="ml-3 flex items-center gap-1">
                        <span className="text-sm font-semibold text-gray-900">{(r.rating ?? 0).toFixed(1)}</span>
                        <Stars value={r.rating ?? 0} />
                      </div>
                    </div>
                    {r.created_at && (
                      <p className="mt-1 text-xs text-gray-500">
                        {new Date(r.created_at).toLocaleDateString()}
                      </p>
                    )}
                    <span className="mt-3 inline-flex items-center text-sm font-semibold text-[var(--soft-teal)]">
                      Read <span aria-hidden className="ml-1">→</span>
                    </span>
                  </div>
                </a>
              </div>
            ))
          )}
        </div>

        {/* Controls */}
        {total > 1 && (
          <>
            <button
              type="button"
              className={`absolute left-2 top-1/2 -translate-y-1/2 px-2.5 py-2 rounded-full bg-white shadow border ${
                canPrev ? "opacity-100" : "opacity-40 cursor-not-allowed"
              }`}
              onClick={prev}
              disabled={!canPrev}
              aria-label="Previous"
            >
              ‹
            </button>
            <button
              type="button"
              className={`absolute right-2 top-1/2 -translate-y-1/2 px-2.5 py-2 rounded-full bg-white shadow border ${
                canNext ? "opacity-100" : "opacity-40 cursor-not-allowed"
              }`}
              onClick={next}
              disabled={!canNext}
              aria-label="Next"
            >
              ›
            </button>
          </>
        )}

        {/* Dots */}
        {total > 1 && (
          <div className="flex justify-center gap-1.5 pb-3">
            {reviews.map((_, i) => (
              <button
                key={i}
                className={`w-2 h-2 rounded-full ${i === index ? "bg-gray-800" : "bg-gray-300"}`}
                aria-label={`Go to slide ${i + 1}`}
                onClick={() => setIndex(i)}
              />
            ))}
          </div>
        )}
      </div>

      {/* Saved toast */}
      {toast && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-3 py-2 rounded shadow">
          {toast}
        </div>
      )}

      {/* Editor (portal) */}
      {draftMode && open && (
        <ReviewCarouselEditor
          cfg={cfg}
          setCfg={setCfg}
          reviewsRaw={reviewsRaw}
          onClose={() => setOpen(false)}
          onSave={async () => {
            setSaving(true);
            try {
              const body = {
                mode: cfg.mode,
                sort: cfg.sort,
                max: Math.max(1, Math.min(12, Number(cfg.max) || 6)),
                selectedIds: Array.isArray(cfg.selectedIds) ? cfg.selectedIds : [],
              };
              const res = await fetch(configEndpoint, {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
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

ReviewCarouselWidget.propTypes = {
  reviewsEndpoint: PropTypes.string,
  configEndpoint:  PropTypes.string,
  draftMode:       PropTypes.bool,
};

/* ───────────────────────── Editor (Portal) ───────────────────────── */

function ReviewCarouselEditor({ cfg, setCfg, reviewsRaw, onClose, onSave, saving }) {
  useBodyScrollLock(true);

  // close on Esc
  useEffect(() => {
    function onKey(e) { if (e.key === "Escape") onClose(); }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const modal = (
    <div
      className="fixed inset-0 z-[1000] bg-black/50 flex items-start justify-center overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="bg-white rounded-lg w-full max-w-2xl m-4 p-0 shadow-lg"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        {/* Sticky header */}
        <div className="sticky top-0 z-10 bg-white border-b px-6 py-4 flex items-center justify-between">
          <h4 className="text-lg font-semibold">Edit Review Carousel</h4>
          <button className="text-gray-400 hover:text-gray-600" onClick={onClose}>✕</button>
        </div>

        {/* Scrollable content */}
        <div className="px-6 py-4 overflow-y-auto max-h-[70vh] text-base">
          {/* Mode */}
          <div className="mb-6">
            <h5 className="text-sm font-medium mb-2 text-gray-700">Source</h5>
            <div className="flex flex-wrap gap-2">
              {[
                { key: "auto",   label: "Automatic" },
                { key: "manual", label: "Manual selection" },
              ].map(({ key, label }) => (
                <button
                  key={key}
                  type="button"
                  className={`px-3 py-1.5 border rounded ${cfg.mode === key ? "bg-gray-100 border-gray-600" : ""}`}
                  onClick={() => setCfg((c) => ({ ...c, mode: key }))}
                >
                  {label}
                </button>
              ))}
            </div>
            <p className="text-sm text-gray-500 mt-1">
              Automatic “Top” uses rating as a proxy if upvotes aren’t available.
            </p>
          </div>

          {/* Auto options */}
          {cfg.mode === "auto" && (
            <div className="mb-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <h6 className="text-sm font-medium mb-2 text-gray-700">Sort</h6>
                <div className="flex gap-2">
                  {["recent", "top"].map((s) => (
                    <button
                      key={s}
                      type="button"
                      className={`px-3 py-1.5 border rounded ${cfg.sort === s ? "bg-gray-100 border-gray-600" : ""}`}
                      onClick={() => setCfg((c) => ({ ...c, sort: s }))}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <h6 className="text-sm font-medium mb-2 text-gray-700">Max items</h6>
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={cfg.max}
                  onChange={(e) => setCfg((c) => ({ ...c, max: Number(e.target.value) }))}
                  className="w-24 border rounded p-2"
                />
              </div>
            </div>
          )}

          {/* Manual selection list */}
          {cfg.mode === "manual" && (
            <div className="mb-6">
              <h6 className="text-sm font-medium mb-2 text-gray-700">Pick reviews</h6>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {reviewsRaw.map((r) => {
                  const checked = cfg.selectedIds.includes(r.id);
                  return (
                    <label
                      key={r.id}
                      className={`flex items-center gap-3 border rounded p-2 cursor-pointer ${checked ? "bg-gray-50" : ""}`}
                    >
                      <input
                        type="checkbox"
                        className="h-4 w-4"
                        checked={checked}
                        onChange={(e) => {
                          setCfg((c) => {
                            const sel = new Set(c.selectedIds || []);
                            if (e.target.checked) sel.add(r.id);
                            else sel.delete(r.id);
                            return { ...c, selectedIds: Array.from(sel) };
                          });
                        }}
                      />
                      <div className="flex-1">
                        <div className="font-medium text-sm text-gray-900">{r.title}</div>
                        <div className="text-xs text-gray-500">
                          {(r.rating ?? 0).toFixed(1)} • {r.created_at ? new Date(r.created_at).toLocaleDateString() : "—"}
                        </div>
                      </div>
                    </label>
                  );
                })}
              </div>

              {/* Reorder selected */}
              {cfg.selectedIds?.length > 1 && (
                <div className="mt-4">
                  <h6 className="text-sm font-medium mb-2 text-gray-700">Order</h6>
                  <ul className="space-y-2">
                    {cfg.selectedIds.map((id, idx) => {
                      const r = reviewsRaw.find((x) => x.id === id);
                      if (!r) return null;
                      return (
                        <li key={id} className="flex items-center justify-between border rounded px-3 py-2">
                          <span className="text-sm">{r.title}</span>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              className="px-2 py-1 border rounded"
                              disabled={idx === 0}
                              onClick={() =>
                                setCfg((c) => {
                                  const next = [...(c.selectedIds || [])];
                                  [next[idx - 1], next[idx]] = [next[idx], next[idx - 1]];
                                  return { ...c, selectedIds: next };
                                })
                              }
                            >
                              ↑
                            </button>
                            <button
                              type="button"
                              className="px-2 py-1 border rounded"
                              disabled={idx === (cfg.selectedIds?.length || 1) - 1}
                              onClick={() =>
                                setCfg((c) => {
                                  const next = [...(c.selectedIds || [])];
                                  [next[idx + 1], next[idx]] = [next[idx], next[idx + 1]];
                                  return { ...c, selectedIds: next };
                                })
                              }
                            >
                              ↓
                            </button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}

              {/* Limit */}
              <div className="mt-4">
                <h6 className="text-sm font-medium mb-2 text-gray-700">Max items</h6>
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={cfg.max}
                  onChange={(e) => setCfg((c) => ({ ...c, max: Number(e.target.value) }))}
                  className="w-24 border rounded p-2"
                />
              </div>
            </div>
          )}
        </div>

        {/* Sticky footer */}
        <div className="sticky bottom-0 bg-white border-t px-6 py-3 flex justify-end gap-2">
          <button className="px-4 py-2 border rounded" onClick={onClose}>Cancel</button>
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

ReviewCarouselEditor.propTypes = {
  cfg: PropTypes.object.isRequired,
  setCfg: PropTypes.func.isRequired,
  reviewsRaw: PropTypes.array.isRequired,
  onClose: PropTypes.func.isRequired,
  onSave: PropTypes.func.isRequired,
  saving: PropTypes.bool,
};
