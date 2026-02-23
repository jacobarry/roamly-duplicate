// src/components/TimelineGrid.jsx
import React, { useMemo, useRef, useState, useEffect } from 'react'
import { createPortal } from 'react-dom'
import { useDroppable } from '@dnd-kit/core'
import { useSortable } from '@dnd-kit/sortable'
import EditEventModal from './EditEventModal'

// Layout constants (keep in sync with the hours rail in PlannerPage)
const DAY_START_H = 6     // 06:00
const DAY_END_H   = 20    // 20:00
const PX_PER_HOUR = 60
const PX_PER_MIN  = PX_PER_HOUR / 60

function formatDateLabel(dateStr) {
  const d = new Date(dateStr)
  return d.toLocaleDateString(undefined, {
    weekday: 'long', month: 'long', day: 'numeric', year: 'numeric',
  })
}
function blockStyle(startTime, endTime) {
  const parse = t => {
    if (!t) return null
    const [H, M] = t.split(':').map(Number)
    return (H * 60 + M)
  }
  const startM = parse(startTime)
  const endM   = parse(endTime)
  const anchor = DAY_START_H * 60
  if (startM == null || endM == null || endM <= startM) {
    return { top: 0, height: PX_PER_HOUR }
  }
  const top    = Math.max(0, (startM - anchor) * PX_PER_MIN)
  const height = Math.max(PX_PER_MIN * (endM - startM), 34)
  return { top, height }
}

/**
 * Renders the hover card in a portal so it isn't clipped by scrolling/overflow.
 * `anchorEl` is the card element; we position using its bounding rect.
 */
