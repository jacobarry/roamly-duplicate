// src/components/AccommodationRow.jsx
import React from 'react'
import { usePlanner } from '../context/PlannerContext'

export default function AccommodationRow() {
  const { state } = usePlanner()
  const dayCount = state.days.length

  return (
    <div className="bg-gray-50 border-b">
      <div
        className={`grid grid-cols-[1fr_repeat(${dayCount},minmax(0,1fr))] gap-4 p-4 relative`}
      >
        {/* Label spans all columns */}
        <div className="col-span-full text-center font-semibold">
          Accommodation
        </div>

        {/* Example hotel card spanning days 1–2 */}
        <div
          className="absolute top-full left-[calc(100%/(1+dayCount)*1)] 
                     w-[calc(100%/(1+dayCount)*2-1rem)] 
                     mt-2 p-2 bg-blue-100 rounded shadow text-center"
          style={{
            gridColumnStart: 2,
            gridColumnEnd: 4
          }}
        >
          Hotel Stay
        </div>
      </div>
    </div>
  )
}
