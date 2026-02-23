// frontend/src/components/Dashboard/widgets/BioWidget.jsx
import React, { useEffect, useState } from "react";

/**
 * A super-simple “About Me” block.
 * It fetches the profile text from `/users/api/profile/data/`
 * and shows first-name / last-name + bio.
 */
export default function BioWidget() {
  const [data, setData] = useState({
    first_name: "",
    last_name: "",
    bio: "",
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("/users/api/profile/data/", { credentials: "same-origin" })
      .then((res) => res.json())
      .then((json) => setData(json))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-sm text-gray-400">Loading…</p>;

  return (
    <>
      <h2 className="font-bold text-lg mb-2">
        About {data.first_name} {data.last_name}
      </h2>
      <p className="text-gray-700 whitespace-pre-line">
        {data.bio || "—"}
      </p>
    </>
  );
}