function HoverPortal({ open, anchorEl, title, website, photoUrl, onEdit }) {
  const [pos, setPos] = useState({ left: 0, top: 0, width: 0 })

  useEffect(() => {
    if (!open || !anchorEl) return
    const update = () => {
      const r = anchorEl.getBoundingClientRect()
      // Try to show the card to the RIGHT of the block; fall back left if no room
      const viewportW = window.innerWidth
      const desiredLeft = r.right + 8
      const maxLeft = viewportW - 420 /* ~card width + margin */
      const left = Math.min(desiredLeft, maxLeft)
      setPos({ left, top: r.top + window.scrollY, width: r.width })
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [open, anchorEl])

  if (!open || !anchorEl) return null
  const body = document.getElementById('modal-root') || document.body
  return createPortal(
    <div
      className="fixed z-50"
      style={{ left: pos.left, top: pos.top }}
      onMouseDown={e => e.stopPropagation()}
      onClick={e => e.stopPropagation()}
    >
      <div className="w-96 rounded-xl border border-gray-200 bg-white shadow-2xl overflow-hidden">
        {photoUrl ? (
          <div className="h-44 w-full overflow-hidden bg-gray-100">
            {/* eslint-disable-next-line jsx-a11y/alt-text */}
            <img src={photoUrl} alt="" className="h-full w-full object-cover" />
          </div>
        ) : null}
        <div className="p-3 space-y-2">
          <div className="font-semibold text-sm">{title}</div>
          {website ? (
            <a
              href={website}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-teal-700 text-sm hover:underline"
              onMouseDown={(e) => e.stopPropagation()}
            >
              Open official website ↗
            </a>
          ) : (
            <div className="text-xs text-gray-500">No website on file</div>
          )}
          <div>
            <button
              className="mt-1 text-xs rounded border px-2 py-1 hover:bg-gray-50"
              onClick={onEdit}
            >
              Edit…
            </button>
          </div>
        </div>
      </div>
    </div>,
    body
  )
}

export default function TimelineGrid({
  date,
  events = [],
  cityLabel,
  hotelLabel,
  onUpdateEvent,
  onDeleteEvent
}) {
  // Day column is a droppable zone for events, with 2 subzones for city/hotel
  const { setNodeRef, isOver } = useDroppable({ id: date })
  const { setNodeRef: setCityRef,  isOver: isCityOver  } = useDroppable({ id: `${date}-city` })
  const { setNodeRef: setHotelRef, isOver: isHotelOver } = useDroppable({ id: `${date}-hotel` })

  const ordered = useMemo(() => {
    const toInt = t => (t ? Number(t.replace(':', '')) : 0)
    return [...events].sort((a,b) => toInt(a.startTime || a.start_time) - toInt(b.startTime || b.start_time))
  }, [events])

  return (
    <div
      ref={setNodeRef}
      className={`relative flex-1 border-l bg-white px-3 ${isOver ? 'bg-blue-50' : ''}`}
    >
      {/* header */}
      <div className="sticky top-0 z-10 bg-white py-2 text-sm font-semibold">
        {formatDateLabel(date)}
      </div>

      {/* fixed lanes for city + hotel */}
      <div className="mb-2 grid grid-cols-2 gap-2">
        <div
          ref={setCityRef}
          className={`rounded border px-2 py-1 text-xs ${isCityOver ? 'bg-green-50 border-green-300' : 'bg-gray-50 border-gray-200'}`}
          title="Drop a City item here"
        >
          <span className="mr-1">🌆</span>
          {cityLabel ? cityLabel : <em className="text-gray-500">city: drop here…</em>}
        </div>
        <div
          ref={setHotelRef}
          className={`rounded border px-2 py-1 text-xs ${isHotelOver ? 'bg-green-50 border-green-300' : 'bg-gray-50 border-gray-200'}`}
          title="Drop a Hotel here"
        >
          <span className="mr-1">🏨</span>
          {hotelLabel ? hotelLabel : <em className="text-gray-500">hotel: drop here…</em>}
        </div>
      </div>

      {/* timeline rail */}
      <div className="relative" style={{ height: (DAY_END_H - DAY_START_H) * PX_PER_HOUR }}>
        {Array.from({length: (DAY_END_H - DAY_START_H) + 1}).map((_,i) => (
          <div key={i} className="absolute left-0 right-0 border-t border-gray-100" style={{ top: i * PX_PER_HOUR }} />
        ))}

        {/* cards */}
        {ordered.map((item) => (
          <EventCard
            key={`${date}:${item.id}`}
            id={`${date}:${item.id}`}
            date={date}
            item={item}
            onUpdate={onUpdateEvent}
            onDelete={onDeleteEvent}
          />
        ))}
      </div>
    </div>
  )
}

function EventCard({ id, date, item, onUpdate, onDelete }) {
  // Only the small "grip" is draggable so links stay clickable
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition } =
    useSortable({ id })

  const [hoverOpen, setHoverOpen] = useState(false)
  const [editorOpen, setEditorOpen] = useState(false)
  const anchorRef = useRef(null)

  const s = transform
    ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)`, transition }
    : {}

  const pos = blockStyle(item.startTime || item.start_time, item.endTime || item.end_time)
  const top = pos.top ?? 0
  const height = pos.height ?? 48

  const title     = item.title || item.description || 'Untitled'
  const website   = item.website || item.website_url || item.suggestion_website || null
  const photoUrl  = item.photo_url || item.suggestion_photo_url || null

  return (
    <>
      <div
        ref={(el) => { setNodeRef(el); anchorRef.current = el }}
        style={{ ...s, top, height }}
        className="absolute left-0 right-0 rounded-lg bg-white shadow-sm border border-gray-200"
        onMouseEnter={() => setHoverOpen(true)}
        onMouseLeave={() => setHoverOpen(false)}
        onDoubleClick={() => setEditorOpen(true)}
      >
        {/* Title row */}
        <div className="flex items-start gap-2 p-2">
          <div className="flex-1 text-sm leading-snug font-medium line-clamp-2">
            {title}
          </div>

          {/* drag handle */}
          <button
            ref={setActivatorNodeRef}
            {...attributes}
            {...listeners}
            className="text-gray-300 hover:text-gray-500 cursor-grab px-1"
            title="Drag"
            onMouseDown={(e) => e.stopPropagation()}
            onClick={(e) => e.stopPropagation()}
          >
            ⋮
          </button>
        </div>
      </div>

      {/* Hover card in a PORTAL (won’t be clipped) */}
      <HoverPortal
        open={hoverOpen}
        anchorEl={anchorRef.current}
        title={title}
        website={website}
        photoUrl={photoUrl}
        onEdit={() => setEditorOpen(true)}
      />

      {/* Full-screen editor */}
      <EditEventModal
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        item={item}
        onSave={async (payload) => { await onUpdate(item.id, payload); setEditorOpen(false) }}
        onDelete={async () => { await onDelete(item.id); setEditorOpen(false) }}
      />
    </>
  )
}
