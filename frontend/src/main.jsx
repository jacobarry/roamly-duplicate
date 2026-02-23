// frontend/src/main.jsx
import React from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'

import PlannerApp from './App'
import PublicProfileEditor from './components/PublicProfile/PublicProfile.jsx'

class ErrorBoundary extends React.Component {
  constructor(props){ super(props); this.state = {err:null}; }
  static getDerivedStateFromError(err){ return {err}; }
  componentDidCatch(err, info){ console.error('PublicProfileEditor crashed:', err, info); }
  render(){
    if (this.state.err) {
      return (
        <div style={{padding:'1rem', border:'1px solid #f00', color:'#900', background:'#fee'}}>
          <strong>Public Profile Editor failed to load.</strong>
          <pre style={{whiteSpace:'pre-wrap'}}>{String(this.state.err)}</pre>
        </div>
      );
    }
    return this.props.children;
  }
}

function mountPlanner(el) {
  const ds = el?.dataset ?? {}
  const props = {
    tripId: ds.tripId ? Number(ds.tripId) : null,
    startDate: ds.startDate || null,
    endDate: ds.endDate || null,
    tripTitle: ds.tripTitle || '',
    city: ds.city || '',
    coverPhoto: ds.coverPhoto || '',
  }
  const root = createRoot(el)
  console.log('Mounting PlannerApp on', el, props)
  root.render(<PlannerApp {...props} />)
}

function mountProfile(el) {
  const root = createRoot(el)
  console.log('Mounting PublicProfileEditor on', el)
  root.render(
    <ErrorBoundary>
      <PublicProfileEditor />
    </ErrorBoundary>
  )
}

const plannerEl  = document.getElementById('planner-root')
const profileEl  = document.getElementById('public-profile-editor') ||
                   document.getElementById('profile-root')
const fallbackEl = document.getElementById('root')

if (plannerEl) {
  mountPlanner(plannerEl)
} else if (profileEl) {
  mountProfile(profileEl)
} else if (fallbackEl) {
  mountProfile(fallbackEl)
} else {
  console.warn('No React mount point found.')
}