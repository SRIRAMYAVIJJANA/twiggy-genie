
import { useState, useEffect } from 'react'
import './ProfilePage.css'

const API_URL = import.meta.env.VITE_API_URL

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
  const [diet, setDiet] = useState(() => initialProfile?.diet || 'veg')
  const [allergens, setAllergens] = useState(() => initialProfile?.allergens || [])
  const [city, setCity] = useState(() => initialProfile?.city || '')
  const [budget, setBudget] = useState(() => String(initialProfile?.budget ?? 0))
  const [address, setAddress] = useState(() => initialProfile?.address || '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Previous orders
  const [orders, setOrders] = useState([])
  const [ordersLoading, setOrdersLoading] = useState(false)
  const [ordersError, setOrdersError] = useState('')
  const [expandedOrder, setExpandedOrder] = useState(null)
  const [activeTab, setActiveTab] = useState('preferences')
  const [orderQuery, setOrderQuery] = useState('')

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

      {initialProfile && <div className="profile-tabs" role="tablist" aria-label="Profile sections">
        <button type="button" role="tab" aria-selected={activeTab === 'preferences'} className={activeTab === 'preferences' ? 'active' : ''} onClick={() => setActiveTab('preferences')}>Preferences</button>
        <button type="button" role="tab" aria-selected={activeTab === 'orders'} className={activeTab === 'orders' ? 'active' : ''} onClick={() => setActiveTab('orders')}>My Orders</button>
      </div>}
      {(!initialProfile || activeTab === 'preferences') && <form className="profile-card" onSubmit={handleSubmit}>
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
      </form>}

      {/* Previous transactions */}
      {initialProfile && activeTab === 'orders' && (
        <section className="order-history">

          <h2>My Orders 🛍️</h2>
          <p>Your active and previous orders.</p>
          <label className="order-search-label">Find an order
            <input type="search" value={orderQuery} onChange={(event) => setOrderQuery(event.target.value)} placeholder="Search by order number or status" />
          </label>
          {orders.filter((order) => !['delivered', 'cancelled', 'rejected'].includes(String(order.status || '').toLowerCase())).length > 0 && <div className="active-orders">
            <h3>Track your active orders</h3>
            {orders.filter((order) => !['delivered', 'cancelled', 'rejected'].includes(String(order.status || '').toLowerCase())).map((order, index) => <article className="active-order-card" key={order.order_id ?? order.id ?? index}>
              <strong>Order #{order.order_id ?? order.id ?? index + 1}</strong>
              <span>{String(order.status || 'Order placed').replace(/_/g, ' ')}</span>
              <small>{formatDate(order.created_at)}</small>
            </article>)}
          </div>}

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

              {orders.filter((order) => {
                const term = orderQuery.trim().toLowerCase()
                return !term || String(order.order_id ?? order.id ?? '').toLowerCase().includes(term) || String(order.status || '').toLowerCase().includes(term)
              }).map((order, index) => {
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
