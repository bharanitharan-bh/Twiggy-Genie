import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../api.js'

export default function SearchPage({ user }) {
  const [restaurants, setRestaurants] = useState([])
  const [suggestions, setSuggestions] = useState(null)
  const [filters, setFilters] = useState({ query: '', cuisine: '', max_eta: '', min_rating: '', open_only: true })
  const [weather, setWeather] = useState('')
  const [err, setErr] = useState('')

  const load = async () => {
    setErr('')
    try {
      const params = new URLSearchParams()
      if (filters.query) params.set('query', filters.query)
      if (filters.cuisine) params.set('cuisine', filters.cuisine)
      if (filters.max_eta) params.set('max_eta', filters.max_eta)
      if (filters.min_rating) params.set('min_rating', filters.min_rating)
      if (filters.open_only) params.set('open_only', 'true')
      const res = await apiFetch(`/api/restaurants?${params.toString()}`)
      setRestaurants(res.restaurants)
    } catch (e) {
      setErr(e.message)
    }
  }

  const loadSuggestions = async (w = weather) => {
    try {
      const q = w ? `?weather=${encodeURIComponent(w)}` : ''
      const s = await apiFetch(`/api/suggestions${q}`)
      setSuggestions(s)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    load()
    loadSuggestions()
  }, [])

  return (
    <div>
      {suggestions && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <div>
              <strong>{suggestions.time_slot.toUpperCase()} ({suggestions.ist_time})</strong>: {suggestions.hint}
              {suggestions.weather_note && <div style={{ color: 'var(--accent)', marginTop: 4 }}>{suggestions.weather_note}</div>}
              {suggestions.usual && <div style={{ color: 'var(--green)', marginTop: 4 }}>G2 Memory: {suggestions.usual.prompt}</div>}
            </div>
            <select style={{ width: 170 }} value={weather} onChange={(e) => { setWeather(e.target.value); loadSuggestions(e.target.value) }}>
              <option value="">Weather: Auto</option>
              <option value="rainy">Rainy / Monsoon</option>
              <option value="hot">Hot / Sunny</option>
              <option value="cold">Cold</option>
            </select>
          </div>
        </div>
      )}

      <div className="card">
        <h3>Search Restaurants in {user.city}</h3>
        <div className="row">
          <input style={{ flex: 2 }} placeholder="Search name or cuisine..." value={filters.query} onChange={(e) => setFilters({ ...filters, query: e.target.value })} />
          <input style={{ flex: 1 }} placeholder="Cuisine" value={filters.cuisine} onChange={(e) => setFilters({ ...filters, cuisine: e.target.value })} />
          <input style={{ width: 110 }} placeholder="Max ETA" type="number" value={filters.max_eta} onChange={(e) => setFilters({ ...filters, max_eta: e.target.value })} />
          <input style={{ width: 110 }} placeholder="Min Rating" type="number" step="0.1" value={filters.min_rating} onChange={(e) => setFilters({ ...filters, min_rating: e.target.value })} />
          <button className="primary" onClick={load}>Search</button>
        </div>
      </div>

      {err && <div className="error">{err}</div>}
      <div className="grid">
        {restaurants.map((r) => (
          <Link to={`/restaurants/${r.id}`} key={r.id} className="card" style={{ display: 'block' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <strong>{r.name}</strong>
              <span className="badge">{r.is_open ? (r.open_now ? 'Open' : r.open_hours) : 'Closed'}</span>
            </div>
            <div style={{ color: 'var(--muted)', fontSize: '0.88rem', margin: '6px 0' }}>
              {r.cuisine} • ★ {r.rating} • {'₹'.repeat(r.price_band)} • ~{r.eta_minutes} min ({r.distance_km} km)
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>{r.description}</div>
          </Link>
        ))}
      </div>
    </div>
  )
}
