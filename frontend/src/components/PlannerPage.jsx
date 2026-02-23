// src/components/PlannerPage.jsx
import React, { useEffect, useState } from 'react'
import {
  DndContext,
  rectIntersection,
  useSensor,
  PointerSensor,
} from '@dnd-kit/core'
import { SortableContext } from '@dnd-kit/sortable'

import { usePlanner } from '../context/PlannerContext'
import Header from './Header'
import SuggestionPanel from './SuggestionPanel'
import TimelineGrid from './TimelineGrid'
import AddEventModal from './AddEventModal'
import HeroBanner from './HeroBanner'

const HOURS = Array.from({ length: 15 }, (_, i) => 6 + i) // 6 → 20

// ---------- time helpers ----------
function parseHM(t) { if (!t) return null; const [H, M] = t.split(':').map(Number); return H * 60 + M }
function fmtHM(m) { const H = Math.floor(m / 60), M = m % 60; return `${String(H).padStart(2,'0')}:${String(M).padStart(2,'0')}` }
function latestEnd(items) {
  let max = null
  for (const it of items) {
    const e = parseHM(it.endTime || it.end_time)
    if (e != null) max = max == null ? e : Math.max(max, e)
  }
  return max
}
function withDefaultTimes(moved, dayItems) {
  // BUGFIX: moved_end_time -> moved.end_time
  const hasTimes = (moved.startTime || moved.start_time) && (moved.endTime || moved.end_time)
  if (hasTimes) {
    return {
      ...moved,
      startTime: moved.startTime || moved.start_time || null,
      endTime:   moved.endTime   || moved.end_time   || null,
    }
  }
  const DAY_START = 9 * 60, DAY_END = 20 * 60, DURATION = 90
  const last = latestEnd(dayItems)
  let start = last != null ? Math.max(last, DAY_START) : DAY_START
  let end   = Math.min(start + DURATION, DAY_END)
  if (end <= start) { start = Math.max(DAY_END - 60, DAY_START); end = DAY_END }
  return { ...moved, startTime: fmtHM(start), endTime: fmtHM(end) }
}
// -----------------------------------

