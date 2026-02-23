// frontend/src/components/Dashboard/widgets/CountriesVisitedWidget.jsx
import React, { useState, useEffect, useMemo } from "react";
import PropTypes from "prop-types";
import countryList from "world-countries";
import { feature } from "topojson-client";
import { geoMercator, geoPath } from "d3-geo";
import topoJsonData from "./world-110m.json";

// Helper to read Django's csrftoken cookie
function getCSRFToken() {
  const name = "csrftoken=";
  const cookies = document.cookie.split("; ");
  for (let c of cookies) if (c.startsWith(name)) return c.substring(name.length);
  return "";
}

export default function CountriesVisitedWidget({
  endpoint = "/users/api/profile/countries/",
  updateEndpoint = "/users/api/profile/countries/update/",
}) {
  // Build map from common name → ISO-3 code
  const nameToIso = useMemo(
    () => Object.fromEntries(countryList.map(c => [c.name.common, c.cca3])),
    []
  );

  // Component state
  const [selection, setSelection] = useState([]); // selected country names
  const [modalOpen, setModalOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  // Load initial selection from the API
  useEffect(() => {
    fetch(endpoint, { credentials: "same-origin" })
      .then(r => r.json())
      .then(raw => {
        // Normalize any capital names → common names if needed
        const normalized = raw.map(item => {
          if (nameToIso[item]) return item;
          const found = countryList.find(
            c => Array.isArray(c.capital) &&
            c.capital.some(cap => cap.toLowerCase() === item.toLowerCase())
          );
          return found ? found.name.common : item;
        });
        setSelection(Array.from(new Set(normalized)));
      })
      .catch(console.error);
  }, [endpoint, nameToIso]);

  // All country names & filtered list
  const allNames = useMemo(
    () => countryList.map(c => c.name.common).sort((a, b) => a.localeCompare(b)),
    []
  );
  const filteredNames = allNames.filter(n =>
    n.toLowerCase().includes(filter.toLowerCase())
  );

  // ISO-3 set for coloring map
  const selectedIso3 = useMemo(
    () => new Set(selection.map(n => nameToIso[n]).filter(Boolean)),
    [selection, nameToIso]
  );

  // Toggle a country in selection
  const toggle = name => {
    setSelection(prev =>
      prev.includes(name) ? prev.filter(x => x !== name) : [...prev, name]
    );
  };

  // Persist selection back to server
  const save = async () => {
    setSaving(true);
    try {
      const res = await fetch(updateEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRFToken(),
        },
        body: JSON.stringify({ countries: selection }),
      });
      if (!res.ok) throw new Error("Save failed");
      setMessage("✅ Countries updated!");
      setTimeout(() => setMessage(""), 3000);
      setModalOpen(false);
    } catch (err) {
      alert(err.message);
    } finally {
      setSaving(false);
    }
  };

  // Convert TopoJSON → GeoJSON once
  const geoFeatures = useMemo(
    () => feature(topoJsonData, topoJsonData.objects.countries).features,
    []
  );

  // SVG / projection bits (fixed viewBox with responsive sizing)
  const WIDTH = 960;
  const HEIGHT = 500;
  const projection = useMemo(
    () => geoMercator().scale(160).translate([WIDTH / 2, HEIGHT / 2]).center([0, 10]),
    []
  );
  const path = useMemo(() => geoPath(projection), [projection]);

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex justify-between items-center mb-4 px-2">
        <h3 className="text-xl font-semibold text-gray-800">Countries Visited</h3>
        <button
          draggable={false}
          onMouseDown={e => e.stopPropagation()}
          onClick={() => setModalOpen(true)}
          className="text-sm font-medium text-[var(--soft-teal)] hover:underline"
        >
          Edit
        </button>
      </div>

      {/* Success toast */}
      {message && (
        <div className="fixed bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded shadow">
          {message}
        </div>
      )}

      {/* Map (responsive 16:9 wrapper) */}
      <div className="mb-4">
        <div className="w-full" style={{ aspectRatio: "16 / 9" }}>
          <svg
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="xMidYMid meet"
            className="w-full h-full"
          >
            <g>
              {geoFeatures.map((geo, idx) => {
                const props = geo.properties || {};
                const iso =
                  props.ISO_A3 ||
                  props.iso_a3 ||
                  props.adm0_a3 ||
                  (countryList.find(c => c.ccn3 === geo.id)?.cca3 || null);

                const fill =
                  iso && selectedIso3.has(iso)
                    ? "var(--burnt-orange)"
                    : "#e2e8f0";

                return (
                  <path
                    key={idx}
                    d={path(geo)}
                    fill={fill}
                    stroke="#ffffff"
                    strokeWidth={0.5}
                  />
                );
              })}
            </g>
          </svg>
        </div>
      </div>

      {/* Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-start justify-center z-50 overflow-auto">
          <div className="bg-white rounded-lg shadow-lg w-full max-w-lg max-h-[90vh] flex flex-col p-6 m-4">
            {/* Modal Header */}
            <div className="flex justify-between items-center mb-4">
              <h4 className="text-lg font-semibold">Select Countries</h4>
              <button
                onClick={() => setModalOpen(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ✕
              </button>
            </div>

            {/* Search Filter */}
            <input
              type="text"
              placeholder="Search countries…"
              value={filter}
              onChange={e => setFilter(e.target.value)}
              className="mb-4 p-2 border rounded w-full focus:outline-none focus:ring"
            />

            {/* Checklist */}
            <div className="overflow-y-auto flex-1 mb-4">
              <div className="flex justify-between mb-2">
                <button onClick={() => setSelection([...allNames])} className="text-sm underline">
                  Select all
                </button>
                <button onClick={() => setSelection([])} className="text-sm underline">
                  Clear all
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                {filteredNames.map(name => (
                  <label key={name} className="flex items-center space-x-2">
                    <input
                      type="checkbox"
                      checked={selection.includes(name)}
                      onChange={() => toggle(name)}
                      disabled={saving}
                      className="h-4 w-4"
                    />
                    <span className="text-sm">{name}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Modal Actions */}
            <div className="flex justify-end space-x-2 pt-4 border-t">
              <button
                onClick={() => setModalOpen(false)}
                disabled={saving}
                className="px-4 py-2 border rounded hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                onClick={save}
                disabled={saving}
                className="px-4 py-2 bg-[var(--soft-teal)] text-white rounded hover:bg-teal-700"
              >
                {saving ? "Saving…" : "Save"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

CountriesVisitedWidget.propTypes = {
  endpoint: PropTypes.string,
  updateEndpoint: PropTypes.string,
};