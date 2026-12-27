
import { useState, useEffect } from 'react'
import { callMCPTool, connectMCP, disconnectMCP } from '../../lib/mcpClient'
import './ChatAssistant.css'
import OrderManagement from './OrderManagement'
import CartPage from '../layout/CartPage'

const API_URL = import.meta.env.VITE_API_URL

function ChatAssistant({ location, onGetLocation, accessToken, profile, activePage }) {
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
    }
  ])
  const [recommendations, setRecommendations] = useState([])
  const [loading, setLoading] = useState(false)

  const [mcpConnected, setMcpConnected] = useState(false)
  const [mcpBusy, setMcpBusy] = useState(false)
  const [mcpMessage, setMcpMessage] = useState('')
  const [cart, setCart] = useState(null)
  const [preview, setPreview] = useState(null)
  const [extraConfirmed, setExtraConfirmed] = useState(false)

  // The backend loads the authoritative saved profile using the access token.
  // This prop keeps the already-fetched profile available to this component.
  void profile

  useEffect(() => {
    if (!accessToken) return

    let active = true

    async function initializeMCP() {
      setMcpBusy(true)
      setMcpMessage('Connecting to Twiggy MCP automatically...')

      try {
        await connectMCP(accessToken)

        const ping = await callMCPTool('ping')
        if (ping.error) throw new Error(ping.error)

        if (!active) return

        setMcpConnected(true)
        await refreshCart()

        if (active) {
          setMcpMessage('Connected securely! Your cart is ready.')
        }
      } catch (error) {
        await disconnectMCP()

        if (active) {
          setMcpConnected(false)
          setCart(null)
          setMcpMessage(`MCP connection failed: ${error.message}`)
        }
      } finally {
        if (active) setMcpBusy(false)
      }
    }

    initializeMCP()

    return () => {
      active = false
    }
  }, [accessToken])

  async function handleSend(event) {
    event.preventDefault()

    const userMessage = message.trim()
    if (!userMessage || loading) return

    setMessages((previous) => [
      ...previous,
      { role: 'user', content: userMessage }
    ])

    setMessage('')
    setRecommendations([])
    setLoading(true)

    try {
      const previousMessages = messages.map((item) => ({
        role: item.role,
        content: item.content
      }))

      const response = await fetch(`${API_URL}/ask`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {})
        },
        body: JSON.stringify({
          user_message: userMessage,
          conversation_history: previousMessages,
          latitude: location?.latitude ?? null,
          longitude: location?.longitude ?? null
        })
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Something went wrong')
      }

      setRecommendations(data.recommendations || [])

      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          content: data.message ||
            (data.recommendations?.length > 0
              ? `Yumm! I found ${data.recommendations.length} dishes for you. Take a look! 😋`
              : "I couldn't find matching dishes. Want to try different preferences?")
        }
      ])
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        { role: 'assistant', content: `Oops! ${error.message}. Please try again.` }
      ])
    } finally {
      setLoading(false)
    }
  }

  async function refreshCart() {
    const result = await callMCPTool('view_cart')

    if (result.error) throw new Error(result.details?.message || result.error)

    setCart(result)
    return result
  }

  async function handleRefreshCart() {
    if (!mcpConnected || mcpBusy) return

    setMcpBusy(true)
    setMcpMessage('Refreshing your cart...')

    try {
      await refreshCart()
      setMcpMessage('Your cart is up to date.')
    } catch (error) {
      setMcpMessage(`Could not refresh cart: ${error.message}`)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleDisconnect() {
    await disconnectMCP()
    setMcpConnected(false)
    setCart(null)
    setPreview(null)
    setMcpMessage('Disconnected from Twiggy MCP.')
  }

  async function handleAddToCart(dish) {
    if (!mcpConnected || mcpBusy) return

    if (dish.id === undefined || dish.id === null) {
      setMcpMessage('This recommendation does not contain a dish ID.')
      return
    }

    setMcpBusy(true)
    setMcpMessage(`Adding ${dish.dish_name}...`)

    try {
      const result = await callMCPTool('add_to_cart', {
        dish_id: String(dish.id),
        quantity: 1
      })

      if (result.error) {
        throw new Error(result.details?.message || result.error)
      }

      await refreshCart()
      setPreview(null)
      setMcpMessage(`${dish.dish_name} added to your cart.`)
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleQuantityChange(item, change) {
    if (!mcpConnected || mcpBusy) return

    const newQuantity = Number(item.quantity) + change

    if (newQuantity < 0) return

    setMcpBusy(true)
    setMcpMessage(
      newQuantity === 0
        ? `Removing ${item.dish_name}...`
        : `Updating ${item.dish_name}...`
    )

    try {
      const result = await callMCPTool('set_cart_item_quantity', {
        dish_id: String(item.dish_id),
        quantity: newQuantity
      })

      if (result.error) {
        throw new Error(result.error)
      }

      await refreshCart()
      setPreview(null)
      setExtraConfirmed(false)

      setMcpMessage(
        newQuantity === 0
          ? `${item.dish_name} removed from your cart.`
          : `${item.dish_name} quantity updated to ${newQuantity}.`
      )
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handlePreviewOrder() {
    if (!mcpConnected || mcpBusy) return

    setMcpBusy(true)
    setMcpMessage('Preparing your order preview...')

    try {
      const result = await callMCPTool('preview_order')

      if (result.error) throw new Error(result.error)

      setPreview(result)
      setExtraConfirmed(false)
      setMcpMessage('Review every item and the total before confirming.')
    } catch (error) {
      setPreview(null)
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleConfirmOrder() {
    if (!preview?.confirmation_id || !accessToken || mcpBusy) return
    if (preview.total_amount > 2000 && !extraConfirmed) return

    setMcpBusy(true)
    setMcpMessage('Recording your approval and placing the order...')

    try {
      const approvalResponse = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(preview.confirmation_id)}/approve`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`
          },
          body: JSON.stringify({ extra_confirmed: extraConfirmed })
        }
      )

      const approvalData = await approvalResponse.json()

      if (!approvalResponse.ok) {
        throw new Error(approvalData.detail || 'Could not record order approval')
      }

      const order = await callMCPTool('place_order', {
        confirmation_id: preview.confirmation_id
      })

      if (order.error) throw new Error(order.error)

      setPreview(null)
      setExtraConfirmed(false)
      await refreshCart()

      setMcpMessage(
        `Order #${order.order_id} placed successfully. Total: ₹${order.total_amount}.`
      )
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  if (activePage === 'cart') {
    return (
      <CartPage
        cart={cart}
        mcpConnected={mcpConnected}
        mcpBusy={mcpBusy}
        mcpMessage={mcpMessage}
        onRefresh={handleRefreshCart}
        onQuantityChange={handleQuantityChange}
        onPreview={handlePreviewOrder}
        preview={preview}
        extraConfirmed={extraConfirmed}
        onExtraConfirmed={setExtraConfirmed}
        onConfirm={handleConfirmOrder}
        onCancelPreview={() => setPreview(null)}
      />
    )
  }

  if (activePage === 'profile') {
    return null
  }

  return (
    <div className="chat-assistant">
      <div className="chat-header">
        <span className="chat-tag">✨ YOUR PERSONAL FOOD GENIE</span>
        <h1>Your cravings called.<br />We answered. 🍜</h1>
        <p>
          Craving something spicy, cheesy, crispy or comforting?
          Tell me what you're in the mood for!
        </p>
      </div>

      <div className="chat-messages">
        {messages.map((item, index) => (
          <div
            key={index}
            className={item.role === 'user' ? 'user-message' : 'assistant-message'}
          >
            {item.content}
          </div>
        ))}

        {loading && (
          <div className="assistant-message">
            🔎 Finding something delicious for you...
          </div>
        )}
      </div>

      {recommendations.length > 0 && (
        <div className="recommendation-section">
          <h3>Made for your cravings 🤤</h3>

          <div className="dish-grid">
            {recommendations.map((dish) => (
              <div className="dish-card" key={dish.id}>
                <div className="dish-card-icon">🍽️</div>

                <div className="dish-card-content">
                  <h4>{dish.dish_name}</h4>
                  <p className="dish-restaurant">{dish.restaurant_name}</p>

                  <div className="dish-details">
                    <span>⭐ {dish.dish_rating}</span>
                    <span>⏱️ {dish.prep_minutes} min</span>
                  </div>

                  <div className="dish-price">₹{dish.price}</div>

                  <div className="dish-tags">
                    <span>🌶️ Spice {dish.spice_level}/5</span>
                    <span>
                      {dish.veg_type === 'veg' ? '🟢 Veg' : '🍗 Non-veg'}
                    </span>
                  </div>

                  <p className="dish-cuisine">{dish.cuisine}</p>

                  {mcpConnected && (
                    <button
                      className="order-action-button"
                      type="button"
                      disabled={mcpBusy}
                      onClick={() => handleAddToCart(dish)}
                    >
                      Add to cart
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <section className="mcp-order-panel">
        <div className="mcp-panel-heading">
          <div>
            <h3>Order with Twiggy MCP</h3>
            <p>Securely connected through your Twiggy Genie login.</p>
          </div>

          <span className={mcpConnected ? 'mcp-status connected' : 'mcp-status'}>
            {mcpConnected ? 'Connected' : 'Not connected'}
          </span>
        </div>

        {!mcpConnected ? (
          <div className="mcp-cart-actions">
            <button
              type="button"
              onClick={handleRefreshCart}
              disabled={mcpBusy || !mcpConnected}
            >
              Refresh cart
            </button>

            <button
              type="button"
              onClick={handlePreviewOrder}
              disabled={mcpBusy || !mcpConnected || !cart?.item_count}
            >
              Preview order
            </button>

            <button
              type="button"
              className="secondary-action"
              onClick={handleDisconnect}
              disabled={mcpBusy || !mcpConnected}
            >
              Disconnect
            </button>
          </div>
        ) : (
          <div className="mcp-cart-actions">
            <button type="button" onClick={handleRefreshCart} disabled={mcpBusy}>
              {mcpBusy ? 'Refreshing...' : 'Refresh cart'}
            </button>

            <button
              type="button"
              onClick={handlePreviewOrder}
              disabled={mcpBusy || !cart?.item_count}
            >
              Preview order
            </button>

            <button
              type="button"
              className="secondary-action"
              onClick={handleDisconnect}
              disabled={mcpBusy}
            >
              Disconnect
            </button>
          </div>
        )}

        {mcpMessage && <p className="mcp-feedback">{mcpMessage}</p>}

        {mcpConnected && cart && (
          <div className="mcp-cart-summary">
            <h4>Your cart · {cart.item_count || 0} item(s)</h4>

            {cart.items?.length ? (
              cart.items.map((item) => (
                <div className="mcp-cart-row" key={item.dish_id}>
                  <div className="mcp-cart-item-info">
                    <span>{item.dish_name}</span>
                    <small>{item.restaurant_name}</small>
                    <strong>₹{item.subtotal}</strong>
                  </div>

                  <div className="mcp-quantity-controls">
                    <button
                      type="button"
                      onClick={() => handleQuantityChange(item, -1)}
                      disabled={mcpBusy}
                      aria-label={`Decrease ${item.dish_name} quantity`}
                    >
                      −
                    </button>

                    <span>{item.quantity}</span>

                    <button
                      type="button"
                      onClick={() => handleQuantityChange(item, 1)}
                      disabled={mcpBusy}
                      aria-label={`Increase ${item.dish_name} quantity`}
                    >
                      +
                    </button>
                  </div>
                </div>
              ))
            ) : (
              <p>Your cart is empty.</p>
            )}

            <div className="mcp-cart-total">
              <span>Cart total</span>
              <strong>₹{cart.total_amount || 0}</strong>
            </div>
          </div>
        )}

        {preview && (
          <div className="mcp-preview">
            <h4>Review your order</h4>

            {preview.items?.map((item) => (
              <div className="mcp-cart-row" key={item.dish_id}>
                <span>{item.dish_name} × {item.quantity}</span>
                <strong>₹{item.subtotal}</strong>
              </div>
            ))}

            <div className="mcp-cart-total">
              <span>Final total</span>
              <strong>₹{preview.total_amount}</strong>
            </div>

            <p className="mcp-expiry-note">
              This preview expires in five minutes. If the cart changes,
              create a new preview.
            </p>

            {preview.total_amount > 2000 && (
              <label className="mcp-extra-confirm">
                <input
                  type="checkbox"
                  checked={extraConfirmed}
                  onChange={(event) => setExtraConfirmed(event.target.checked)}
                />
                I explicitly approve this order above ₹2,000.
              </label>
            )}

            <button
              type="button"
              className="confirm-order-button"
              onClick={handleConfirmOrder}
              disabled={mcpBusy || (preview.total_amount > 2000 && !extraConfirmed)}
            >
              {mcpBusy ? 'Processing...' : `Confirm order · ₹${preview.total_amount}`}
            </button>

            <button
              type="button"
              className="cancel-preview-button"
              onClick={() => setPreview(null)}
              disabled={mcpBusy}
            >
              Cancel preview
            </button>
          </div>
        )}

        {mcpConnected && <OrderManagement />}
      </section>

      <div className="chat-location">
        <button type="button" onClick={onGetLocation}>
          📍 Use my current location
        </button>
        {location && <span>Location detected!</span>}
      </div>

      <form className="chat-input-area" onSubmit={handleSend}>
        <input
          type="text"
          placeholder="I'm craving something spicy..."
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          disabled={loading}
        />

        <button type="submit" disabled={loading || !message.trim()}>
          {loading ? '...' : '➤'}
        </button>
      </form>

      <div className="quick-suggestions">
        <span>Try asking:</span>

        <button type="button" onClick={() => setMessage("I'm craving biryani")}>
          🍛 Biryani
        </button>

        <button type="button" onClick={() => setMessage('Show me something spicy')}>
          🌶️ Something spicy
        </button>

        <button type="button" onClick={() => setMessage('Food under ₹200')}>
          💰 Under ₹200
        </button>
      </div>
    </div>
  )
}

export default ChatAssistant
