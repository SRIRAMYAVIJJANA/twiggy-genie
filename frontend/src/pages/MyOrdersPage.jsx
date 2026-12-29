
import { useCallback, useEffect, useState } from 'react'
import { connectMCP, callMCPTool } from '../lib/mcpClient'
import './MyOrdersPage.css'

const API_URL = import.meta.env.VITE_API_URL

const ORDER_STEPS = [
  'PLACED',
  'ACCEPTED',
  'PREPARING',
  'OUT_FOR_DELIVERY',
  'DELIVERED'
]

const TERMINAL_STATUSES = ['DELIVERED', 'CANCELLED', 'REJECTED']

function formatAmount(amount) {
  return `₹${Number(amount || 0).toFixed(2)}`
}

function formatDate(value) {
  if (!value) return 'Date unavailable'

  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Date unavailable'
    : date.toLocaleString()
}

function formatStatus(status) {
  return String(status || 'UNKNOWN').replaceAll('_', ' ')
}

function OrderProgress({ status }) {
  const currentStep = ORDER_STEPS.indexOf(status)

  if (status === 'CANCELLED' || status === 'REJECTED') {
    return (
      <div className="orders-terminal-status">
        {status === 'CANCELLED'
          ? 'This order was cancelled.'
          : 'This order was rejected.'}
      </div>
    )
  }

  if (currentStep < 0) {
    return (
      <p className="orders-status-note">
        Latest status: {formatStatus(status)}
      </p>
    )
  }

  return (
    <div className="orders-progress">
      <div className="orders-progress-heading">
        <strong>Order progress</strong>
        <span>{currentStep + 1} of {ORDER_STEPS.length}</span>
      </div>

      <div className="orders-progress-track">
        {ORDER_STEPS.map((step, index) => (
          <div
            className={[
              'orders-progress-step',
              index <= currentStep ? 'complete' : '',
              index === currentStep ? 'current' : ''
            ].filter(Boolean).join(' ')}
            key={step}
          >
            <span className="orders-progress-dot">
              {index < currentStep ? '✓' : index + 1}
            </span>
            <small>
              {step === 'OUT_FOR_DELIVERY'
                ? 'On the way'
                : step.charAt(0) + step.slice(1).toLowerCase()}
            </small>
          </div>
        ))}
      </div>
    </div>
  )
}

