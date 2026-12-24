import React, { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { apiFetch } from '../api.js'

export default function GroupOrderPage() {
  const { code } = useParams()
  const [shareCode, setShareCode] = useState(code || '')
  const [group, setGroup] = useState(null)
  const [dishId, setDishId] = useState('')
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const navigate = useNavigate()

  const loadGroup = async (c) => {
    setErr('')
    try {
      const g = await apiFetch(`/api/groups/${c}`)
      setGroup(g)
    } catch (e) { setErr(e.message) }
  }

  useEffect(() => {
    if (code) loadGroup(code)
  }, [code])

  const createGroup = async () => {
    setErr('')
    try {
      const g = await apiFetch('/api/groups', { method: 'POST', body: JSON.stringify({}) })
      setGroup(g)
      setShareCode(g.share_code)
      navigate(`/group/${g.share_code}`)
    } catch (e) { setErr(e.message) }
  }

  const addItem = async (e) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      const g = await apiFetch(`/api/groups/${group.share_code}/items`, {
        method: 'POST',
        body: JSON.stringify({ dish_id: dishId.trim(), quantity: 1 }),
      })
      setGroup(g)
      setDishId('')
      setMsg('Item added (your diet & allergens verified)!')
    } catch (e2) { setErr(e2.message) }
  }

  const checkout = async () => {
    setErr('')
    try {
      await apiFetch(`/api/groups/${group.share_code}/checkout`, { method: 'POST' })
      navigate('/orders')
    } catch (e) { setErr(e.message) }
  }

  return (
    <div>
      <h2>Group Ordering (Shared Link)</h2>
      <p style={{ color: 'var(--muted)' }}>Each member's diet and allergens are strictly enforced on their items.</p>
      {err && <div className="error">{err}</div>}
      {msg && <div className="success">{msg}</div>}

      <div className="card row">
        <button className="primary" onClick={createGroup}>Create New Group Link</button>
        <input style={{ width: 180 }} placeholder="Enter Share Code" value={shareCode} onChange={(e) => setShareCode(e.target.value.toUpperCase())} />
        <button className="secondary" onClick={() => navigate(`/group/${shareCode}`)}>Join Group</button>
      </div>

      {group && (
        <div className="card">
          <h3>Share Code: <code>{group.share_code}</code> ({group.status})</h3>
          <p>Share URL: <code>{window.location.origin}/group/{group.share_code}</code></p>
          <p>Restaurant: {group.restaurant_name || 'Any (set by first item)'} • Total: <strong>₹{group.total}</strong></p>

          {group.status === 'OPEN' && (
            <form onSubmit={addItem} className="row" style={{ marginBottom: 12 }}>
              <input style={{ width: 200 }} placeholder="Dish ID (e.g. D0001)" value={dishId} onChange={(e) => setDishId(e.target.value)} required />
              <button className="primary" type="submit">Add My Item</button>
            </form>
          )}

          {group.items.map((it) => (
            <div key={it.id} style={{ padding: '6px 0', borderBottom: '1px solid var(--border)' }}>
              <strong>{it.member_name}</strong>: {it.quantity}x {it.dish_name} (₹{it.subtotal})
            </div>
          ))}

          {group.status === 'OPEN' && group.items.length > 0 && (
            <button className="primary" style={{ marginTop: 12 }} onClick={checkout}>Host: Place Group Order</button>
          )}
        </div>
      )}
    </div>
  )
}
