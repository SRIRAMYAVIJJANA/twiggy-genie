import './CartPage.css'

function CartPage({
  cart,
  mcpConnected,
  mcpBusy,
  onQuantityChange,
  onPreview,
  preview,
  extraConfirmed,
  onExtraConfirmed,
  onConfirm,
  onCancelPreview,
  onConnect,
  canConnect
}) {
  if (!mcpConnected) {
    return (
      <section className="cart-page">
        <h1>Your Cart 🛒</h1>
        <p>
          {canConnect
            ? 'Your cart is not connected yet. Reconnect to view and manage your items.'
            : 'Please sign in to connect your cart.'}
        </p>
        {canConnect && (
          <button
            type="button"
            className="cart-checkout-button"
            onClick={onConnect}
            disabled={mcpBusy}
          >
            {mcpBusy ? 'Connecting...' : 'Connect to your cart'}
          </button>
        )}
      </section>
    )
  }

  return (
    <section className="cart-page">
      <div className="cart-heading">
        <div>
          <h1>Your Cart 🛒</h1>
          <p>Everything you're craving, in one place.</p>
        </div>

      </div>


      {!cart?.items?.length ? (
        <div className="empty-cart">
          <span>🍽️</span>
          <h2>Your cart is empty</h2>
          <p>Ask Twiggy Genie to find something delicious!</p>
        </div>
      ) : (
        <>
          <div className="cart-items">
            {cart.items.map((item) => (
              <div className="cart-item" key={item.dish_id}>
                <div className="cart-item-info">
                  <h3>{item.dish_name}</h3>
                  <p>{item.restaurant_name}</p>
                  <strong>₹{item.subtotal}</strong>
                </div>

                <div className="cart-quantity">
                  <button
                    onClick={() => onQuantityChange(item, -1)}
                    disabled={mcpBusy}
                  >
                    −
                  </button>

                  <span>{item.quantity}</span>

                  <button
                    onClick={() => onQuantityChange(item, 1)}
                    disabled={mcpBusy}
                  >
                    +
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="cart-total">
            <span>Total ({cart.item_count} {Number(cart.item_count) === 1 ? 'item' : 'items'})</span>
            <strong>₹{cart.total_amount || 0}</strong>
          </div>

          <button
            className="cart-checkout-button"
            onClick={onPreview}
            disabled={mcpBusy || !cart.item_count}
          >
            {mcpBusy ? 'Please wait...' : `Proceed to checkout · ₹${cart.total_amount || 0}`}
          </button>
        </>
      )}

      {preview && (
        <div className="cart-preview">
          <h2>Review your order</h2>

          {preview.items?.map((item) => (
            <div className="cart-preview-row" key={item.dish_id}>
              <span>{item.dish_name} × {item.quantity}</span>
              <strong>₹{item.subtotal}</strong>
            </div>
          ))}

          <div className="cart-total">
            <span>Final total</span>
            <strong>₹{preview.total_amount}</strong>
          </div>

          {preview.total_amount > 2000 && (
            <label className="cart-extra-confirm">
              <input
                type="checkbox"
                checked={extraConfirmed}
                onChange={(event) =>
                  onExtraConfirmed(event.target.checked)
                }
              />
              I explicitly approve this order above ₹2,000.
            </label>
          )}

          <button
            className="cart-checkout-button"
            onClick={onConfirm}
            disabled={
              mcpBusy ||
              (preview.total_amount > 2000 && !extraConfirmed)
            }
          >
            {mcpBusy
              ? 'Processing...'
              : `Confirm order · ₹${preview.total_amount}`}
          </button>

          <button
            className="cart-cancel-button"
            onClick={onCancelPreview}
            disabled={mcpBusy}
          >
            Cancel preview
          </button>
        </div>
      )}
    </section>
  )
}

export default CartPage