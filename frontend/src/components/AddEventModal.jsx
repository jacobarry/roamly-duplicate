// src/components/AddEventModal.jsx
import React, { useState } from 'react';

export default function AddEventModal({ isOpen, onClose, onSave, defaultDate }) {
  const [date, setDate]         = useState(defaultDate);
  const [startTime, setStart]   = useState('09:00');
  const [endTime, setEnd]       = useState('10:00');
  const [description, setDesc]  = useState('');

  if (!isOpen) return null;

  const handleSubmit = e => {
    e.preventDefault();
    onSave({ date, startTime, endTime, description })
      .then(() => onClose())
      .catch(console.error);
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <form onSubmit={handleSubmit} className="bg-white p-6 rounded shadow-lg w-80">
        <h2 className="text-lg font-bold mb-4">Add Event</h2>

        <label className="block mb-2 text-sm">Date</label>
        <input
          type="date"
          value={date}
          onChange={e => setDate(e.target.value)}
          className="w-full border p-1 rounded mb-4"
        />

        <label className="block mb-2 text-sm">Start Time</label>
        <input
          type="time"
          value={startTime}
          onChange={e => setStart(e.target.value)}
          className="w-full border p-1 rounded mb-4"
        />

        <label className="block mb-2 text-sm">End Time</label>
        <input
          type="time"
          value={endTime}
          onChange={e => setEnd(e.target.value)}
          className="w-full border p-1 rounded mb-4"
        />

        <label className="block mb-2 text-sm">Description</label>
        <textarea
          value={description}
          onChange={e => setDesc(e.target.value)}
          className="w-full border p-1 rounded mb-4"
          rows={3}
        />

        <div className="flex justify-end space-x-2">
          <button type="button" onClick={onClose} className="px-4 py-2 bg-gray-200 rounded">
            Cancel
          </button>
          <button type="submit" className="px-4 py-2 bg-teal-600 text-white rounded">
            Save
          </button>
        </div>
      </form>
    </div>
  );
}
