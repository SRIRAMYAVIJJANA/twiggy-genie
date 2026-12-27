
import { useState } from 'react'
import { callMCPTool } from '../../lib/mcpClient'

function OrderManagement() {
  const [orderId, setOrderId] = useState('')
  const [orderDetails, setOrderDetails] = useState(null)
  const [cancelPending, setCancelPending] = useState(false)
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState('')

  async function handleTrackOrder(event) {
    event.preventDefault()

    const id = Number(orderId)

    if (!Number.isInteger(id) || id <= 0) {
      setFeedback('Please enter a valid order ID.')
      return
    }

    if (busy) return

    setBusy(true)
    setFeedback('Fetching your order details...')
    setCancelPending(false)
    setOrderDetails(null)

    try {
      const result = await callMCPTool('track_order', {
        order_id: id
      })

      if (result.error) {
        throw new Error(result.error)
      }

      if (!result.order) {
        throw new Error('Order details were not returned.')
      }

      setOrderDetails(result)
      setFeedback('Order details loaded successfully.')
    } catch (error) {
      setFeedback(error.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleCancelOrder() {
    if (!orderDetails?.order?.id || busy) return

    setBusy(true)
    setFeedback('Cancelling your order...')

    try {
      const result = await callMCPTool('cancel_order', {
        order_id: Number(orderDetails.order.id)
      })

      if (result.error) {
        throw new Error(result.error)
      }

      setOrderDetails((previous) => ({
        ...previous,
        order: {
          ...previous.order,
          status: result.status || 'CANCELLED'
        }
      }))

      setCancelPending(false)
      setFeedback(result.message || 'Order cancelled successfully.')
    } catch (error) {
      setFeedback(error.message)
    } finally {
      setBusy(false)
    }
  }

  const status = orderDetails?.order?.status

  const canCancel = ['PLACED', 'ACCEPTED'].includes(status)

  return (
    <div className="mcp-order-management">
      <h4>Track or cancel an order</h4>

      <form onSubmit={handleTrackOrder}>
        <input
          type="number"
          min="1"
          step="1"
          placeholder="Enter your order ID"
          value={orderId}
          onChange={(event) => setOrderId(event.target.value)}
          disabled={busy}
        />

        <button type="submit" disabled={busy || !orderId.trim()}>
          {busy ? 'Please wait...' : 'Track order'}
        </button>
      </form>

      {feedback && (
        <p className="mcp-feedback" role="status">
          {feedback}
        </p>
      )}

      {orderDetails && (
        <div className="mcp-tracked-order">
          <div className="mcp-tracked-order-heading">
            <strong>Order #{orderDetails.order.id}</strong>
            <span className="mcp-status">
              {orderDetails.order.status}
            </span>
          </div>

          <p>
            Total: ₹{orderDetails.order.total_amount}
          </p>

          <h5>Order items</h5>

          {orderDetails.items?.map((item) => (
            <div
              className="mcp-cart-row"
              key={item.dish_id}
            >
              <span>
                {item.dish_name} × {item.quantity}
              </span>
              <strong>₹{item.subtotal}</strong>
            </div>
          ))}

          {canCancel && !cancelPending && (
            <button
              type="button"
              className="cancel-preview-button"
              onClick={() => setCancelPending(true)}
              disabled={busy}
            >
              Cancel this order
            </button>
          )}

          {cancelPending && (
            <div className="mcp-cancel-confirmation">
              <p>
                Are you sure you want to cancel order #
                {orderDetails.order.id}?
              </p>

              <button
                type="button"
                className="confirm-order-button"
                onClick={handleCancelOrder}
                disabled={busy}
              >
                Yes, cancel order
              </button>

              <button
                type="button"
                className="cancel-preview-button"
                onClick={() => setCancelPending(false)}
                disabled={busy}
              >
                Keep order
              </button>
            </div>
          )}

          {!canCancel && status !== 'CANCELLED' && (
            <p className="mcp-expiry-note">
              This order can no longer be cancelled.
            </p>
          )}

          {status === 'CANCELLED' && (
            <p className="mcp-feedback">
              This order has been cancelled.
            </p>
          )}
        </div>
      )}
    </div>
  )
}

export default OrderManagement
