// frontend/src/pages/DashboardPage.jsx

import React, { useEffect, useState } from 'react'
import axios from 'axios'

import BadgeProgressWidget from '../components/Dashboard/widgets/BadgeProgressWidget'
import AchievementsWidget    from '../components/Dashboard/widgets/AchievementsWidget'
import ReferralWidget        from '../components/Dashboard/widgets/ReferralWidget'
import TravelPreferencesWidget from '../components/Dashboard/widgets/TravelPreferencesWidget'
import UpcomingTripsWidget   from '../components/Dashboard/widgets/UpcomingTripsWidget'
import SavedGuidesWidget     from '../components/Dashboard/widgets/SavedGuidesWidget'

export default function DashboardPage() {
  const [metrics, setMetrics] = useState(null)
  const [error, setError]     = useState(null)

  useEffect(() => {
    axios.get('/api/user/dashboard-metrics/')
      .then(res => setMetrics(res.data))
      .catch(err => {
        console.error(err)
        setError('Failed to load dashboard data.')
      })
  }, [])

  if (error) {
    return (
      <div className="p-6">
        <p className="text-red-600">{error}</p>
      </div>
    )
  }

  if (!metrics) {
    return (
      <div className="p-6 text-center text-gray-500">
        Loading your dashboard…
      </div>
    )
  }

  const {
    totalReviews,
    nextMilestone,
    progressPct,
    badges,
    referralCode,
    referralsCount,
    travelTypes,
    upcomingTrips,
    savedGuides,
  } = metrics

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
      {/* Top Row: KPI Widgets */}
      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-6">
        <BadgeProgressWidget
          totalReviews={totalReviews}
          nextMilestone={nextMilestone}
          progressPct={progressPct}
        />
        <AchievementsWidget badges={badges} />
        <ReferralWidget
          referralCode={referralCode}
          referralsCount={referralsCount}
        />
        <TravelPreferencesWidget travelTypes={travelTypes} />
      </div>

      {/* Second Row: Trips & Guides */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <UpcomingTripsWidget trips={upcomingTrips} />
        <SavedGuidesWidget guides={savedGuides} />
      </div>
    </div>
  )
}
