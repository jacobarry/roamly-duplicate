// frontend/src/components/Dashboard/widgets/TopDestinationsMap.jsx
import React, { useEffect } from 'react';
import PropTypes from 'prop-types';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';

// fix default icon paths
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: require('leaflet/dist/images/marker-icon-2x.png'),
  iconUrl: require('leaflet/dist/images/marker-icon.png'),
  shadowUrl: require('leaflet/dist/images/marker-shadow.png'),
});

// helper to recenter map to bounds
function FitBounds({ points }) {
  const map = useMap();
  useEffect(() => {
    if (points.length > 0) {
      const bounds = L.latLngBounds(points.map(p => [p.lat, p.lng]));
      map.fitBounds(bounds, { padding: [20, 20] });
    }
  }, [map, points]);
  return null;
}

export default function TopDestinationsMap({ destinations }) {
  // destinations: [{ id, lat, lng, name, avgRating }]
  const points = destinations.map(d => ({ lat: d.lat, lng: d.lng }));

  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-medium text-[var(--charcoal-gray)] mb-4">
        Top Destinations
      </h3>
      <div className="h-48 w-full rounded overflow-hidden">
        <MapContainer
          className="h-full w-full"
          center={[0, 0]}
          zoom={2}
          scrollWheelZoom={false}
        >
          <TileLayer
            attribution='&copy; OpenStreetMap contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {destinations.map((d) => (
            <Marker key={d.id} position={[d.lat, d.lng]}>
              <Popup>
                <strong>{d.name}</strong><br/>
                Avg Rating: {d.avgRating}/5
              </Popup>
            </Marker>
          ))}
          <FitBounds points={points} />
        </MapContainer>
      </div>
    </div>
  );
}

TopDestinationsMap.propTypes = {
  destinations: PropTypes.arrayOf(PropTypes.shape({
    id:       PropTypes.number.isRequired,
    lat:      PropTypes.number.isRequired,
    lng:      PropTypes.number.isRequired,
    name:     PropTypes.string.isRequired,
    avgRating:PropTypes.number.isRequired,
  })).isRequired,
};