export default function PlannerPage({ tripId }) {
  const { state, dispatch } = usePlanner()
  const { sourceItems, days, tripStart, tripEnd } = state
  const [isAddOpen, setIsAddOpen] = useState(false)

  // Pointer threshold so clicks on links don’t start drags
  const sensors = [useSensor(PointerSensor, { activationConstraint: { distance: 8 } })]

  // Load initial data
  useEffect(() => {
    async function load() {
      const [allSugs, evs] = await Promise.all([
        fetch(`/planner/api/trips/${tripId}/suggestions/`).then(r => r.json()),
        fetch(`/planner/api/trips/${tripId}/events/`).then(r => r.json()),
      ])

      // Suggestions: filter out "Day N: City" labels from source panel
      const itineraryRe = /^Day\s+\d+[:\-]/i
      const leftover = allSugs.filter(s => !itineraryRe.test(s.title))
      dispatch({ type: 'SET_SOURCE_ITEMS', items: leftover })

      // Dates from DOM dataset
      const mount = document.getElementById('planner-root')
      const start = mount?.dataset?.startDate
      const end   = mount?.dataset?.endDate
      dispatch({ type: 'SET_DATES', start, end })

      // Events → per-day map for grid
      const byDate = evs.reduce((acc, ev) => {
        const ds = ev.date
        const item = {
          id:        String(ev.id),
          title:     ev.title || ev.description,
          startTime: ev.start_time,
          endTime:   ev.end_time,
          suggestion:            ev.suggestion ?? null,
          website:              ev.suggestion_website || null,
          website_url:          ev.suggestion_website || null,
          photo_url:            ev.suggestion_photo_url || null,
          lat:                  ev.suggestion_lat ?? null,
          lng:                  ev.suggestion_lng ?? null,
          category:             ev.suggestion_category || null,
        }
        ;(acc[ds] = acc[ds] || []).push(item)
        return acc
      }, {})

      // Build contiguous day slots
      const slots = []
      let cur = new Date(start)
      const fin = new Date(end)
      while (cur <= fin) {
        const ds = cur.toISOString().slice(0,10)
        slots.push({ date: ds, items: byDate[ds] || [], city: '', hotel: '', travelTimes: {} })
        cur.setDate(cur.getDate() + 1)
      }

      // Per-day city (from "Day N: City" suggestions) + simple hotel default
      const citySugs   = allSugs.filter(s => (s.category || '').toLowerCase() === 'city')
      const hotelSugs  = allSugs.filter(s => (s.category || '').toLowerCase() === 'hotel')
      const cityByDay = {}
      citySugs.forEach(s => {
        const m = s.title.match(/^Day\s+(\d+)\s*[:\-]\s*(.+)$/i)
        if (m) cityByDay[Number(m[1])] = m[2]
      })
      const realHotels = hotelSugs.filter(h => /hotel|inn|resort|lodge|hostel|suite/i.test(h.title))

      const withMeta = slots.map((d, i) => ({
        ...d,
        city:  cityByDay[i+1] || '',
        hotel: realHotels.length ? realHotels[i % realHotels.length].title : '',
      }))

      dispatch({ type: 'SET_DAYS', days: withMeta })
    }
    load().catch(console.error)
  }, [tripId, dispatch])

  // Create (Add Event modal)
  function saveEvent({ date, startTime, endTime, description }) {
    return fetch(`/planner/api/trips/${tripId}/events/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, start_time: startTime, end_time: endTime, description })
    })
      .then(r => r.json())
      .then(newEv => {
        dispatch({
          type: 'ADD_EVENT',
          event: {
            id:          String(newEv.id),
            date:        newEv.date,
            description: newEv.description,
            start_time:  newEv.start_time,
            end_time:    newEv.end_time,
          }
        })
        return newEv
      })
  }

  // Update / Delete (used by EditEventModal via TimelineGrid)
  async function updateEvent(id, payload) {
    const r = await fetch(`/planner/api/trips/${tripId}/events/${id}/`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    const ev = await r.json()
    dispatch({ type: 'UPDATE_EVENT', event: ev })
    return ev
  }
  async function deleteEvent(id) {
    await fetch(`/planner/api/trips/${tripId}/events/${id}/`, { method: 'DELETE' })
    dispatch({ type: 'DELETE_EVENT', id })
  }

  // DnD: persist dropping a suggestion into a day (creates TripDayActivity)
  async function createEventFromSuggestion({ suggestionId, date, startTime, endTime, title }) {
    const resp = await fetch(`/planner/api/trips/${tripId}/events/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        date,
        start_time: startTime,
        end_time: endTime,
        description: title,      // store text in notes via serializer
        suggestion: suggestionId // link FK so hover card can resolve photo/website
      })
    })
    const newEv = await resp.json()
    dispatch({
      type: 'ADD_EVENT',
      event: {
        id:          String(newEv.id),
        date:        newEv.date,
        description: newEv.description,
        start_time:  newEv.start_time,
        end_time:    newEv.end_time,
      }
    })
    return newEv
  }

  function handleDragEnd({ active, over }) {
    if (!over) return
    const [srcZone, srcKey] = String(active.id).split(':')
    const dstId = String(over.id)

    const pluck = idStr => {
      const idx = sourceItems.findIndex(i => String(i.id) === idStr)
      if (idx < 0) return [null, sourceItems]
      const moved = sourceItems[idx]
      const copy  = [...sourceItems]; copy.splice(idx,1)
      return [moved, copy]
    }

    // Source → Day (create + persist)
    if (srcZone === 'source' && /^\d{4}-\d{2}-\d{2}$/.test(dstId)) {
      const [moved, newSrc] = pluck(srcKey)
      if (!moved) return
      const day = days.find(d => d.date === dstId)
      const stamped = withDefaultTimes(moved, day?.items || [])
      dispatch({ type: 'SET_SOURCE_ITEMS', items: newSrc })
      // Persist creation with suggestion FK
      createEventFromSuggestion({
        suggestionId: moved.id,
        date: dstId,
        startTime: stamped.startTime,
        endTime: stamped.endTime,
        title: moved.title,
      }).catch(console.error)
      return
    }

    // Source → City lane
    if (srcZone === 'source' && /-city$/.test(dstId)) {
      const [datePart] = dstId.split('-city')
      const [moved, newSrc] = pluck(srcKey)
      if (!moved) return
      const city = moved.category === 'city'
        ? (moved.title.replace(/^Day\s+\d+[:\-]\s*/i,'').trim() || moved.title)
        : moved.title
      dispatch({ type: 'SET_SOURCE_ITEMS', items: newSrc })
      dispatch({ type: 'SET_CITY_FOR_DAY', date: datePart, city })
      return
    }

    // Source → Hotel lane
    if (srcZone === 'source' && /-hotel$/.test(dstId)) {
      const [datePart] = dstId.split('-hotel')
      const [moved, newSrc] = pluck(srcKey)
      if (!moved) return
      dispatch({ type: 'SET_SOURCE_ITEMS', items: newSrc })
      dispatch({ type: 'SET_HOTEL_FOR_DAY', date: datePart, hotel: moved.title })
      return
    }

    // Move event between days (client-side only for now)
    if (srcZone && dstId && srcZone !== 'source' && srcZone !== dstId && !/-city$|-hotel$/.test(dstId)) {
      const srcDate = srcZone
      const itemId  = srcKey
      let moving
      const removed = days.map(d => {
        if (d.date !== srcDate) return d
        const left = d.items.filter(it => {
          if (String(it.id) === itemId) { moving = it; return false }
          return true
        })
        return { ...d, items: left }
      })
      if (!moving) return
      const added = removed.map(d => {
        if (d.date !== dstId) return d
        return { ...d, items: [...d.items, moving] }
      })
      dispatch({ type: 'SET_DAYS', days: added })
      return
    }

    // Day → Source (remove from day and put back into source list)
    if (srcZone && dstId === 'source') {
      const sd  = srcZone
      const iid = srcKey
      let recovered
      const reduced = days.map(d => {
        if (d.date !== sd) return d
        const left = d.items.filter(it => {
          if (String(it.id) === iid) { recovered = it; return false }
          return true
        })
        return { ...d, items: left }
      })
      if (!recovered) return
      dispatch({ type: 'SET_DATES', start: tripStart, end: tripEnd })
      dispatch({ type: 'SET_SOURCE_ITEMS', items: [recovered, ...sourceItems] })
      dispatch({ type: 'SET_DAYS', days: reduced })
    }
  }

  const allIds = [
    ...sourceItems.map(i => `source:${i.id}`),
    ...days.flatMap(d => d.items.map(it => `${d.date}:${it.id}`)),
  ]

  // Cover banner props from dataset (handles either coverPhoto or coverPhotoUrl)
  const mountEl   = typeof document !== 'undefined' ? document.getElementById('planner-root') : null
  const bannerSrc = mountEl?.dataset?.coverPhoto || mountEl?.dataset?.coverPhotoUrl || ''
  const bannerTitle = mountEl?.dataset?.city || ''
  const bannerSub   = mountEl?.dataset?.tripTitle || ''

  return (
    <div className="flex flex-col min-h-screen pb-20">
      <HeroBanner src={bannerSrc} title={bannerTitle} subtitle={bannerSub} />

      <Header onAdd={() => setIsAddOpen(true)} />

      <DndContext sensors={sensors} collisionDetection={rectIntersection} onDragEnd={handleDragEnd}>
        <SortableContext items={allIds}>
          {/* LAYOUT FIX: allow children to size/scroll correctly */}
          <div className="flex flex-1 min-h-0 overflow-hidden">
            <SuggestionPanel />
            {/* LAYOUT FIX: inner scroller gets min-h-0 */}
            <div className="flex-1 min-h-0 overflow-auto">
              <div
                className="grid"
                style={{ gridTemplateColumns: `60px repeat(${days.length}, minmax(320px, 1fr))` }}
              >
                {/* Hours rail */}
                <div>
                  {HOURS.map(h => (
                    <div key={h} style={{ height: '60px' }} className="border-b px-1 text-xs text-gray-500">
                      {`${h}:00`}
                    </div>
                  ))}
                </div>

                {/* Day columns */}
                {days.map(day => (
                  <TimelineGrid
                    key={day.date}
                    date={day.date}
                    events={day.items}
                    cityLabel={day.city || ''}
                    hotelLabel={day.hotel || ''}
                    onUpdateEvent={(id, payload) => updateEvent(id, payload)}
                    onDeleteEvent={(id) => deleteEvent(id)}
                  />
                ))}
              </div>
            </div>
          </div>
        </SortableContext>
      </DndContext>

      <AddEventModal
        isOpen={isAddOpen}
        onClose={() => setIsAddOpen(false)}
        onSave={saveEvent}
        defaultDate={days[0]?.date}
      />
    </div>
  )
}
