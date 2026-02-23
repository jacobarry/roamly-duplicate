// frontend/src/components/Dashboard/widgets/extras/PlaceholderWidget.jsx
import React from "react";
import PropTypes from "prop-types";

export default function PlaceholderWidget({ title = "Widget", note }) {
  return (
    <div className="flex flex-col h-full bg-white rounded-lg shadow p-4">
      <h3 className="text-lg font-semibold mb-2">{title}</h3>
      <div className="text-sm text-gray-500">
        {note || "Coming soon. You can place and size this now; content will appear when implemented."}
      </div>
    </div>
  );
}
PlaceholderWidget.propTypes = {
  title: PropTypes.string,
  note:  PropTypes.string,
};
