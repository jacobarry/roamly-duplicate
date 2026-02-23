// src/components/Header.jsx

import React, { useState, useEffect } from 'react'
import { usePlanner } from '../context/PlannerContext'

// Simple text chevrons and plus
const ChevronLeft  = () => <span className="text-xl">&lt;</span>
const ChevronRight = () => <span className="text-xl">&gt;</span>
const Plus         = () => <span className="text-xl">＋</span>

// Shift YYYY-MM-DD by n days
function addDays(dateStr, n) {
  const d = new Date(dateStr)
  d.setDate(d.getDate() + n)
  return d.toISOString().split('T')[0]
}

export default function Header({ onAdd }) {
  const { state, dispatch } = usePlanner()
  const { tripStart, tripEnd } = state

  const [title, setTitle] = useState('')
  const [city, setCity]   = useState('')

  // Seed title and city from the DOM data attributes
  useEffect(() => {
    const mount = document.getElementById('planner-root')
    setTitle(mount?.dataset.tripTitle || '')
    setCity(mount?.dataset.city || '')
  }, [])

  // Handlers for date pickers
  const handleDateChange = which => e => {
    const val = e.target.value
    if (which === 'start') {
      dispatch({ type: 'SET_DATES', start: val, end: tripEnd })
    } else {
      dispatch({ type: 'SET_DATES', start: tripStart, end: val })
    }
  }

  return (
    <div className="flex items-center justify-between px-6 py-4 bg-white border-b">
      {/* City and Editable Trip Title */}
      <div className="flex flex-col">
        <h2 className="text-lg text-gray-600 mb-1">📍 {city}</h2>
        <input
          type="text"
          value={title}
          onChange={e => setTitle(e.target.value)}
          placeholder="Trip Title"
          className="text-2xl font-bold border-b border-transparent focus:border-teal-600 focus:outline-none"
        />
      </div>

      {/* Date Controls */}
      <div className="flex items-center space-x-2">
        <button
          onClick={() =>
            dispatch({
              type: 'SET_DATES',
              start: addDays(tripStart, -1),
              end:   addDays(tripEnd,   -1),
            })
          }
          className="p-2 rounded bg-gray-100 hover:bg-gray-200"
        >
          <ChevronLeft />
        </button>

        <input
          type="date"
          value={tripStart || ''}
          onChange={handleDateChange('start')}
          className="px-2 py-1 border rounded"
        />

        <span className="font-medium">to</span>

        <input
          type="date"
          value={tripEnd || ''}
          onChange={handleDateChange('end')}
          className="px-2 py-1 border rounded"
        />

        <button
          onClick={() =>
            dispatch({
              type: 'SET_DATES',
              start: addDays(tripStart, +1),
              end:   addDays(tripEnd,   +1),
            })
          }
          className="p-2 rounded bg-gray-100 hover:bg-gray-200"
        >
          <ChevronRight />
        </button>
      </div>

      {/* + Event Button */}
      <button
        onClick={onAdd}
        className="flex items-center px-4 py-2 text-white bg-teal-600 rounded hover:bg-teal-500"
      >
        <Plus />
        <span className="ml-2">Add Event</span>
      </button>
    </div>
  )
}
