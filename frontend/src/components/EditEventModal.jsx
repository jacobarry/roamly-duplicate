// src/components/EditEventModal.jsx
import React, { useEffect, useRef, useState } from 'react'

export default function EditEventModal({ open, onClose, item, onSave, onDelete }) {
  const [start, setStart] = useState(item?.startTime || item?.start_time || '09:00')
  const [end, setEnd] = useState(item?.endTime || item?.end_time || '10:00')
  const [text, setText] = useState(item?.title || item?.description || '')
  const [error, setError] = useState('')
  const firstInputRef = useRef(null)

  // Sync state when item/open changes
  useEffect(() => {
    if (!open) return
    setStart(item?.startTime || item?.start_time || '09:00')
    setEnd(item?.endTime || item?.end_time || '10:00')
    setText(item?.title || item?.description || '')
    setError('')
  }, [open, item])

  // Lock page scroll while open
  useEffect(() => {
    if (!open) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [open])

  // Focus first field when opening
  useEffect(() => {
    if (open) firstInputRef.current?.focus()
  }, [open])

  // Close on ESC
  useEffect(() => {
    if (!open) return
    function onKey(e) {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open || !item) return null

  const title  = item?.title || item?.description || ''
  const website = item?.website || item?.website_url || item?.suggestion_website || null
  const photo   = item?.photo_url || item?.suggestion_photo_url || null

  function toMinutes(hm) {
    if (!hm || !/^\d{2}:\d{2}$/.test(hm)) return null
    const [H, M] = hm.split(':').map(Number)
    return H * 60 + M
  }

  function mapsFallbackLink() {
    const q = encodeURIComponent(title || text || 'destination')
    return `https://www.google.com/maps/search/?api=1&query=${q}`
  }

  function validate() {
    const s = toMinutes(start)
    const e = toMinutes(end)
    if (s == null || e == null) {
      setError('Please enter valid HH:MM times.')
      return false
    }
    if (e <= s) {
      setError('End time must be after start time.')
      return false
    }
    setError('')
    return true
  }

  async function handleSave(e) {
    e?.preventDefault()
    if (!validate()) return
    await onSave?.({ start_time: start, end_time: end, description: text })
  }

  async function handleDelete() {
    // (optional) confirmation
    if (window.confirm('Delete this event?')) {
      await onDelete?.()
    }
  }

  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label="Edit event">
      {/* backdrop */}
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />

      {/* panel */}
      <div
        className="absolute left-1/2 top-1/2 w-[92vw] max-w-2xl -translate-x-1/2 -translate-y-1/2 rounded-xl bg-white shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}    // keep clicks inside from closing
      >
        {/* header */}
        <div className="flex items-center justify-between px-4 py-3 border-b">
          <div className="font-semibold truncate" title={title || text || 'Edit event'}>
            {title || text || 'Edit event'}
          </div>
          <button
            onClick={onClose}
            className="rounded p-1 text-gray-500 hover:text-gray-700 hover:bg-gray-100"
            aria-label="Close"
          >
            ✕
          </button>
        </div>

        {/* body */}
        <form className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4" onSubmit={handleSave}>
          <div>
            {photo ? (
              // eslint-disable-next-line jsx-a11y/alt-text
              <img src={photo} alt="" className="w-full h-48 object-cover rounded-md" />
            ) : (
              <div className="w-full h-48 bg-gray-100 rounded-md flex items-center justify-center text-gray-400">
                No photo available
              </div>
            )}
            <div className="mt-2 space-x-3">
              <a
                href={website || mapsFallbackLink()}
                target="_blank"
                rel="noreferrer"
                className="inline-block text-teal-700 hover:underline"
                onMouseDown={(e) => e.stopPropagation()}
              >
                {website ? 'Open official website ↗' : 'Open in Google Maps ↗'}
              </a>
            </div>
          </div>

          <div className="grid gap-3 items-start">
            <label className="text-sm">
              <span className="block text-gray-600 mb-1">Title / description</span>
              <textarea
                ref={firstInputRef}
                rows={3}
                value={text}
                onChange={(e) => setText(e.target.value)}
                className="w-full rounded border border-gray-300 px-2 py-1 text-sm"
                placeholder="e.g., Colosseum Tour"
              />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm">
                <span className="block text-gray-600 mb-1">Start time</span>
                <input
                  type="time"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                  className="w-full rounded border border-gray-300 px-2 py-1"
                  required
                />
              </label>
              <label className="text-sm">
                <span className="block text-gray-600 mb-1">End time</span>
                <input
                  type="time"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                  className="w-full rounded border border-gray-300 px-2 py-1"
                  required
                />
              </label>
            </div>

            {error ? <div className="text-sm text-red-600">{error}</div> : null}

            <div className="mt-1 flex flex-wrap gap-2">
              <button
                type="submit"
                className="rounded bg-teal-600 hover:bg-teal-700 text-white px-3 py-2"
              >
                Save
              </button>
              <button
                type="button"
                className="rounded border px-3 py-2 text-gray-700 hover:bg-gray-50"
                onClick={onClose}
              >
                Cancel
              </button>
              <button
                type="button"
                className="ml-auto rounded bg-red-600 hover:bg-red-700 text-white px-3 py-2"
                onClick={handleDelete}
              >
                Delete
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  )
}
