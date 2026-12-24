import React, { useState } from 'react'
import { apiFetch, setToken } from '../api.js'

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']

export default function AuthPage({ onAuth }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({
    email: '',
    password: '',
    name: 'Foodie',
    city: 'Bengaluru',
    address_line: 'MG Road, City Centre',
    diet: 'veg',
    allergens: '',
    default_budget: '',
  })
  const [err, setErr] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    setErr('')
    try {
      const path = mode === 'login' ? '/api/auth/login' : '/api/auth/signup'
      const body =
        mode === 'login'
          ? { email: form.email, password: form.password }
          : {
              ...form,
              allergens: form.allergens.split(',').map((s) => s.trim()).filter(Boolean),
              default_budget: form.default_budget ? Number(form.default_budget) : null,
            }
      const res = await apiFetch(path, { method: 'POST', body: JSON.stringify(body) })
      setToken(res.access_token)
      onAuth(res.user)
    } catch (e2) {
      setErr(e2.message)
    }
  }

  return (
    <div className="card" style={{ maxWidth: 460, margin: '24px auto' }}>
      <h2>{mode === 'login' ? 'Log in to Twiggy Genie' : 'Create your account'}</h2>
      {err && <div className="error">{err}</div>}
      <form onSubmit={submit} style={{ display: 'grid', gap: 10 }}>
        <input placeholder="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input placeholder="Password (min 6 chars)" type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        {mode === 'signup' && (
          <>
            <input placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <select value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}>
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <input placeholder="Address" value={form.address_line} onChange={(e) => setForm({ ...form, address_line: e.target.value })} />
            <select value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })}>
              <option value="veg">Veg (no egg)</option>
              <option value="nonveg">Non-Veg</option>
              <option value="jain">Jain</option>
            </select>
            <input placeholder="Allergens (comma separated, e.g. peanut, dairy)" value={form.allergens} onChange={(e) => setForm({ ...form, allergens: e.target.value })} />
            <input placeholder="Default budget ₹ (optional)" type="number" value={form.default_budget} onChange={(e) => setForm({ ...form, default_budget: e.target.value })} />
          </>
        )}
        <button className="primary" type="submit">{mode === 'login' ? 'Log In' : 'Sign Up'}</button>
      </form>
      <div style={{ marginTop: 12 }}>
        <button className="secondary" onClick={() => setMode(mode === 'login' ? 'signup' : 'login')}>
          {mode === 'login' ? 'Need an account? Sign Up' : 'Already have an account? Log In'}
        </button>
      </div>
    </div>
  )
}
