// static/js/places_autocomplete.js
(function () {
  function debounce(fn, delay) {
    let timer = null;
    return function (...args) {
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(this, args), delay);
    };
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  /**
   * Attach place autocomplete to a text input.
   *
   * Options:
   *   inputId:   required - ID of the visible text input
   *   hiddenId:  optional - ID of hidden field storing Place.pk (preferred if present)
   *   hiddenName optional - name of hidden field storing Place.pk (fallback, default "place")
   *   onResolved optional - callback(placePayload) when resolved
   *   minChars   optional - minimum characters to search (default 3)
   *   limit      optional - max suggestions to show (default 8)
   */
  function attachPlaceAutocomplete(options) {
    const opts = options || {};
    const inputId = opts.inputId;
    const hiddenId = opts.hiddenId;
    const hiddenName = opts.hiddenName || "place";
    const onResolved = typeof opts.onResolved === "function" ? opts.onResolved : function () {};
    const minChars = Number.isFinite(opts.minChars) ? opts.minChars : 3;
    const limit = Number.isFinite(opts.limit) ? opts.limit : 8;

    const input = document.getElementById(inputId);
    if (!input) return;

    const form = input.form || input.closest("form");

    // Find hidden field for Place PK (prefer explicit hiddenId)
    let hidden = null;
    if (hiddenId) hidden = document.getElementById(hiddenId);
    if (!hidden && form) hidden = form.querySelector(`input[name="${hiddenName}"]`);
    if (!hidden && form) {
      hidden = document.createElement("input");
      hidden.type = "hidden";
      hidden.name = hiddenName;
      form.appendChild(hidden);
    }
    if (!hidden) return;

    // Create dropdown container (do NOT re-parent the input; just append into its parent)
    const parent = input.parentElement || input.parentNode;
    if (!parent) return;

    // Ensure parent can anchor an absolutely positioned dropdown
    try {
      const pos = window.getComputedStyle(parent).position;
      if (pos === "static") parent.style.position = "relative";
    } catch (e) {}

    const box = document.createElement("div");
    box.className = "places-autocomplete-dropdown";
    box.style.position = "absolute";
    box.style.left = "0";
    box.style.right = "0";
    box.style.top = "100%";
    box.style.zIndex = "9999";
    box.style.background = "white";
    box.style.border = "1px solid rgba(148, 163, 184, 0.6)";
    box.style.borderRadius = "0.75rem";
    box.style.boxShadow = "0 10px 25px rgba(15,23,42,0.15)";
    box.style.marginTop = "0.35rem";
    box.style.maxHeight = "16rem";
    box.style.overflowY = "auto";
    box.style.display = "none";
    box.style.padding = "0.25rem";

    // Prevent blur-hide before click registers
    box.addEventListener("mousedown", (e) => {
      e.preventDefault();
    });

    parent.appendChild(box);

    let currentResults = [];
    let activeIndex = -1;
    let lastQuery = "";
    let lastFetchId = 0;
    let aborter = null;

    function hide() {
      box.style.display = "none";
      box.innerHTML = "";
      currentResults = [];
      activeIndex = -1;
    }

    function show() {
      if (currentResults.length) box.style.display = "block";
    }

    function setActive(idx) {
      activeIndex = idx;
      const items = box.querySelectorAll("[data-idx]");
      items.forEach((el) => {
        const i = parseInt(el.getAttribute("data-idx"), 10);
        if (i === activeIndex) {
          el.style.background = "#f1f5f9"; // slate-100
        } else {
          el.style.background = "white";
        }
      });
    }

    function render(results, q) {
      const arr = Array.isArray(results) ? results.slice(0, limit) : [];
      currentResults = arr;
      activeIndex = -1;
      box.innerHTML = "";

      if (!arr.length) {
        hide();
        return;
      }

      // Header (small, helpful)
      const header = document.createElement("div");
      header.style.padding = "0.35rem 0.5rem";
      header.style.fontSize = "0.72rem";
      header.style.color = "#64748b";
      header.textContent = `Results for “${q}”`;
      box.appendChild(header);

      arr.forEach((r, idx) => {
        const item = document.createElement("button");
        item.type = "button";
        item.setAttribute("data-idx", String(idx));
        item.style.display = "block";
        item.style.width = "100%";
        item.style.textAlign = "left";
        item.style.padding = "0.5rem 0.6rem";
        item.style.borderRadius = "0.6rem";
        item.style.border = "0";
        item.style.background = "white";
        item.style.cursor = "pointer";

        const name = escapeHtml(r.name || "");
        const subtitle = r.subtitle ? escapeHtml(r.subtitle) : "";
        item.innerHTML = `
          <div style="font-weight: 600; color: #0f172a; line-height: 1.2;">${name || "(unnamed)"}</div>
          ${subtitle ? `<div style="font-size: 0.78rem; color: #64748b; line-height: 1.2; margin-top: 2px;">${subtitle}</div>` : ""}
        `.trim();

        item.addEventListener("mouseenter", () => setActive(idx));
        item.addEventListener("mouseleave", () => setActive(-1));
        item.addEventListener("click", () => pickResult(idx));

        box.appendChild(item);
      });

      box.style.display = "block";
    }

    const search = debounce(function () {
      const q = input.value.trim();
      hidden.value = ""; // reset until resolved
      lastQuery = q;

      if (!q || q.length < minChars) {
        hide();
        return;
      }

      // Cancel prior request
      if (aborter) aborter.abort();
      aborter = new AbortController();

      const fetchId = ++lastFetchId;

      // Optional: show a minimal loading state
      box.innerHTML = `<div style="padding:0.6rem 0.7rem; font-size:0.82rem; color:#64748b;">Searching…</div>`;
      box.style.display = "block";

      fetch(`/places/api/autocomplete?q=${encodeURIComponent(q)}`, {
        credentials: "same-origin",
        signal: aborter.signal,
      })
        .then((r) => (r.ok ? r.json() : []))
        .then((data) => {
          // Ignore stale responses
          if (fetchId !== lastFetchId) return;
          if (!Array.isArray(data)) data = [];
          render(data, q);
        })
        .catch((err) => {
          if (err && err.name === "AbortError") return;
          hide();
        });
    }, 220);

    function pickResult(idx) {
      const item = currentResults[idx];
      if (!item) return;

      // Make the UI feel crisp immediately
      input.value = item.name || item.subtitle || "";
      hide();

      const url = `/places/api/resolve?source=${encodeURIComponent(item.source)}&external_id=${encodeURIComponent(item.external_id)}`;

      fetch(url, { credentials: "same-origin" })
        .then((r) => (r.ok ? r.json() : null))
        .then((place) => {
          if (!place) return;
          hidden.value = place.id;

          // Prefer the backend’s best display string
          input.value = place.display_name || place.name || input.value;

          try {
            onResolved(place);
          } catch (e) {
            console.error(e);
          }
        })
        .catch(() => {});
    }

    // Keyboard navigation
    input.addEventListener("keydown", (e) => {
      if (box.style.display !== "block" || !currentResults.length) return;

      if (e.key === "ArrowDown") {
        e.preventDefault();
        const next = Math.min(activeIndex + 1, currentResults.length - 1);
        setActive(next);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        const prev = Math.max(activeIndex - 1, 0);
        setActive(prev);
      } else if (e.key === "Enter") {
        if (activeIndex >= 0) {
          e.preventDefault();
          pickResult(activeIndex);
        }
      } else if (e.key === "Escape") {
        hide();
      }
    });

    input.addEventListener("input", search);

    // Hide dropdown on blur (small delay so click still registers, but we also mousedown-prevented)
    input.addEventListener("blur", () => {
      setTimeout(() => hide(), 120);
    });

    input.addEventListener("focus", () => {
      if (currentResults.length) show();
    });

    // Close on outside click
    document.addEventListener("click", (e) => {
      if (e.target === input) return;
      if (box.contains(e.target)) return;
      hide();
    });
  }

  window.attachPlaceAutocomplete = attachPlaceAutocomplete;
})();