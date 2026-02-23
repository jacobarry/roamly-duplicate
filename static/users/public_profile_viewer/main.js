/* users/public_profile_viewer/main.js
   Public Profile Viewer (no frameworks, uses bootstrap blob)
   - Rebuilds the grid and renders: Hero, Stats, Review Carousel, Upcoming Trips, Saved Guides
   - Uses only public-safe data from window.PROFILE_BOOTSTRAP (no auth calls)
*/
(function () {
  var mount = document.getElementById("public-profile-viewer");
  if (!mount) return;

  // ---- bootstrap ----
  var boot = window.PROFILE_BOOTSTRAP || {};
  var profile = boot.profile || {};
  var stats = boot.stats || {};
  var layout = Array.isArray(boot.layout) ? boot.layout.slice() : [];
  var pub = (boot.public_data || {});

  // reasonable default layout if missing/empty
  if (layout.length === 0) {
    layout = [
      { i: "hero", type: "hero", x: 0, y: 0, w: 12, h: 10 },
      { i: "stats", type: "stats", x: 0, y: 10, w: 12, h: 4 },
      { i: "reviews", type: "review-carousel", x: 0, y: 14, w: 12, h: 8 },
      { i: "trips", type: "upcoming-trips", x: 0, y: 22, w: 6, h: 10 },
      { i: "guides", type: "saved-guides", x: 6, y: 22, w: 6, h: 10 },
    ];
  }

  // wipe any fallback DOM the template added
  mount.innerHTML = "";

  // grid container
  var grid = document.createElement("div");
  grid.id = "ppv-grid";
  mount.appendChild(grid);

  // helpers
  function colSpan(w) { return Math.max(1, Math.min(12, Number.isFinite(w) ? w : 4)); }
  function colStart(x) { return Math.max(1, (Number.isFinite(x) ? x : 0) + 1); }
  function rowOrder(y) { return Number.isFinite(y) ? y : 0; }

  function cardBase(item, extraClass) {
    var card = document.createElement("section");
    card.className = "card " + (extraClass || "");
    card.style.gridColumn = colStart(item.x) + " / span " + colSpan(item.w);
    card.style.order = rowOrder(item.y);
    return card;
  }

  // ---- widgets ----
  function renderHero(item) {
    var card = cardBase(item, "hero");

    var wrap = document.createElement("div");
    wrap.className = "hero-img-wrap";

    var img = document.createElement("img");
    img.className = "hero-img";
    img.alt = "Cover";
    img.src = profile.coverPhotoUrl || "";
    wrap.appendChild(img);

    var overlay = document.createElement("div");
    overlay.className = "hero-overlay";

    var av = document.createElement("div");
    av.className = "hero-avatar";
    if (profile.avatarUrl) {
      var avImg = document.createElement("img");
      avImg.src = profile.avatarUrl;
      avImg.alt = "Avatar";
      av.appendChild(avImg);
    }
    overlay.appendChild(av);

    var text = document.createElement("div");
    var name = document.createElement("h1");
    name.className = "hero-name";
    name.textContent =
      profile.display_name ||
      [profile.first_name, profile.last_name].filter(Boolean).join(" ") ||
      (profile.user && profile.user.email) ||
      "Traveler";
    text.appendChild(name);

    if (profile.tagline) {
      var tag = document.createElement("p");
      tag.className = "hero-tagline";
      tag.textContent = profile.tagline;
      text.appendChild(tag);
    }

    overlay.appendChild(text);
    card.appendChild(wrap);
    card.appendChild(overlay);
    return card;
  }

  function renderStats(item) {
    var card = cardBase(item, "pad");
    var title = document.createElement("h3");
    title.className = "grid-title";
    title.textContent = "Stats";
    card.appendChild(title);

    var row = document.createElement("div");
    row.className = "stats-row";

    function statBox(num, lab) {
      var s = document.createElement("div");
      s.className = "stat";
      var n = document.createElement("div");
      n.className = "num";
      n.textContent = num;
      var l = document.createElement("div");
      l.className = "lab";
      l.textContent = lab;
      s.appendChild(n);
      s.appendChild(l);
      return s;
    }

    row.appendChild(statBox(stats.review_count || 0, "Reviews"));
    row.appendChild(
      statBox(
        stats.avg_worthiness != null ? stats.avg_worthiness : 0,
        "Avg Worthiness"
      )
    );
    row.appendChild(statBox(stats.followers || 0, "Followers"));
    row.appendChild(statBox(stats.following || 0, "Following"));

    card.appendChild(row);
    return card;
  }

  function renderReviewCarousel(item) {
    var data = Array.isArray(pub.recent_reviews) ? pub.recent_reviews : [];
    var card = cardBase(item, "pad");
    var title = document.createElement("h3");
    title.className = "grid-title";
    title.textContent = "Review Carousel";
    card.appendChild(title);

    if (data.length === 0) {
      var p = document.createElement("p");
      p.className = "placeholder";
      p.textContent = "No reviews yet.";
      card.appendChild(p);
      return card;
    }

    var list = document.createElement("div");
    list.style.display = "grid";
    list.style.gridTemplateColumns = "repeat(3, minmax(0,1fr))";
    list.style.gap = "12px";

    data.slice(0, 9).forEach(function (r) {
      var itemCard = document.createElement("div");
      itemCard.className = "card pad";

      var name = document.createElement("div");
      name.className = "title";
      name.textContent = r.place_name || "Unknown place";
      itemCard.appendChild(name);

      var meta = document.createElement("div");
      meta.className = "muted";
      meta.style.fontSize = "12px";
      var rating =
        (r.rating != null ? String(r.rating) : "-") + " / 5";
      var created = (r.created_at || "").split("T")[0] || "";
      meta.textContent = "Rating: " + rating + (created ? " • " + created : "");
      itemCard.appendChild(meta);

      list.appendChild(itemCard);
    });

    card.appendChild(list);
    return card;
  }

  function renderUpcomingTrips(item) {
    var data = Array.isArray(pub.upcoming_trips) ? pub.upcoming_trips : [];
    var card = cardBase(item, "pad");
    var title = document.createElement("h3");
    title.className = "grid-title";
    title.textContent = "Upcoming Trips";
    card.appendChild(title);

    if (data.length === 0) {
      var p = document.createElement("p");
      p.className = "placeholder";
      p.textContent = "No upcoming trips yet.";
      card.appendChild(p);
      return card;
    }

    var list = document.createElement("div");
    list.style.display = "grid";
    list.style.gridTemplateColumns = "repeat(1, minmax(0,1fr))";
    list.style.gap = "10px";

    data.forEach(function (t) {
      var row = document.createElement("div");
      row.style.display = "flex";
      row.style.alignItems = "center";
      row.style.gap = "10px";

      if (t.imageUrl) {
        var imgw = document.createElement("div");
        imgw.style.width = "56px";
        imgw.style.height = "42px";
        imgw.style.borderRadius = "8px";
        imgw.style.overflow = "hidden";
        imgw.style.background = "#e5e7eb";
        var im = document.createElement("img");
        im.src = t.imageUrl;
        im.alt = t.destination || "trip";
        im.style.width = "100%";
        im.style.height = "100%";
        im.style.objectFit = "cover";
        imgw.appendChild(im);
        row.appendChild(imgw);
      }

      var info = document.createElement("div");
      var where = document.createElement("div");
      where.className = "title";
      where.textContent = t.destination || "Trip";
      var when = document.createElement("div");
      when.className = "muted";
      when.style.fontSize = "12px";
      var sd = (t.start_date || "").split("T")[0];
      var ed = (t.end_date || "").split("T")[0];
      when.textContent = [sd, ed].filter(Boolean).join(" → ");
      info.appendChild(where);
      info.appendChild(when);

      row.appendChild(info);
      list.appendChild(row);
    });

    card.appendChild(list);
    return card;
  }

  function renderSavedGuides(item) {
    var data = Array.isArray(pub.saved_guides) ? pub.saved_guides : [];
    var card = cardBase(item, "pad");
    var title = document.createElement("h3");
    title.className = "grid-title";
    title.textContent = "Saved Guides";
    card.appendChild(title);

    if (data.length === 0) {
      var p = document.createElement("p");
      p.className = "placeholder";
      p.textContent = "No saved guides yet.";
      card.appendChild(p);
      return card;
    }

    var list = document.createElement("div");
    list.style.display = "grid";
    list.style.gridTemplateColumns = "repeat(2, minmax(0,1fr))";
    list.style.gap = "12px";

    data.forEach(function (g) {
      var item = document.createElement("div");
      item.className = "card";
      item.style.display = "grid";
      item.style.gridTemplateColumns = "96px 1fr";
      item.style.gap = "10px";
      item.style.overflow = "hidden";

      var imgw = document.createElement("div");
      imgw.style.width = "96px";
      imgw.style.height = "72px";
      imgw.style.background = "#e5e7eb";
      var im;
      if (g.imageUrl) {
        im = document.createElement("img");
        im.src = g.imageUrl;
        im.alt = g.title || "Guide";
        im.style.width = "100%";
        im.style.height = "100%";
        im.style.objectFit = "cover";
        imgw.appendChild(im);
      }
      item.appendChild(imgw);

      var info = document.createElement("div");
      info.style.padding = "10px";
      var name = document.createElement("div");
      name.className = "title";
      name.textContent = g.title || "Guide";
      var meta = document.createElement("div");
      meta.className = "muted";
      meta.style.fontSize = "12px";
      meta.textContent = g.saved_at ? "Saved " + g.saved_at : "";
      info.appendChild(name);
      info.appendChild(meta);

      item.appendChild(info);
      list.appendChild(item);
    });

    card.appendChild(list);
    return card;
  }

  function renderPlaceholder(item, label) {
    var card = cardBase(item, "pad");
    var title = document.createElement("h3");
    title.className = "grid-title";
    title.textContent = label || "Widget";
    card.appendChild(title);

    var p = document.createElement("p");
    p.className = "placeholder";
    p.textContent = "Coming soon.";
    card.appendChild(p);
    return card;
  }

  var LABELS = {
    "review-carousel": "Review Carousel",
    "upcoming-trips": "Upcoming Trips",
    "saved-guides": "Saved Guides",
    "style-dial": "Style Dial",
    topics: "Ask Me",
    "country-map": "Countries",
    bio: "Bio",
    reviews: "Reviews",
    trips: "Trips",
    guides: "Guides",
  };

  // render according to layout
  layout.forEach(function (item) {
    var type = (item.type || "").toLowerCase();
    var el;
    if (type === "hero") el = renderHero(item);
    else if (type === "stats") el = renderStats(item);
    else if (type === "review-carousel") el = renderReviewCarousel(item);
    else if (type === "upcoming-trips") el = renderUpcomingTrips(item);
    else if (type === "saved-guides") el = renderSavedGuides(item);
    else el = renderPlaceholder(item, LABELS[type] || type || "Widget");
    grid.appendChild(el);
  });
})();