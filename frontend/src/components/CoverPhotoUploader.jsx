import React, { useState, useEffect } from 'react';

export default function CoverPhotoUploader({ src = null, disabled = false, onSave, onCancel }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [preview, setPreview] = useState(src);
  const [uploading, setUploading] = useState(false);

  // Reset preview when src changes
  useEffect(() => {
    setPreview(src);
    setSelectedFile(null);
  }, [src]);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setSelectedFile(file);
    setPreview(URL.createObjectURL(file));
  };

  const handleSave = async () => {
    if (!selectedFile) return;
    setUploading(true);
    const form = new FormData();
    form.append('cover', selectedFile);

    try {
      const res = await fetch('/users/api/profile/cover-photo/', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRFToken': window.CSRF_TOKEN },
        body: form,
      });
      if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
      const json = await res.json();
      if (!json.coverUrl) throw new Error('No coverUrl in response');
      onSave(json.coverUrl);
    } catch (err) {
      console.error(err);
      alert('Failed to upload cover photo');
    } finally {
      setUploading(false);
    }
  };

  const handleCancel = () => {
    setSelectedFile(null);
    setPreview(src);
    onCancel();
  };

  return (
    <div className="relative mb-4">
      <img
        src={preview || ''}
        alt="Cover photo preview"
        className="w-full h-96 object-cover rounded"
      />

      {!disabled && (
        <input
          type="file"
          accept="image/*"
          aria-label="Upload cover photo"
          onChange={handleFileChange}
          disabled={uploading}
          className="absolute inset-0 opacity-0 w-full h-full cursor-pointer"
        />
      )}

      {uploading && (
        <div className="absolute inset-0 bg-black bg-opacity-30 flex items-center justify-center rounded">
          <span className="text-white">Uploading…</span>
        </div>
      )}

      {selectedFile && !uploading && (
        <div className="absolute bottom-2 right-2 flex space-x-2">
          <button
            onClick={handleSave}
            className="px-3 py-1 bg-green-600 text-white rounded"
          >
            Save
          </button>
          <button
            onClick={handleCancel}
            className="px-3 py-1 bg-gray-200 rounded"
          >
            Cancel
          </button>
        </div>
      )}
    </div>
  );
}


