
import { useState, useEffect } from 'react'
import './ProfilePage.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const allergenOptions = [
  'peanut',
  'tree_nut',
  'dairy',
  'egg',
  'soy',
  'gluten',
  'shellfish'
]

function ProfilePage({
  accessToken,
  userId,
  initialProfile = null,
  onProfileSaved
}) {
  const [diet, setDiet] = useState('veg')
  const [allergens, setAllergens] = useState([])
  const [city, setCity] = useState('')
  const [budget, setBudget] = useState('0')
  const [address, setAddress] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Previous orders
  const [orders, setOrders] = useState([])
  const [ordersLoading, setOrdersLoading] = useState(false)
  const [ordersError, setOrdersError] = useState('')
  const [expandedOrder, setExpandedOrder] = useState(null)

  // Load existing profile
  useEffect(() => {
    if (!initialProfile) return

    setDiet(initialProfile.diet || 'veg')
    setAllergens(initialProfile.allergens || [])
    setCity(initialProfile.city || '')
    setBudget(String(initialProfile.budget ?? 0))
    setAddress(initialProfile.address || '')
  }, [initialProfile])

  // Fetch previous transactions
  useEffect(() => {
    if (!userId || !accessToken || !initialProfile) return

    let active = true

    async function fetchOrders() {
      setOrdersLoading(true)
      setOrdersError('')

      try {
        const response = await fetch(
          `${API_URL}/orders/${encodeURIComponent(userId)}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`
            }
          }
        )

        if (!response.ok) {
          throw new Error('Unable to load previous orders.')
        }

        const data = await response.json()

        if (active) {
          setOrders(data.orders || [])
        }
      } catch (err) {
        if (active) {
          setOrdersError(err.message)
        }
      } finally {
        if (active) {
          setOrdersLoading(false)
        }
      }
    }

    fetchOrders()

    return () => {
      active = false
    }
  }, [userId, accessToken, initialProfile])

  function toggleAllergen(value) {
    setAllergens(current =>
      current.includes(value)
        ? current.filter(item => item !== value)
        : [...current, value]
    )
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')

    if (!city.trim()) {
      setError('Please enter your city.')
      return
    }

    setLoading(true)

    try {
      const response = await fetch(`${API_URL}/api/profile`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${accessToken}`
        },
        body: JSON.stringify({
          diet,
          allergens,
          city: city.trim(),
          budget: Number(budget),
          address: address.trim() || null
        })
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to save profile.')
      }

      onProfileSaved({
        diet,
        allergens,
        city: city.trim(),
        budget: Number(budget),
        address: address.trim()
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  function formatDate(date) {
    if (!date) return 'Date unavailable'

    const parsedDate = new Date(date)

    if (Number.isNaN(parsedDate.getTime())) {
      return 'Date unavailable'
    }

    return parsedDate.toLocaleString()
  }

  function formatAmount(amount) {
    return `₹${Number(amount || 0).toFixed(2)}`
  }

  return (
    <div className="profile-page">

      {/* Profile form */}
      <form className="profile-card" onSubmit={handleSubmit}>
        <h1>Let's personalize Twiggy Genie 🍜</h1>
        <p>Tell us a little about your food preferences.</p>

        <label>Food preference</label>

        <select
          value={diet}
          onChange={e => setDiet(e.target.value)}
        >
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-vegetarian</option>
        </select>

        <small>
          This helps personalize recommendations. It does not restrict your orders.
        </small>

        <label>Allergens</label>

        <p className="profile-hint">
          Select ingredients you are allergic to. These will be treated as hard restrictions.
        </p>

        <div className="allergen-options">
          {allergenOptions.map(item => (
            <label key={item} className="allergen-option">
              <input
                type="checkbox"
                checked={allergens.includes(item)}
                onChange={() => toggleAllergen(item)}
              />
              {item.replace('_', ' ')}
            </label>
          ))}
        </div>

        <label>City</label>

        <input
          value={city}
          onChange={e => setCity(e.target.value)}
          placeholder="Enter your city"
          required
        />

        <label>Default budget (₹)</label>

        <input
          type="number"
          min="0"
          value={budget}
          onChange={e => setBudget(e.target.value)}
          required
        />

        <small>Enter 0 if you don't want a default budget.</small>

        <label>Delivery address (optional)</label>

        <textarea
          value={address}
          onChange={e => setAddress(e.target.value)}
          placeholder="Enter your delivery address"
        />

        {error && (
          <p className="profile-error">{error}</p>
        )}

        <button type="submit" disabled={loading}>
          {loading
            ? 'Saving...'
            : initialProfile
              ? 'Update profile'
              : 'Save and continue'}
        </button>
      </form>

      {/* Previous transactions */}
      {initialProfile && (
        <section className="order-history">

          <h2>My Orders 🛍️</h2>
          <p>Your previous transactions and order details.</p>

          {ordersLoading && (
            <p>Loading your previous orders...</p>
          )}

          {ordersError && (
            <p className="profile-error">{ordersError}</p>
          )}

          {!ordersLoading &&
            !ordersError &&
            orders.length === 0 && (
              <div className="empty-cart">
                <span>🛒</span>
                <h3>No previous orders yet</h3>
                <p>Your completed and cancelled orders will appear here.</p>
              </div>
            )}

          {!ordersLoading && !ordersError && (
            <div className="order-history-list">

              {orders.map((order, index) => {
                const orderId = order.order_id ?? order.id ?? index
                const items = order.items || []
                const isExpanded = expandedOrder === orderId

                return (
                  <div className="order-history-card" key={orderId}>

                    <div className="order-history-header">
                      <div>
                        <h3>Order #{order.order_id ?? order.id ?? index + 1}</h3>
                        <p>{formatDate(order.created_at)}</p>
                      </div>

                      <span className={`order-status ${(order.status || 'unknown').toLowerCase()}`}>
                        {order.status || 'Unknown'}
                      </span>
                    </div>

                    <div className="order-history-summary">
                      <span>{items.length} item(s)</span>
                      <strong>
                        {formatAmount(order.total_amount)}
                      </strong>
                    </div>

                    <button
                      type="button"
                      className="order-details-button"
                      onClick={() =>
                        setExpandedOrder(isExpanded ? null : orderId)
                      }
                    >
                      {isExpanded ? 'Hide details ▲' : 'View details ▼'}
                    </button>

                    {isExpanded && (
                      <div className="order-history-details">

                        <h4>Items ordered</h4>

                        {items.length === 0 ? (
                          <p>No item details available.</p>
                        ) : (
                          items.map((item, itemIndex) => (
                            <div
                              className="order-history-item"
                              key={item.dish_id ?? itemIndex}
                            >
                              <span>
                                {item.dish_name || item.name || 'Dish'}
                                {' × '}
                                {item.quantity || 1}
                              </span>

                              <strong>
                                {formatAmount(
                                  item.subtotal ??
                                  (Number(item.price || 0) * Number(item.quantity || 1))
                                )}
                              </strong>
                            </div>
                          ))
                        )}

                        <div className="order-history-total">
                          <span>Total amount</span>
                          <strong>
                            {formatAmount(order.total_amount)}
                          </strong>
                        </div>

                      </div>
                    )}

                  </div>
                )
              })}

            </div>
          )}

        </section>
      )}

    </div>
  )
}

export default ProfilePage