function MyOrdersPage({ accessToken, userId }) {
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [expandedOrder, setExpandedOrder] = useState(null)
  const [trackedOrders, setTrackedOrders] = useState({})
  const [cancelOrderId, setCancelOrderId] = useState(null)
  const [busyOrderId, setBusyOrderId] = useState(null)
  const [feedback, setFeedback] = useState('')

  const loadOrders = useCallback(async (background = false) => {
    if (!accessToken || !userId) {
      setLoading(false)
      setRefreshing(false)
      return
    }

    try {
      const response = await fetch(
        `${API_URL}/orders/${encodeURIComponent(userId)}`,
        {
          headers: {
            Authorization: `Bearer ${accessToken}`
          }
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to load your orders.')
      }

      setOrders(Array.isArray(data.orders) ? data.orders : [])
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
      if (background) setRefreshing(false)
    }
  }, [accessToken, userId])

  useEffect(() => {
    let active = true

    const fetchOrders = async () => {
      if (!accessToken || !userId) {
        if (active) setLoading(false)
        return
      }

      try {
        const response = await fetch(
          `${API_URL}/orders/${encodeURIComponent(userId)}`,
          {
            headers: {
              Authorization: `Bearer ${accessToken}`
            }
          }
        )

        const data = await response.json()

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to load your orders.')
        }

        if (active) {
          setOrders(Array.isArray(data.orders) ? data.orders : [])
          setError('')
        }
      } catch (err) {
        if (active) setError(err.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    fetchOrders()

    const interval = window.setInterval(() => {
      if (active) loadOrders(true)
    }, 20000)

    return () => {
      active = false
      window.clearInterval(interval)
    }
  }, [accessToken, userId, loadOrders])

  async function handleTrackOrder(order) {
    if (!accessToken || busyOrderId) return

    setBusyOrderId(order.order_id)
    setFeedback('Fetching the latest order details...')

    try {
      await connectMCP(accessToken)

      const result = await callMCPTool('track_order', {
        order_id: Number(order.order_id)
      })

      if (result.error) {
        throw new Error(result.error)
      }

      if (!result.order) {
        throw new Error('Order details were not returned.')
      }

      setTrackedOrders(previous => ({
        ...previous,
        [order.order_id]: result
      }))

      setOrders(previous => previous.map(item =>
        String(item.order_id) === String(order.order_id)
          ? { ...item, ...result.order, order_id: item.order_id }
          : item
      ))

      setFeedback('')
    } catch (err) {
      setFeedback(err.message)
    } finally {
      setBusyOrderId(null)
    }
  }

  async function handleCancelOrder(order) {
    if (!accessToken || busyOrderId) return

    setBusyOrderId(order.order_id)
    setFeedback('Cancelling your order...')

    try {
      await connectMCP(accessToken)

      const result = await callMCPTool('cancel_order', {
        order_id: Number(order.order_id)
      })

      if (result.error) {
        throw new Error(result.error)
      }

      setCancelOrderId(null)
      setFeedback(result.message || 'Order cancelled successfully.')

      await loadOrders(true)
      await handleTrackOrder({
        ...order,
        status: result.status || 'CANCELLED'
      })
    } catch (err) {
      setFeedback(err.message)
    } finally {
      setBusyOrderId(null)
    }
  }

  const currentOrders = orders.filter(order =>
    !TERMINAL_STATUSES.includes(String(order.status).toUpperCase())
  )

  const pastOrders = orders.filter(order =>
    TERMINAL_STATUSES.includes(String(order.status).toUpperCase())
  )

  function renderOrder(order, isPast) {
    const id = order.order_id
    const status = String(order.status || '').toUpperCase()
    const tracked = trackedOrders[id]
    const items = tracked?.items || order.items || []
    const canCancel = ['PLACED', 'ACCEPTED'].includes(status)
    const isExpanded = expandedOrder === id

    return (
      <article className="orders-card" key={id}>
        <div className="orders-card-heading">
          <div>
            <span className="orders-eyebrow">ORDER</span>
            <h3>#{id}</h3>
            <time>{formatDate(order.created_at)}</time>
          </div>

          <span className={`mcp-status status-${status.toLowerCase()}`}>
            {formatStatus(status)}
          </span>
        </div>

        <div className="orders-card-summary">
          <span>{items.length} item{items.length === 1 ? '' : 's'}</span>
          <strong>{formatAmount(order.total_amount)}</strong>
        </div>

        <div className="orders-card-actions">
          {!isPast && (
            <button
              type="button"
              onClick={() => handleTrackOrder(order)}
              disabled={busyOrderId === id}
            >
              {busyOrderId === id ? 'Please wait...' : 'Track order'}
            </button>
          )}

          <button
            type="button"
            className="orders-secondary-button"
            onClick={() => setExpandedOrder(isExpanded ? null : id)}
          >
            {isExpanded ? 'Hide details' : 'View details'}
          </button>
        </div>

        {isExpanded && (
          <div className="orders-card-details">
            {!isPast && <OrderProgress status={status} />}

            {isPast && (
              <p className="orders-status-note">
                Order status: {formatStatus(status)}
              </p>
            )}

            <h4>Items in this order</h4>

            {items.length === 0 ? (
              <p>Item details are unavailable.</p>
            ) : (
              <div className="orders-items-list">
                {items.map((item, index) => (
                  <div
                    className="orders-item-row"
                    key={`${item.dish_id || item.dish_name}-${index}`}
                  >
                    <span>
                      {item.dish_name} × {item.quantity}
                    </span>
                    <strong>{formatAmount(item.subtotal)}</strong>
                  </div>
                ))}
              </div>
            )}

            <div className="orders-total-row">
              <span>Total paid</span>
              <strong>{formatAmount(order.total_amount)}</strong>
            </div>

            {canCancel && (
              <div className="orders-cancel-section">
                {cancelOrderId === id ? (
                  <div className="orders-cancel-confirm">
                    <p>
                      Are you sure you want to cancel order #{id}?
                    </p>
                    <button
                      type="button"
                      onClick={() => handleCancelOrder(order)}
                      disabled={busyOrderId === id}
                    >
                      Confirm cancellation
                    </button>
                    <button
                      type="button"
                      className="orders-secondary-button"
                      onClick={() => setCancelOrderId(null)}
                      disabled={busyOrderId === id}
                    >
                      Keep order
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    className="orders-cancel-button"
                    onClick={() => setCancelOrderId(id)}
                  >
                    Cancel order
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </article>
    )
  }

  return (
    <main className="my-orders-page">
      <header className="my-orders-header">
        <div>
          <span className="orders-eyebrow">YOUR TWIGGY ACCOUNT</span>
          <h1>My Orders 📦</h1>
          <p>Track current orders and revisit your previous meals.</p>
        </div>

        <button
          type="button"
          className="orders-refresh-button"
          onClick={() => {
            setRefreshing(true)
            loadOrders(true)
          }}
          disabled={refreshing}
        >
          {refreshing ? 'Refreshing...' : '↻ Refresh'}
        </button>
      </header>

      {feedback && (
        <p className="orders-feedback" role="status">{feedback}</p>
      )}

      {error && (
        <p className="orders-error" role="alert">{error}</p>
      )}

      {loading ? (
        <p className="orders-loading">Loading your orders...</p>
      ) : (
        <>
          <section className="orders-section">
            <div className="orders-section-heading">
              <div>
                <h2>Current Orders</h2>
                <p>Orders that are still in progress.</p>
              </div>
              <span>{currentOrders.length}</span>
            </div>

            {currentOrders.length === 0 ? (
              <div className="orders-empty-state">
                <span>🍽️</span>
                <h3>No current orders</h3>
                <p>Your next delicious meal could be just a chat away.</p>
              </div>
            ) : (
              <div className="orders-list">
                {currentOrders.map(order => renderOrder(order, false))}
              </div>
            )}
          </section>

          <section className="orders-section">
            <div className="orders-section-heading">
              <div>
                <h2>Past Orders</h2>
                <p>Your delivered and cancelled orders.</p>
              </div>
              <span>{pastOrders.length}</span>
            </div>

            {pastOrders.length === 0 ? (
              <div className="orders-empty-state">
                <span>🧾</span>
                <h3>No past orders yet</h3>
                <p>Your completed orders will appear here.</p>
              </div>
            ) : (
              <div className="orders-list">
                {pastOrders.map(order => renderOrder(order, true))}
              </div>
            )}
          </section>
        </>
      )}
    </main>
  )
}

export default MyOrdersPage
