import React, { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { apiFetch, getToken, setToken } from './api.js'
import AuthPage from './pages/AuthPage.jsx'
import ProfilePage from './pages/ProfilePage.jsx'
import SearchPage from './pages/SearchPage.jsx'
import MenuPage from './pages/MenuPage.jsx'
import CartPage from './pages/CartPage.jsx'
import OrdersPage from './pages/OrdersPage.jsx'
import GroupOrderPage from './pages/GroupOrderPage.jsx'
import GenieChatPage from './pages/GenieChatPage.jsx'

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  const loadUser = async () => {
    if (!getToken()) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const me = await apiFetch('/api/auth/me')
      setUser(me)
    } catch {
      setToken('')
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadUser()
  }, [])

  const logout = () => {
    setToken('')
    setUser(null)
    navigate('/auth')
  }

  if (loading) return <div className="container">Loading Twiggy Genie...</div>

  return (
    <>
      <nav className="nav">
        <NavLink to="/" className="brand">Twiggy Genie</NavLink>
        {user ? (
          <div className="nav-links">
            <NavLink to="/" end>Restaurants</NavLink>
            <NavLink to="/genie">Genie Chat</NavLink>
            <NavLink to="/cart">Cart</NavLink>
            <NavLink to="/orders">Orders</NavLink>
            <NavLink to="/group">Group Order</NavLink>
            <NavLink to="/profile">{user.name} ({user.diet})</NavLink>
            <button onClick={logout}>Logout</button>
          </div>
        ) : (
          <div className="nav-links">
            <NavLink to="/auth">Login / Sign Up</NavLink>
          </div>
        )}
      </nav>
      <div className="container">
        <Routes>
          <Route path="/auth" element={user ? <Navigate to="/" /> : <AuthPage onAuth={setUser} />} />
          <Route path="/" element={user ? <SearchPage user={user} /> : <Navigate to="/auth" />} />
          <Route path="/restaurants/:id" element={user ? <MenuPage /> : <Navigate to="/auth" />} />
          <Route path="/cart" element={user ? <CartPage /> : <Navigate to="/auth" />} />
          <Route path="/orders" element={user ? <OrdersPage /> : <Navigate to="/auth" />} />
          <Route path="/genie" element={user ? <GenieChatPage user={user} /> : <Navigate to="/auth" />} />
          <Route path="/group" element={user ? <GroupOrderPage /> : <Navigate to="/auth" />} />
          <Route path="/group/:code" element={user ? <GroupOrderPage /> : <Navigate to="/auth" />} />
          <Route path="/profile" element={user ? <ProfilePage user={user} onUpdate={setUser} /> : <Navigate to="/auth" />} />
        </Routes>
      </div>
    </>
  )
}
