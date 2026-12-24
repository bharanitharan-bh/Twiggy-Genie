import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiFetch } from '../api.js'

export default function CartPage() {
  const [cart, setCart] = useState(null)
  const [preview, setPreview] = useState(null)
  const [hvConfirm, setHvConfirm] = useState(false)
  const [err, setErr] = useState('')
  const navigate = useNavigate()

  const load = () => apiFetch('/api/cart').then(setCart).catch((e) => setErr(e.message))

  useEffect(() => { load() }, [])

  const updateQty = async (itemId, qty) => {
    setErr('')
    setPreview(null)
    try {
      const res = await apiFetch(`/api/cart/items/${itemId}`, { method: 'PATCH', body: JSON.stringify({ quantity: qty }) })
      setCart(res)
    } catch (e) { setErr(e.message) }
  }

  const doPreview = async () => {
    setErr('')
    try {
      const p = await apiFetch('/api/orders/preview', { method: 'POST', body: JSON.stringify({}) })
      setPreview(p)
      setHvConfirm(false)
    } catch (e) { setErr(e.message) }
  }

  const doPlace = async () => {
    setErr('')
    try {
      await apiFetch('/api/orders', {
        method: 'POST',
        body: JSON.stringify({ confirmation_id: preview.confirmation_id, high_value_confirmed: hvConfirm }),
      })
      navigate('/orders')
    } catch (e) { setErr(e.message) }
  }

  if (!cart) return <div>Loading cart...</div>

  return (
    <div>
      <h2>Your Cart</h2>
      {err && <div className="error">{err}</div>}
      {cart.items.length === 0 ? (
        <div className="card">Your cart is empty. Browse restaurants or ask Twiggy Genie!</div>
      ) : (
        <div className="card">
          <h3>{cart.restaurant?.name}</h3>
          {cart.items.map((it) => (
            <div key={it.cart_item_id} className="row" style={{ justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
              <div>
                <strong>{it.name}</strong> <span style={{ color: 'var(--muted)' }}>₹{it.unit_price} each</span>
              </div>
              <div className="row">
                <button className="secondary" onClick={() => updateQty(it.cart_item_id, it.quantity - 1)}>-</button>
                <span>{it.quantity}</span>
                <button className="secondary" onClick={() => updateQty(it.cart_item_id, it.quantity + 1)}>+</button>
                <strong>₹{it.subtotal}</strong>
              </div>
            </div>
          ))}
          <div className="row" style={{ justifyContent: 'space-between', marginTop: 14 }}>
            <strong>Total: ₹{cart.total} • ETA ~{cart.eta_minutes} min</strong>
            <button className="primary" onClick={doPreview}>Preview Order</button>
          </div>
        </div>
      )}

      {preview && (
        <div className="card" style={{ borderColor: 'var(--accent)' }}>
          <h3>Order Preview (Confirm to Place)</h3>
          <p>Confirmation ID: <code>{preview.confirmation_id}</code></p>
          <p>Deliver to: {preview.address.address_line}, {preview.address.city}</p>
          <p>Total: <strong>₹{preview.total}</strong> • ETA: {preview.eta_minutes} min</p>
          {preview.requires_high_value_confirm && (
            <label className="row" style={{ color: 'var(--yellow)', marginBottom: 10 }}>
              <input style={{ width: 'auto' }} type="checkbox" checked={hvConfirm} onChange={(e) => setHvConfirm(e.target.checked)} />
              Order exceeds ₹2,000 — I explicitly confirm this high-value order.
            </label>
          )}
          <button className="primary" disabled={preview.requires_high_value_confirm && !hvConfirm} onClick={doPlace}>
            Confirm & Place Order
          </button>
        </div>
      )}
    </div>
  )
}
