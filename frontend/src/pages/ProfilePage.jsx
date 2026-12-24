import React, { useState } from 'react'
import { apiFetch } from '../api.js'

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']

export default function ProfilePage({ user, onUpdate }) {
  const [form, setForm] = useState({
    name: user.name,
    city: user.city,
    address_line: user.address_line,
    lat: user.lat,
    lng: user.lng,
    diet: user.diet,
    allergens: (user.allergens || []).join(', '),
    default_budget: user.default_budget || '',
  })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const save = async (e) => {
    e.preventDefault()
    setMsg('')
    setErr('')
    try {
      const updated = await apiFetch('/api/auth/me', {
        method: 'PUT',
        body: JSON.stringify({
          name: form.name,
          city: form.city,
          address_line: form.address_line,
          lat: Number(form.lat),
          lng: Number(form.lng),
          diet: form.diet,
          allergens: form.allergens.split(',').map((s) => s.trim().toLowerCase()).filter(Boolean),
          default_budget: form.default_budget ? Number(form.default_budget) : null,
        }),
      })
      onUpdate(updated)
      setMsg('Profile saved!')
    } catch (e2) {
      setErr(e2.message)
    }
  }

  return (
    <div className="card" style={{ maxWidth: 540 }}>
      <h2>Your Profile & Preferences</h2>
      {msg && <div className="success">{msg}</div>}
      {err && <div className="error">{err}</div>}
      <form onSubmit={save} style={{ display: 'grid', gap: 10 }}>
        <label>Name <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
        <label>City
          <select value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}>
            {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label>Address <input value={form.address_line} onChange={(e) => setForm({ ...form, address_line: e.target.value })} /></label>
        <div className="row">
          <label style={{ flex: 1 }}>Lat <input type="number" step="0.0001" value={form.lat} onChange={(e) => setForm({ ...form, lat: e.target.value })} /></label>
          <label style={{ flex: 1 }}>Lng <input type="number" step="0.0001" value={form.lng} onChange={(e) => setForm({ ...form, lng: e.target.value })} /></label>
        </div>
        <label>Diet
          <select value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })}>
            <option value="veg">Veg (no egg)</option>
            <option value="nonveg">Non-Veg</option>
            <option value="jain">Jain</option>
          </select>
        </label>
        <label>Allergens (comma-separated) <input value={form.allergens} onChange={(e) => setForm({ ...form, allergens: e.target.value })} /></label>
        <label>Default Budget (₹) <input type="number" value={form.default_budget} onChange={(e) => setForm({ ...form, default_budget: e.target.value })} /></label>
        <button className="primary" type="submit">Save Profile</button>
      </form>
    </div>
  )
}
