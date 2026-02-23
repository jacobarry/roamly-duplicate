import React, { useMemo, useState } from 'react'
import { useDroppable } from '@dnd-kit/core'
import { useSortable } from '@dnd-kit/sortable'
import { usePlanner } from '../context/PlannerContext'

function Section({ title, count, children, defaultOpen = false }) { // collapsed by default
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="mb-3">
      <button
        type="button"
        className="flex w-full items-center justify-between rounded-md bg-white border border-gray-200 px-3 py-2 text-sm font-medium hover:bg-gray-50"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
      >
        <span>{title}</span>
        <span className="text-xs text-gray-500">{count}</span>
      </button>
      {open ? <div className="mt-2 space-y-2">{children}</div> : null}
    </div>
  )
}

function DraggableSuggestion({ item }) {
  const { attributes, listeners, setNodeRef, transform, transition } =
    useSortable({ id: `source:${item.id}` })

  const style = transform
    ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)`, transition }
    : {}

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      className="cursor-grab rounded-md border border-gray-200 bg-white px-3 py-2 text-sm hover:bg-gray-50"
      title={item.title}
    >
      <div className="text-[10px] uppercase tracking-wide text-gray-400 mb-0.5">
        {item.category}
      </div>
      <div className="font-medium line-clamp-2">{item.title}</div>
    </div>
  )
}

export default function SuggestionPanel() {
  const { state, dispatch } = usePlanner()
  const { sourceItems, tripStart, tripEnd } = state
  const { setNodeRef } = useDroppable({ id: 'source' })

  const mount = document.getElementById('planner-root')
  const coverPhoto = mount?.dataset.coverPhoto || ''
  const city = mount?.dataset.city || ''

  const groups = useMemo(() => {
    const g = { hotel: [], restaurant: [], event: [], hidden_gem: [] }
    for (const it of sourceItems) {
      const cat = (it.category || '').toLowerCase()
      if (cat === 'hotel') g.hotel.push(it)
      else if (cat === 'restaurant') g.restaurant.push(it)
      else if (cat === 'hidden_gem') g.hidden_gem.push(it)
      else g.event.push(it)
    }
    return g
  }, [sourceItems])

  function onStartChange(e) {
    const start = e.target.value
    if (start) dispatch({ type: 'SET_DATES', start, end: tripEnd })
  }
  function onEndChange(e) {
    const end = e.target.value
    if (end) dispatch({ type: 'SET_DATES', start: tripStart, end })
  }

  return (
    <aside
      ref={setNodeRef}
      className="w-80 shrink-0 border-r bg-gray-50 flex flex-col min-h-0"  // make this a flex column
    >
      {/* Cover */}
      <div className="relative">
        <div className="h-36 w-full bg-gray-200">
          {coverPhoto ? <img src={coverPhoto} alt="" className="h-full w-full object-cover" /> : null}
        </div>
        {city ? (
          <div className="absolute bottom-2 left-2 rounded bg-black/60 px-2 py-1 text-xs text-white">
            {city}
          </div>
        ) : null}
      </div>

      {/* Dates */}
      <div className="px-3 pt-3 pb-2">
        <div className="text-xs text-gray-500 mb-1">Dates</div>
        <div className="flex items-center gap-2">
          <input
            type="date"
            value={tripStart || ''}
            onChange={onStartChange}
            className="w-[7.8rem] rounded border border-gray-300 px-2 py-1 text-sm"
          />
          <span className="text-gray-400">→</span>
          <input
            type="date"
            value={tripEnd || ''}
            onChange={onEndChange}
            className="w-[7.8rem] rounded border border-gray-300 px-2 py-1 text-sm"
          />
        </div>
      </div>

      {/* Scrollable list */}
      <div className="p-3 overflow-y-auto min-h-0">   {/* <- enables scroll */}
        <Section title="Hotels" count={groups.hotel.length}>
          {groups.hotel.map(i => <DraggableSuggestion key={i.id} item={i} />)}
          {groups.hotel.length === 0 && <div className="text-xs text-gray-400 px-1">No hotels yet.</div>}
        </Section>

        <Section title="Restaurants" count={groups.restaurant.length}>
          {groups.restaurant.map(i => <DraggableSuggestion key={i.id} item={i} />)}
          {groups.restaurant.length === 0 && <div className="text-xs text-gray-400 px-1">No restaurants yet.</div>}
        </Section>

        <Section title="Events" count={groups.event.length}>
          {groups.event.map(i => <DraggableSuggestion key={i.id} item={i} />)}
          {groups.event.length === 0 && <div className="text-xs text-gray-400 px-1">No events yet.</div>}
        </Section>

        <Section title="Gems" count={groups.hidden_gem.length}>
          {groups.hidden_gem.map(i => <DraggableSuggestion key={i.id} item={i} />)}
          {groups.hidden_gem.length === 0 && <div className="text-xs text-gray-400 px-1">No gems yet.</div>}
        </Section>
      </div>
    </aside>
  )
}
