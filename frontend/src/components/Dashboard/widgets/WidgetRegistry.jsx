// frontend/src/components/Dashboard/widgets/WidgetRegistry.jsx
// One source of truth for all public-profile widgets

// ── Core widgets ─────────────────────────────────────────────────────────────
import CountriesVisitedWidget  from "./CountriesVisitedWidget.jsx";
import SavedGuidesWidget       from "./SavedGuidesWidget.jsx";
import UpcomingTripsWidget     from "./UpcomingTripsWidget.jsx";
import AchievementsWidget      from "./AchievementsWidget.jsx";
import StatsStripWidget        from "./StatsStripWidget.jsx";
import HeroCardWidget          from "./HeroCardWidget.jsx";
import MyInsightsWidget        from "./MyInsightsWidget.jsx";
import ReviewCarouselWidget    from "./ReviewCarousel.jsx";
import FavoritesWidget         from "./FavoritesWidget.jsx";
import BucketListWidget        from "./BucketListWidget.jsx";
import HiddenGemsWidget        from "./HiddenGemsWidget.jsx";
import TipsWidget              from "./TipsWidget.jsx";
import AskMeAboutWidget        from "./AskMeAboutWidget.jsx";

// ── Extras / placeholders ────────────────────────────────────────────────────
import StyleDialWidget         from "./extras/StyleDialWidget.jsx";
import MediaGalleryWidget      from "./extras/MediaGalleryWidget.jsx";
import PlaceholderWidget       from "./extras/PlaceholderWidget.jsx";

export const WIDGETS = {
  // Identity & overview
  "hero":            { label: "Hero Card",              Component: HeroCardWidget,        defaultSize: { w: 12, h: 10 } },
  "stats":           { label: "Stats Strip",            Component: StatsStripWidget,      defaultSize: { w: 12, h: 4 }  },

  // Map & trips
  "country-map":     { label: "Countries Visited",      Component: CountriesVisitedWidget, defaultSize: { w: 12, h: 12 } },
  "upcoming-trips":  { label: "Upcoming Trips",         Component: UpcomingTripsWidget,    defaultSize: { w: 6,  h: 10 } },

  // Reviews & guides
  "review-carousel": { label: "Review Carousel",        Component: ReviewCarouselWidget,   defaultSize: { w: 12, h: 8 }  },
  "saved-guides":    { label: "Saved Guides",           Component: SavedGuidesWidget,      defaultSize: { w: 6,  h: 8 }  },

  // Taste & lists
  "favorites":       { label: "Favorites",              Component: FavoritesWidget,        defaultSize: { w: 6,  h: 10 } },
  "bucket-list":     { label: "Bucket List",            Component: BucketListWidget,       defaultSize: { w: 6,  h: 8 }  },
  "hidden-gems":     { label: "Hidden Gems",            Component: HiddenGemsWidget,       defaultSize: { w: 6,  h: 12 } },

  // Style & media
  "style-dial":      { label: "Travel Style Dial",      Component: StyleDialWidget,        defaultSize: { w: 6,  h: 8 }  },
  "media":           { label: "Media Gallery",          Component: MediaGalleryWidget,     defaultSize: { w: 12, h: 10 } },

  // Knowledge / posts
  "my-insights":     { label: "My Insights",            Component: MyInsightsWidget,       defaultSize: { w: 12, h: 8 }  },

  // (parked for later)
  "tips":            { label: "Tips & Do/Don't",        Component: TipsWidget,             defaultSize: { w: 6,  h: 8 }  },
  "topics":          { label: "Ask Me About…",          Component: AskMeAboutWidget,       defaultSize: { w: 6,  h: 6 }  },

  // Gamification
  "badges":          { label: "Badges & Milestones",    Component: AchievementsWidget,     defaultSize: { w: 4,  h: 6 }  },
};

// Sidebar items for the editor
export const SIDEBAR_ITEMS = Object.entries(WIDGETS).map(([type, v]) => ({
  type,
  label: v.label,
}));

// Helper when rendering by type (safe fallback → Placeholder)
export function getWidgetConfig(type) {
  return WIDGETS[type] || {
    label: String(type || "unknown"),
    Component: PlaceholderWidget,
    defaultSize: { w: 4, h: 4 },
  };
}

// Optional safety net: default export so accidental `import WidgetRegistry from ...`
// won’t crash builds. (It’s an object, not a callable.)
export default { getWidgetConfig, WIDGETS, SIDEBAR_ITEMS };