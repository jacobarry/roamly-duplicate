// src/context/PlannerContext.jsx
import React, { createContext, useContext, useReducer } from 'react'

const initialState = {
  tripStart:   null,
  tripEnd:     null,
  sourceItems: [],
  days:        [],    // [{ date, items: [{id,title,startTime,endTime, ...}], city, hotel, travelTimes }]
}

/**
 * Build days from start→end while preserving existing items
 * and per-day metadata (city, hotel, travelTimes).
 */
function generateDays(start, end, existingDays) {
  if (!start || !end) return []

  const list = Array.isArray(existingDays) ? existingDays : []
  const byDate = list.reduce((m, d) => {
    m[d.date] = d
    return m
  }, {})

  const out = []
  const startDate = new Date(start)
  const endDate   = new Date(end)

  for (let d = new Date(startDate); d <= endDate; d.setDate(d.getDate() + 1)) {
    const iso = d.toISOString().slice(0, 10)
    const prev = byDate[iso]
    out.push({
      date: iso,
      items: prev ? [...prev.items] : [],
      city:  prev?.city  || '',
      hotel: prev?.hotel || '',
      travelTimes: prev?.travelTimes ? { ...prev.travelTimes } : {}, // edgeId -> {meters,seconds,minutes,mode}
    })
  }
  return out
}

function plannerReducer(state, action) {
  switch (action.type) {
    case 'SET_SOURCE_ITEMS': {
      return { ...state, sourceItems: action.items }
    }

    case 'SET_DATES': {
      return {
        ...state,
        tripStart: action.start,
        tripEnd:   action.end,
        days:      generateDays(action.start, action.end, state.days),
      }
    }

    case 'SET_DAYS': {
      return { ...state, days: action.days }
    }

    case 'REORDER': {
      // optional action if you use it elsewhere
      return { ...state, sourceItems: action.sourceItems, days: action.days }
    }

    case 'ADD_EVENT': {
      const ev = action.event // {id, date, start_time/end_time OR startTime/endTime, description/title}
      const id  = String(ev.id)
      const st  = ev.start_time ?? ev.startTime ?? null
      const et  = ev.end_time   ?? ev.endTime   ?? null
      const ttl = ev.title ?? ev.description ?? ''

      return {
        ...state,
        days: state.days.map(d =>
          d.date === ev.date
            ? {
                ...d,
                items: [
                  ...d.items,
                  {
                    id,
                    title: ttl,
                    startTime: st,
                    endTime: et,
                    // leave room for suggestion_… fields if added later
                    website: ev.suggestion_website ?? ev.website ?? null,
                    photo_url: ev.suggestion_photo_url ?? ev.photo_url ?? null,
                  },
                ],
              }
            : d
        ),
      }
    }

    case 'UPDATE_EVENT': {
      // payload: event with id, date, start_time, end_time, (optional) title/description + suggestion_* fields
      const ev = action.event
      const id = String(ev.id)

      return {
        ...state,
        days: state.days.map(d => {
          if (ev.date && d.date !== ev.date) return d
          const items = d.items.map(it => {
            if (String(it.id) !== id) return it
            return {
              ...it,
              startTime: ev.start_time ?? ev.startTime ?? it.startTime ?? null,
              endTime:   ev.end_time   ?? ev.endTime   ?? it.endTime   ?? null,
              title:     ev.title ?? ev.description ?? it.title,
              website:   (ev.suggestion_website ?? ev.website ?? it.website) ?? null,
              photo_url: (ev.suggestion_photo_url ?? ev.photo_url ?? it.photo_url) ?? null,
            }
          })
          return { ...d, items }
        }),
      }
    }

    case 'REMOVE_EVENT': {
      // payload: {date, id}
      const { date, id } = action
      const idStr = String(id)
      return {
        ...state,
        days: state.days.map(d =>
          d.date === date
            ? { ...d, items: d.items.filter(it => String(it.id) !== idStr) }
            : d
        ),
      }
    }

    case 'SET_CITY_FOR_DAY': {
      const { date, city } = action
      return {
        ...state,
        days: state.days.map(d => (d.date === date ? { ...d, city } : d)),
      }
    }

    case 'SET_HOTEL_FOR_DAY': {
      const { date, hotel } = action
      return {
        ...state,
        days: state.days.map(d => (d.date === date ? { ...d, hotel } : d)),
      }
    }

    case 'SET_TRAVEL_TIMES': {
      // payload: { date, travelTimes } where travelTimes is { 'prevId->nextId': {meters,seconds,minutes,mode}, ... }
      const { date, travelTimes } = action
      if (!date) return state
      return {
        ...state,
        days: state.days.map(d =>
          d.date === date ? { ...d, travelTimes: { ...d.travelTimes, ...travelTimes } } : d
        ),
      }
    }

    default:
      return state
  }
}

const PlannerContext = createContext(null)

export function PlannerProvider({ children }) {
  const [state, dispatch] = useReducer(plannerReducer, initialState)
  return (
    <PlannerContext.Provider value={{ state, dispatch }}>
      {children}
    </PlannerContext.Provider>
  )
}

export function usePlanner() {
  const ctx = useContext(PlannerContext)
  if (!ctx) throw new Error('usePlanner must be used within PlannerProvider')
  return ctx
}
