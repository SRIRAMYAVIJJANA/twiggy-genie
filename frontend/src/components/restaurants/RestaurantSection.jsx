
import './RestaurantSection.css'

function RestaurantSection({ restaurants,showNearby }) {
  return (
    <section className="restaurant-section">
      <h2>Explore Restaurants</h2>

      <div className="restaurant-grid">
        {restaurants.map((restaurant) => (
          <div className="restaurant-card" key={restaurant.id}>
            <div className="restaurant-info">
              <h3>{restaurant.name}</h3>
              <p>{restaurant.cuisine}</p>
              <p>📍 {restaurant.city}</p>
              {showNearby && (
  <p>📍 {restaurant.distance_km} km away</p>
)}

              <div className="restaurant-details">
                <span>⭐ {restaurant.rating}</span>

                <span className={restaurant.is_open ? 'open' : 'closed'}>
                  {restaurant.is_open ? 'Open' : 'Closed'}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}

export default RestaurantSection
