// frontend/src/components/Dashboard/widgets/HeroCardWidget.jsx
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

/* Make image URLs robust */
function toUrl(v) {
  if (!v || typeof v !== "string") return null;
  if (v.startsWith("http://") || v.startsWith("https://") || v.startsWith("/")) return v;
  // common case from Django FileField: "profiles/13/avatar/IMG_xxx.jpg"
  return `/media/${v.replace(/^\/+/, "")}`;
}

export default function HeroCardWidget({
  profileEndpoint = "/users/api/profile/data/",
  configEndpoint = "/users/api/profile/widgets-data/hero/",
  coverEndpoint = "/users/api/profile/cover-position/",
  draftMode = true,
}) {
  const [profile, setProfile] = useState({
    first_name: "",
    last_name: "",
    display_name: "",
    tagline: "",
    hometown: "",
    favorite_location: "",
    avatarUrl: null,
    coverPhotoUrl: null,
    coverPositionX: 50,
    coverPositionY: 50,
    badges: [],
  });

  const [cfg, setCfg] = useState({
    tagline: "",
    vAlign: "center",
    hAlign: "center",
    showLocation: true,
    showBadges: true,
  });

  const [pos, setPos] = useState({ x: 50, y: 50 });
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState("");

  // Load profile (map a bunch of possible backend keys)
  useEffect(() => {
    let ignore = false;
    fetch(profileEndpoint, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : {}))
      .then((data) => {
        if (ignore) return;

        const pick = (...keys) => keys.map((k) => data?.[k]).find((v) => v !== undefined && v !== null);

        const avatarRaw = pick("avatarUrl", "avatar_url", "avatar", "profile_picture", "photo");
        const coverRaw = pick("coverPhotoUrl", "cover_photo_url", "cover", "cover_photo", "banner", "banner_url");

        const coverX = Number(pick("coverPositionX", "cover_position_x", "cover_x", "coverX") ?? 50);
        const coverY = Number(pick("coverPositionY", "cover_position_y", "cover_y", "coverY") ?? 50);

        const next = {
          first_name: pick("first_name", "firstName") || "",
          last_name: pick("last_name", "lastName") || "",
          display_name: pick("display_name", "displayName") || "",
          tagline: pick("tagline", "bio") || "",
          hometown: pick("hometown", "city") || "",
          favorite_location: pick("favorite_location", "location", "location_name") || "",
          avatarUrl: toUrl(avatarRaw),
          coverPhotoUrl: toUrl(coverRaw),
          coverPositionX: Number.isFinite(coverX) ? coverX : 50,
          coverPositionY: Number.isFinite(coverY) ? coverY : 50,
          badges: Array.isArray(pick("badges", "achievements", "milestones")) ? pick("badges", "achievements", "milestones") : [],
        };

        setProfile((p) => ({ ...p, ...next }));
        setPos({ x: next.coverPositionX, y: next.coverPositionY });
        setCfg((c) => ({ ...c, tagline: next.tagline || c.tagline }));
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, [profileEndpoint]);

  // Load saved widget config
  useEffect(() => {
    let ignore = false;
    fetch(configEndpoint, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (ignore || !data) return;
        const oldAlign = ["left", "center", "right"].includes(data.alignment) ? data.alignment : undefined;
        setCfg((c) => ({
          ...c,
          tagline: typeof data.tagline === "string" ? data.tagline : c.tagline,
          vAlign: ["top", "center", "bottom"].includes(data.vAlign) ? data.vAlign : c.vAlign,
          hAlign: ["left", "center", "right"].includes(data.hAlign) ? data.hAlign : oldAlign || c.hAlign,
          showLocation: typeof data.showLocation === "boolean" ? data.showLocation : c.showLocation,
          showBadges: typeof data.showBadges === "boolean" ? data.showBadges : c.showBadges,
        }));
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, [configEndpoint]);

  const displayName = useMemo(() => {
    if (profile.display_name && profile.display_name.trim()) return profile.display_name.trim();
    const full = [profile.first_name, profile.last_name].filter(Boolean).join(" ").trim();
    return full || "Traveler";
  }, [profile.display_name, profile.first_name, profile.last_name]);

  const finalTagline = useMemo(() => (cfg.tagline || "").trim() || (profile.tagline || ""), [cfg.tagline, profile.tagline]);

  const locationText = useMemo(
    () => (profile.hometown || profile.favorite_location || "").trim(),
    [profile.hometown, profile.favorite_location]
  );

  const vClass = cfg.vAlign === "top" ? "items-start" : cfg.vAlign === "bottom" ? "items-end" : "items-center";
  const hClass = cfg.hAlign === "left" ? "justify-start" : cfg.hAlign === "right" ? "justify-end" : "justify-center";
  const textClass = cfg.hAlign === "left" ? "text-left" : cfg.hAlign === "right" ? "text-right" : "text-center";

  const safeX = Number.isFinite(pos.x) ? Math.max(0, Math.min(100, pos.x)) : 50;
  const safeY = Number.isFinite(pos.y) ? Math.max(0, Math.min(100, pos.y)) : 50;

  async function saveConfig() {
    setSaving(true);
    try {
      const p1 = fetch(configEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
        body: JSON.stringify({
          tagline: cfg.tagline || "",
          vAlign: ["top", "center", "bottom"].includes(cfg.vAlign) ? cfg.vAlign : "center",
          hAlign: ["left", "center", "right"].includes(cfg.hAlign) ? cfg.hAlign : "center",
          showLocation: !!cfg.showLocation,
          showBadges: !!cfg.showBadges,
        }),
      });

      const p2 = fetch(coverEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
        body: JSON.stringify({ x: safeX, y: safeY }),
      });

      const res = await Promise.all([p1, p2]);
      if (!res.every((r) => r.ok)) throw new Error("Save failed");
      setOpen(false);
      setToast("Saved!");
      setTimeout(() => setToast(""), 2000);
    } catch (e) {
      alert(e.message || "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="relative w-full h-full">
      {toast && <div className="fixed bottom-4 right-4 bg-green-600 text-white px-3 py-2 rounded shadow">{toast}</div>}

      <div className="relative w-full h-64 sm:h-80 md:h-96 rounded-xl overflow-hidden shadow">
        {profile.coverPhotoUrl ? (
          <img
            src={profile.coverPhotoUrl}
            alt="Cover"
            className="absolute inset-0 w-full h-full object-cover"
            style={{ objectPosition: `${safeX}% ${safeY}%` }}
          />
        ) : (
          <div className="absolute inset-0 bg-gradient-to-br from-gray-200 to-gray-300" />
        )}

        <div className="absolute inset-0 bg-gradient-to-t from-black/55 via-black/25 to-transparent" />

        <div className={`absolute inset-0 flex ${vClass} ${hClass} p-6 sm:p-8 md:p-10`}>
          <div className={`flex flex-col gap-2 sm:gap-3 max-w-3xl ${textClass}`}>
            {profile.avatarUrl && (
              <img
                src={profile.avatarUrl}
                alt={displayName}
                className="w-20 h-20 sm:w-24 sm:h-24 rounded-full border-4 border-white shadow-lg mx-auto md:mx-0"
              />
            )}

            <h1 className="text-white font-bold text-2xl sm:text-3xl md:text-4xl drop-shadow">{displayName}</h1>

            {finalTagline ? (
              <p className="text-white/90 text-sm sm:text-base md:text-lg drop-shadow">{finalTagline}</p>
            ) : null}

            {cfg.showLocation && locationText && (
              <div className="text-white/85 text-xs sm:text-sm flex items-center gap-2 justify-center md:justify-start">
                <span aria-hidden>📍</span>
                <span>{locationText}</span>
              </div>
            )}
          </div>
        </div>

        {draftMode && (
          <div className="absolute top-3 right-3">
            <button
              className="px-3 py-1.5 text-sm bg-white/90 hover:bg-white rounded shadow"
              onClick={() => setOpen(true)}
              draggable={false}
              title="Edit hero"
              type="button"
            >
              Edit
            </button>
          </div>
        )}
      </div>

      {draftMode && open && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-start justify-center overflow-y-auto" onClick={() => setOpen(false)}>
          <div
            className="bg-white rounded-lg w-full max-w-xl m-4 p-0 shadow-lg"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
          >
            <div className="sticky top-0 z-10 bg-white border-b px-6 py-4 flex items-center justify-between">
              <h4 className="text-lg font-semibold">Edit Hero</h4>
              <button className="text-gray-400 hover:text-gray-600" onClick={() => setOpen(false)}>
                ✕
              </button>
            </div>

            <div className="px-6 py-4 overflow-y-auto max-h-[70vh]">
              <div className="mb-4">
                <label className="block text-sm font-medium mb-1">Tagline</label>
                <input
                  className="w-full border rounded p-2"
                  placeholder="e.g., Slow-traveling food nerd. Ask me about Japan rail."
                  value={cfg.tagline}
                  onChange={(e) => setCfg((c) => ({ ...c, tagline: e.target.value }))}
                  onMouseDown={(e) => e.stopPropagation()}
                  onPointerDown={(e) => e.stopPropagation()}
                  draggable={false}
                />
                <p className="text-xs text-gray-500 mt-1">Tip: keep it to 80–120 characters.</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-sm font-medium mb-1">Vertical position</label>
                  <div className="flex gap-2">
                    {["top", "center", "bottom"].map((opt) => (
                      <button
                        key={opt}
                        className={`px-3 py-1 border rounded ${cfg.vAlign === opt ? "bg-gray-100 border-gray-600" : ""}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          setCfg((c) => ({ ...c, vAlign: opt }));
                        }}
                        onMouseDown={(e) => e.stopPropagation()}
                        onPointerDown={(e) => e.stopPropagation()}
                        type="button"
                        draggable={false}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium mb-1">Horizontal position</label>
                  <div className="flex gap-2">
                    {["left", "center", "right"].map((opt) => (
                      <button
                        key={opt}
                        className={`px-3 py-1 border rounded ${cfg.hAlign === opt ? "bg-gray-100 border-gray-600" : ""}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          setCfg((c) => ({ ...c, hAlign: opt }));
                        }}
                        onMouseDown={(e) => e.stopPropagation()}
                        onPointerDown={(e) => e.stopPropagation()}
                        type="button"
                        draggable={false}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-4 mb-4">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={!!cfg.showLocation}
                    onChange={(e) => setCfg((c) => ({ ...c, showLocation: e.target.checked }))}
                    onMouseDown={(e) => e.stopPropagation()}
                    onPointerDown={(e) => e.stopPropagation()}
                  />
                  Show location
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={!!cfg.showBadges}
                    onChange={(e) => setCfg((c) => ({ ...c, showBadges: e.target.checked }))}
                    onMouseDown={(e) => e.stopPropagation()}
                    onPointerDown={(e) => e.stopPropagation()}
                  />
                  Show badges
                </label>
              </div>

              {/* Crop steppers – unchanged */}
              {/* ... keep your Stepper component here if you like it ... */}
            </div>

            <div className="sticky bottom-0 bg-white border-t px-6 py-3 flex justify-end gap-2">
              <button className="px-4 py-2 border rounded" onClick={() => setOpen(false)}>
                Cancel
              </button>
              <button className="px-4 py-2 bg-[var(--soft-teal)] text-white rounded" onClick={saveConfig} disabled={saving}>
                {saving ? "Saving…" : "Save"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

HeroCardWidget.propTypes = {
  profileEndpoint: PropTypes.string,
  configEndpoint: PropTypes.string,
  coverEndpoint: PropTypes.string,
  draftMode: PropTypes.bool,
};