import React, { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { apiFetch } from '../api.js'

export default function MenuPage() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    apiFetch(`/api/restaurants/${id}/menu`).then(setData).catch((e) => setErr(e.message))
  }, [id])

  const addToCart = async (dishId) => {
    setMsg('')
    setErr('')
    try {
      await apiFetch('/api/cart/items', { method: 'POST', body: JSON.stringify({ dish_id: dishId, quantity: 1 }) })
      setMsg('Added to cart!')
    } catch (e) {
      setErr(e.message)
    }
  }

  if (!data && !err) return <div>Loading menu...</div>

  return (
    <div>
      {err && <div className="error">{err}</div>}
      {msg && <div className="success">{msg} <button className="secondary" onClick={() => navigate('/cart')}>View Cart</button></div>}
      {data && (
        <>
          <div className="card">
            <h2>{data.restaurant.name}</h2>
            <div style={{ color: 'var(--muted)' }}>
              {data.restaurant.cuisine} • {data.restaurant.city} • ★ {data.restaurant.rating} • Hours: {data.restaurant.open_hours} • {data.restaurant.is_open ? 'Open' : 'CLOSED'}
            </div>
          </div>
          <div className="grid">
            {data.dishes.map((d) => (
              <div className="card" key={d.id}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <strong>{d.name}</strong>
                  <span className={`badge ${d.veg_type}`}>{d.veg_type}{d.jain_friendly ? ' • Jain' : ''}</span>
                </div>
                <div style={{ margin: '6px 0', color: 'var(--muted)', fontSize: '0.88rem' }}>
                  ₹{d.price} • Spice {d.spice_level}/5 • ★ {d.rating} • ~{d.eta_minutes} min
                </div>
                {d.allergens?.length > 0 && (
                  <div style={{ fontSize: '0.8rem', color: 'var(--yellow)', marginBottom: 6 }}>
                    Allergens: {d.allergens.join(', ')}
                  </div>
                )}
                {d.blocked_reason ? (
                  <div style={{ fontSize: '0.8rem', color: 'var(--red)' }}>{d.blocked_reason}</div>
                ) : (
                  <button className="primary" disabled={!data.restaurant.is_open} onClick={() => addToCart(d.id)}>
                    {data.restaurant.is_open ? 'Add to Cart' : 'Restaurant Closed'}
                  </button>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
