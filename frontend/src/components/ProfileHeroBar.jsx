// frontend/src/components/ProfileHeroBar.jsx
import React from "react";
import HeroBanner from "./HeroBanner"; // adjust path if your HeroBanner lives elsewhere

/**
 * props.profile can include:
 * { name, location, tagline, avatarUrl, coverUrl }
 */
export default function ProfileHeroBar({ profile = {}, loading = false }) {
  const name      = profile.name || "Your Name";
  const location  = profile.location || "";
  const tagline   = profile.tagline || "";
  const avatarUrl = profile.avatarUrl || "/static/users/default-avatar.png";
  const coverUrl  = profile.coverUrl || profile.coverPhoto || "/static/img/fallback.jpg";

  return (
    <div className="relative rounded-xl overflow-hidden">
      {/* Reuse your existing hero component */}
      <HeroBanner
        src={coverUrl}
        title={null}
        subtitle={null}
        height="lg"
        align="bottom-left"
        darken={0.40}
        className="rounded-xl"
        fallback="/static/img/fallback.jpg"
      />

      {/* Overlayed profile block */}
      <div className="absolute inset-0 flex items-end">
        <div className="px-4 pb-4 md:px-6 md:pb-6 flex items-center gap-4">
          {loading ? (
            <div className="h-20 w-20 md:h-24 md:w-24 rounded-full bg-white/60 animate-pulse" />
          ) : (
            <img
              src={avatarUrl}
              alt={`${name} avatar`}
              className="h-20 w-20 md:h-24 md:w-24 rounded-full object-cover ring-2 ring-white shadow"
            />
          )}

          <div className="min-w-0 text-white drop-shadow">
            <div className="text-xl md:text-3xl font-semibold truncate">
              {loading ? " " : name}
            </div>

            {(location || tagline) && (
              <div className="text-sm md:text-base opacity-90 truncate">
                {[location, tagline].filter(Boolean).join(" • ")}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}