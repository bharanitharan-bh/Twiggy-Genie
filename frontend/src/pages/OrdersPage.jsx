import React, { useEffect, useState } from 'react'
import { apiFetch, orderStreamUrl } from '../api.js'

const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export default function OrdersPage() {
  const [orders, setOrders] = useState([])
  const [err, setErr] = useState('')

  useEffect(() => {
    apiFetch('/api/orders').then((res) => {
      setOrders(res.orders)
      res.orders.forEach((o) => {
        if (o.status !== 'DELIVERED') {
          const es = new EventSource(orderStreamUrl(o.order_id))
          es.onmessage = (ev) => {
            const data = JSON.parse(ev.data)
            if (data.status) {
              setOrders((prev) => prev.map((x) => (x.order_id === o.order_id ? { ...x, status: data.status } : x)))
              if (data.status === 'DELIVERED') es.close()
            }
          }
          es.onerror = () => es.close()
        }
      })
    }).catch((e) => setErr(e.message))
  }, [])

  return (
    <div>
      <h2>Order Tracking</h2>
      {err && <div className="error">{err}</div>}
      {orders.length === 0 ? (
        <div className="card">No orders placed yet.</div>
      ) : (
        orders.map((o) => {
          const idx = STEPS.indexOf(o.status)
          return (
            <div className="card" key={o.order_id}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <strong>{o.restaurant_name} — ₹{o.total}</strong>
                <span className="badge" style={{ color: 'var(--accent)', border: '1px solid var(--accent)' }}>{o.status}</span>
              </div>
              <div style={{ fontSize: '0.85rem', color: 'var(--muted)', margin: '6px 0' }}>
                Order ID: {o.order_id} • ETA ~{o.eta_minutes} min
              </div>
              <div className="row" style={{ marginTop: 8 }}>
                {STEPS.map((s, i) => (
                  <span key={s} className="badge" style={{ background: i <= idx ? 'var(--accent)' : '#232838', color: i <= idx ? '#fff' : 'var(--muted)' }}>
                    {s}
                  </span>
                ))}
              </div>
            </div>
          )
        })
      )}
    </div>
  )
}
