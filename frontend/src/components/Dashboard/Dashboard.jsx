// src/pages/Dashboard.jsx
import React, { useState, useEffect } from 'react'
import GridLayout from 'react-grid-layout'
import 'react-grid-layout/css/styles.css'
import 'react-resizable/css/styles.css'

// Import your actual widgets
import UpcomingTripsWidget from '../components/UpcomingTripsWidget'
import SavedGuidesWidget    from '../components/SavedGuidesWidget'
// import OtherWidget1 from '../components/OtherWidget1'
// import OtherWidget2 from '../components/OtherWidget2'

function getCSRFToken() {
  const match = document.cookie
    .split('; ')
    .find(row => row.startsWith('csrftoken='))
  return match ? match.split('=')[1] : ''
}

export default function Dashboard() {
  const [layout, setLayout] = useState([])

  // 1️⃣ Fetch saved layout on mount
  useEffect(() => {
    fetch('/users/api/dashboard/layout/', {
      credentials: 'same-origin'
    })
      .then(res => res.json())
      .then(saved => {
        if (Array.isArray(saved) && saved.length) {
          setLayout(saved)
        } else {
          // default positions if none saved yet
          setLayout([
            { i: 'upcomingTrips', x: 0, y: 0, w: 6, h: 3 },
            { i: 'savedGuides',   x: 6, y: 0, w: 6, h: 3 },
            // { i: 'other1',        x: 0, y: 3, w: 4, h: 4 },
            // { i: 'other2',        x: 4, y: 3, w: 4, h: 4 },
          ])
        }
      })
      .catch(console.error)
  }, [])

  // 2️⃣ Save whenever user drags/resizes
  function onLayoutChange(newLayout) {
    // newLayout already has `.i`, `.x`, `.y`, `.w`, `.h`
    fetch('/users/api/dashboard/layout/update/', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCSRFToken()
      },
      body: JSON.stringify(newLayout),
    })
      .then(res => {
        if (!res.ok) throw new Error(`Save failed (${res.status})`)
        return res.json()
      })
      .then(saved => {
        console.log('Layout saved:', saved)
        // backend gives you back the array of {key, x,y,w,h}, so map to {i,...}
        setLayout(saved.map(w => ({ i: w.key, x: w.x, y: w.y, w: w.w, h: w.h })))
      })
      .catch(console.error)
  }

  return (
    <div className="p-6">
      <h1 className="text-3xl font-bold mb-4">My Dashboard</h1>
      <GridLayout
        className="layout"
        layout={layout}
        cols={12}
        rowHeight={30}
        width={1200}
        onLayoutChange={onLayoutChange}
      >
        <div key="upcomingTrips" className="bg-white p-4 shadow rounded">
          <h2 className="font-semibold mb-2">Upcoming Trips</h2>
          <UpcomingTripsWidget />
        </div>

        <div key="savedGuides" className="bg-white p-4 shadow rounded">
          <h2 className="font-semibold mb-2">Saved Guides</h2>
          <SavedGuidesWidget />
        </div>

        {/*
        <div key="other1" className="bg-white p-4 shadow rounded">
          <h2 className="font-semibold mb-2">Your Stats</h2>
          <OtherWidget1 />
        </div>

        <div key="other2" className="bg-white p-4 shadow rounded">
          <h2 className="font-semibold mb-2">Sparkline</h2>
          <OtherWidget2 />
        </div>
        */}
      </GridLayout>
    </div>
  )
}
