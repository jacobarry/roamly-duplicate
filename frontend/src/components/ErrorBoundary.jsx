// components/ErrorBoundary.jsx
import React from 'react'
export default class ErrorBoundary extends React.Component {
  state = { hasError: false, error: null }
  static getDerivedStateFromError(error) { return { hasError: true, error } }
  componentDidCatch(err, info) { console.error('[ErrorBoundary]', err, info) }
  render() {
    if (this.state.hasError) {
      return <div style={{padding:'1rem',background:'#fee',border:'1px solid #f99',borderRadius:8}}>
        <strong>Something went wrong.</strong>
      </div>
    }
    return this.props.children
  }
}