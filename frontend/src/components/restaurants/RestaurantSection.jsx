import { useEffect, useState } from 'react'
import './RestaurantSection.css'

const API_URL = import.meta.env.VITE_API_URL

function RestaurantSection({ restaurants = [], showNearby }) {
  const [selectedRestaurant, setSelectedRestaurant] = useState(null)
  const [menu, setMenu] = useState([])
  const [menuLoading, setMenuLoading] = useState(false)
  const [menuError, setMenuError] = useState('')

  useEffect(() => {
    if (!selectedRestaurant) return undefined
    function handleKeyDown(event) {
      if (event.key === 'Escape') setSelectedRestaurant(null)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [selectedRestaurant])

  async function openRestaurant(restaurant) {
    setSelectedRestaurant(restaurant)
    setMenu([])
    setMenuError('')
    setMenuLoading(true)
    try {
      const response = await fetch(`${API_URL}/restaurants/${encodeURIComponent(restaurant.id)}/menu`)
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Could not load this restaurant menu.')
      setMenu(Array.isArray(data.menu) ? data.menu : [])
    } catch (error) {
      setMenuError(error.message)
    } finally {
      setMenuLoading(false)
    }
  }

  return (
    <section className="restaurant-section">
      <h2>Explore Restaurants</h2>
      <div className="restaurant-grid">
        {restaurants.map((restaurant) => (
          <button
            className="restaurant-card"
            key={restaurant.id}
            type="button"
            onClick={() => openRestaurant(restaurant)}
            aria-label={`View menu for ${restaurant.name}`}
          >
            <span className="restaurant-thumbnail" aria-hidden="true">
              {restaurant.image_url
                ? <img src={restaurant.image_url} alt="" loading="lazy" />
                : (/biryani/i.test(restaurant.cuisine || '') ? '🍛' : /south indian/i.test(restaurant.cuisine || '') ? '🥘' : /chinese/i.test(restaurant.cuisine || '') ? '🥡' : /dessert|sweet/i.test(restaurant.cuisine || '') ? '🍰' : '🍽️')}
            </span>
            <span className="restaurant-info">
              <strong className="restaurant-name">{restaurant.name}</strong>
              <span className="restaurant-meta">{restaurant.cuisine} · {restaurant.city}</span>
              {showNearby && restaurant.distance_km != null && (
                <span className="restaurant-distance">📍 {restaurant.distance_km} km away</span>
              )}
              <span className="restaurant-details">
                <span>★ {restaurant.rating}</span>
                <span className={restaurant.is_open ? 'open' : 'closed'}>
                  {restaurant.is_open ? 'Open' : 'Closed'}
                </span>
              </span>
              <span className="restaurant-card-hint">View menu →</span>
            </span>
          </button>
        ))}
      </div>

      {selectedRestaurant && (
        <div className="restaurant-menu-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSelectedRestaurant(null)
        }}>
          <section className="restaurant-menu-dialog" role="dialog" aria-modal="true" aria-labelledby="restaurant-menu-title">
            <div className="restaurant-menu-header">
              <div>
                <h3 id="restaurant-menu-title">{selectedRestaurant.name}</h3>
                <p>{selectedRestaurant.cuisine} · {selectedRestaurant.city}</p>
              </div>
              <button type="button" className="restaurant-menu-close" onClick={() => setSelectedRestaurant(null)} aria-label="Close menu">×</button>
            </div>
            {menuLoading && <p className="restaurant-menu-state">Loading menu…</p>}
            {menuError && (
              <div className="restaurant-menu-state restaurant-menu-error">
                <p>{menuError}</p>
                <button type="button" onClick={() => openRestaurant(selectedRestaurant)}>Try again</button>
              </div>
            )}
            {!menuLoading && !menuError && menu.length === 0 && (
              <p className="restaurant-menu-state">No menu items are listed for this restaurant yet.</p>
            )}
            {!menuLoading && !menuError && menu.length > 0 && (
              <div className="restaurant-menu-list">
                {menu.map((dish) => (
                  <article className="restaurant-menu-item" key={dish.id}>
                    <div>
                      <h4>{dish.name}</h4>
                      <p>{dish.veg_type || 'Menu item'}{dish.jain_friendly ? ' · Jain-friendly' : ''}</p>
                    </div>
                    <strong>₹{Number(dish.price).toFixed(0)}</strong>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </section>
  )
}

export default RestaurantSection
