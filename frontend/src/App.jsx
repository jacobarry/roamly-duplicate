// src/App.jsx
import React from 'react'
import { PlannerProvider } from './context/PlannerContext'
import PlannerPage from './components/PlannerPage'

export default function App(props) {
  // Prefer props (from main.jsx), fall back to DOM dataset
  const mountEl = typeof document !== 'undefined'
    ? document.getElementById('planner-root')
    : null

  const ds = mountEl?.dataset || {}

  const tripIdRaw = props.tripId ?? ds.tripId
  const tripId = tripIdRaw != null ? Number(tripIdRaw) : null

  const startDate = props.startDate ?? ds.startDate ?? ''
  const endDate   = props.endDate   ?? ds.endDate   ?? ''
  const tripTitle = props.tripTitle ?? ds.tripTitle ?? ''
  const city      = props.city      ?? ds.city      ?? ''
  const coverPhoto = props.coverPhoto ?? ds.coverPhoto ?? '' // from data-cover-photo

  if (!tripId || Number.isNaN(tripId)) {
    // Render a gentle inline error instead of throwing
    return (
      <div className="p-6 text-sm text-red-700 bg-red-50 border border-red-200 rounded">
        App: missing <code>tripId</code>. Ensure <code>#planner-root</code> has <code>data-trip-id</code>
        or pass <code>tripId</code> via props in <code>main.jsx</code>.
      </div>
    )
  }

  return (
    <PlannerProvider>
      <PlannerPage
        tripId={tripId}
        initialStartDate={startDate}
        initialEndDate={endDate}
        tripTitle={tripTitle}
        city={city}
        coverPhoto={coverPhoto}
      />
    </PlannerProvider>
  )
}
