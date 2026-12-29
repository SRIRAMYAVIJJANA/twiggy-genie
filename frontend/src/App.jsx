
import { useState, useEffect } from 'react'
import './App.css'

import AuthPage from './pages/AuthPage'
import Navbar from './components/layout/Navbar'
import BottomNav from './components/layout/BottomNav'
import SearchBar from './components/search/SearchBar'
import CategoryFilter from './components/categories/CategoryFilter'
import RestaurantSection from './components/restaurants/RestaurantSection'
import ChatAssistant from './components/assistant/ChatAssistant'
import ProfilePage from './pages/ProfilePage'
import Footer from './components/layout/Footer'

const API_URL = import.meta.env.VITE_API_URL

function App() {
  const [auth, setAuth] = useState(() => {
    try {
      const savedAuth = localStorage.getItem('twiggy_auth')
      return savedAuth ? JSON.parse(savedAuth) : null
    } catch {
      localStorage.removeItem('twiggy_auth')
      return null
    }
  })

  const [profileCompleted, setProfileCompleted] = useState(null)
  const [profileLoading, setProfileLoading] = useState(false)
  const [profileCheckError, setProfileCheckError] = useState('')
  const [profileData, setProfileData] = useState(null)

  const [activePage, setActivePage] = useState('home')

  const [query, setQuery] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('All')

  const [restaurants, setRestaurants] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [location, setLocation] = useState(null)
  const [useGpsLocation, setUseGpsLocation] = useState(false)
  const [selectedCity, setSelectedCity] = useState('')
  const [cityLoading, setCityLoading] = useState(false)
  const [nearbyRestaurants, setNearbyRestaurants] = useState([])
  const [nearbyLoading, setNearbyLoading] = useState(false)
  const [nearbyError, setNearbyError] = useState('')
  const [showNearby, setShowNearby] = useState(false)

  function handleAuthenticated(data) {
    localStorage.setItem('twiggy_auth', JSON.stringify(data))
    setAuth(data)
  }

  // Fetch all restaurants
  useEffect(() => {
    async function fetchRestaurants() {
      try {
        const response = await fetch(`${API_URL}/restaurants`)

        if (!response.ok) {
          throw new Error('Failed to fetch restaurants')
        }

        const data = await response.json()
        setRestaurants(data.restaurants)
      } catch (error) {
        setError(error.message)
      } finally {
        setLoading(false)
      }
    }

    fetchRestaurants()
  }, [])

  // Keep short-lived access tokens fresh using the rotating refresh token.
  useEffect(() => {
    if (!auth?.refresh_token) return

    let active = true

    async function refreshSession() {
      try {
        const response = await fetch(`${API_URL}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: auth.refresh_token })
        })

        const data = await response.json()
        if (!response.ok) {
          throw new Error(data.detail || 'Your session has expired. Please log in again.')
        }

        if (!active) return

        const updatedAuth = { ...auth, ...data }
        localStorage.setItem('twiggy_auth', JSON.stringify(updatedAuth))
        setAuth(updatedAuth)
      } catch (error) {
        if (active) {
          setProfileCheckError(error.message)
        }
      }
    }

    // Access tokens last one hour. Rotate them before they expire.
    const timer = window.setInterval(refreshSession, 45 * 60 * 1000)

    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [auth])

  // Check whether the user's profile is completed. If the saved access token
  // has expired, rotate it and retry once before showing an error.
  useEffect(() => {
    if (!auth?.access_token) return

    let active = true

    async function fetchProfile(accessToken) {
      return fetch(`${API_URL}/api/profile`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      })
    }

    async function checkProfile() {
      setProfileLoading(true)
      setProfileCheckError('')

      try {
        let accessToken = auth.access_token
        let response = await fetchProfile(accessToken)

        if (response.status === 401 && auth.refresh_token) {
          const refreshResponse = await fetch(`${API_URL}/api/auth/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: auth.refresh_token })
          })
          const refreshed = await refreshResponse.json()

          if (!refreshResponse.ok) {
            throw new Error(refreshed.detail || 'Your session has expired. Please log in again.')
          }

          const updatedAuth = { ...auth, ...refreshed }
          accessToken = refreshed.access_token
          localStorage.setItem('twiggy_auth', JSON.stringify(updatedAuth))
          if (active) setAuth(updatedAuth)

          response = await fetchProfile(accessToken)
        }

        const data = await response.json()

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to check profile')
        }

        if (active) {
          setProfileCompleted(data.profile_completed)
          setProfileData(data.profile || null)
          setProfileCheckError('')
        }
      } catch (error) {
        if (active) {
          setProfileCheckError(error.message)
        }
      } finally {
        if (active) setProfileLoading(false)
      }
    }

    checkProfile()

    return () => {
      active = false
    }
  }, [auth])
  // Get current location
  function getUserLocation() {
    setUseGpsLocation(true)
    setSelectedCity('')
    setNearbyError('')

    if (!navigator.geolocation) {
      setNearbyLoading(false)
      setNearbyError('Location access is not supported by this browser.')
      return
    }

    setNearbyLoading(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const latitude = position.coords.latitude
        const longitude = position.coords.longitude

        setLocation({ latitude, longitude })
        fetchNearbyRestaurants(latitude, longitude)
      },
      (error) => {
        const message = error.code === error.PERMISSION_DENIED
          ? 'Location permission was denied. Allow location access in your browser settings and try again.'
          : error.code === error.POSITION_UNAVAILABLE
            ? 'Your current location is unavailable. Please try again.'
            : 'Location request timed out. Please try again.'
        setNearbyLoading(false)
        setNearbyError(message)
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
    )
  }

  function handleNearbyClick() {
    setUseGpsLocation(true)
    setShowNearby(true)
    setNearbyError('')

    if (location) {
      fetchNearbyRestaurants(location.latitude, location.longitude)
    } else {
      getUserLocation()
    }
  }

  async function handleCityChange(city) {
    setSelectedCity(city)
    setShowNearby(false)
    setUseGpsLocation(false)
    setLocation(null)
    setNearbyError('')
    setNearbyRestaurants([])
    setCityLoading(true)

    try {
      const url = city
        ? `${API_URL}/restaurants?city=${encodeURIComponent(city)}`
        : `${API_URL}/restaurants`
      const response = await fetch(url)
      if (!response.ok) throw new Error('Failed to load restaurants for this city')
      const data = await response.json()
      setRestaurants(data.restaurants || [])
      setQuery('')
      setSelectedCategory('All')
      setError('')
    } catch (fetchError) {
      setError(fetchError.message)
    } finally {
      setCityLoading(false)
    }
  }

  // Fetch restaurants near the user
  async function fetchNearbyRestaurants(latitude, longitude) {
    setNearbyLoading(true)
    setNearbyError('')

    try {
      const response = await fetch(
        `${API_URL}/restaurants/nearby?latitude=${latitude}&longitude=${longitude}&radius=10`
      )

      if (!response.ok) {
        throw new Error('Failed to fetch nearby restaurants')
      }

      const data = await response.json()
      setNearbyRestaurants(data.restaurants)
    } catch (error) {
      setNearbyError(error.message)
    } finally {
      setNearbyLoading(false)
    }
  }

  // Search and category filtering
  const filteredRestaurants = restaurants.filter((restaurant) => {
    const matchesSearch =
      restaurant.name.toLowerCase().includes(query.toLowerCase()) ||
      restaurant.cuisine.toLowerCase().includes(query.toLowerCase()) ||
      restaurant.city.toLowerCase().includes(query.toLowerCase())

    const matchesCategory =
      selectedCategory === 'All' ||
      restaurant.cuisine === selectedCategory

    return matchesSearch && matchesCategory
  })

  // Logout
  async function handleLogout() {
    try {
      await fetch(`${API_URL}/api/auth/logout`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${auth.access_token}`
        },
        body: JSON.stringify({
          refresh_token: auth.refresh_token || 'unused'
        })
      })
    } catch (error) {
      console.error('Logout request failed:', error)
    } finally {
      // A signed-out browser must not restore any user's previous chat on
      // the next login, including when another account uses this device.
      Object.keys(localStorage)
        .filter((key) => key.startsWith('twiggy_conversation_'))
        .forEach((key) => localStorage.removeItem(key))

      localStorage.removeItem('twiggy_auth')
      setAuth(null)
      setProfileCompleted(null)
      setProfileData(null)
      setActivePage('home')
    }
  }

  // Navigate between pages
  function handleNavigation(page) {
    setActivePage(page)

    if (page === 'search') {
      setTimeout(() => {
        document.getElementById('search-section')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        })
      }, 50)
    }

    if (page === 'home') {
      window.scrollTo({
        top: 0,
        behavior: 'smooth'
      })
    }
  }

  // Authentication screen
  if (!auth) {
    return <AuthPage onAuthenticated={handleAuthenticated} />
  }

  // Profile loading screen
  if (profileLoading) {
    return <p>Checking your profile...</p>
  }

  // Profile check error
  if (profileCheckError) {
    return <p>Profile check failed: {profileCheckError}</p>
  }

  // First-time profile setup
  if (profileCompleted === false) {
    return (
      <ProfilePage
        accessToken={auth.access_token}
        onProfileSaved={(profile) => {
          setProfileData(profile)
          setProfileCompleted(true)
        }}
      />
    )
  }

  return (
    <div className="app">

      {/* Top navigation */}
      <Navbar
        onLogout={handleLogout}
        onNavigate={handleNavigation}
      />

      {/* Keep the assistant mounted while switching between pages. */}
      <div className={activePage === 'search' || activePage === 'profile' ? 'chat-assistant-slot is-hidden' : 'chat-assistant-slot'}>
        <ChatAssistant
          location={useGpsLocation ? location : null}
          city={selectedCity || null}
          onGetLocation={getUserLocation}
          accessToken={auth.access_token}
          userId={auth.user_id}
          profile={profileData}
          activePage={activePage}
        />
      </div>

      {/* Profile page */}
      {activePage === 'profile' && (
        <ProfilePage
          accessToken={auth.access_token}
          userId={auth.user_id}
          initialProfile={profileData}
          onProfileSaved={(profile) => {
            setProfileData(profile)
            setActivePage('home')
          }}
        />
      )}

      {/* Home discovery page */}
      {activePage === 'home' && (
        <main className="page-container home-page">
          <section className="home-hero">
            <div className="home-hero-copy">
              <span className="home-eyebrow">YOUR EVERYDAY FOOD COMPANION</span>
              <h1>A little joy in every bite.</h1>
              <p>Find the food you love, discover a new favourite, and let Twiggy help with the rest.</p>
              <button type="button" className="home-hero-button" onClick={() => handleNavigation('search')}>
                Explore restaurants <span aria-hidden="true">→</span>
              </button>
            </div>
            <div className="home-hero-art" aria-hidden="true">
              <span className="hero-orbit hero-orbit-one" />
              <span className="hero-orbit hero-orbit-two" />
              <span className="hero-food-emoji">🥗</span>
              <span className="hero-floating-food hero-food-one">🍜</span>
              <span className="hero-floating-food hero-food-two">🥑</span>
              <span className="hero-floating-food hero-food-three">🍓</span>
            </div>
          </section>

          <section className="home-categories" aria-label="Browse food categories">
            <CategoryFilter
              selectedCategory={selectedCategory}
              onSelectCategory={setSelectedCategory}
            />
          </section>

          <section className="home-featured">
            <div className="home-section-heading">
              <div>
                <span className="section-kicker">A GOOD PLACE TO START</span>
                <h2>Restaurants worth a look</h2>
                <p>A few delicious places to get you going.</p>
              </div>
              <button type="button" className="see-all-button" onClick={() => handleNavigation('search')}>
                See all <span aria-hidden="true">→</span>
              </button>
            </div>

            {(loading || cityLoading) && <p className="page-status">Loading restaurants...</p>}
            {error && <p className="page-status page-error">{error}</p>}
            {showNearby && nearbyLoading && <p className="page-status">Finding restaurants near you...</p>}
            {showNearby && nearbyError && <p className="page-status page-error">{nearbyError}</p>}
            {!loading && !cityLoading && !error && !nearbyLoading && (
              <RestaurantSection
                restaurants={(showNearby && nearbyRestaurants.length > 0 ? nearbyRestaurants : filteredRestaurants).slice(0, 6)}
                showNearby={showNearby}
              />
            )}
          </section>
        </main>
      )}

      {/* Search and full restaurant catalogue */}
      {activePage === 'search' && (
        <main className="page-container search-page">
          <div id="search-section">
            <SearchBar
              query={query}
              onSearch={setQuery}
            />
          </div>

          <div className="location-controls">
            <label className="city-selector-label" htmlFor="restaurant-city-select">
              <span>Browse by city</span>
              <select
                id="restaurant-city-select"
                value={selectedCity}
                onChange={(event) => handleCityChange(event.target.value)}
                disabled={cityLoading}
              >
                <option value="">All supported cities</option>
                {['Bengaluru', 'Chennai', 'Delhi', 'Hyderabad', 'Mumbai', 'Pune'].map((city) => (
                  <option key={city} value={city}>{city}</option>
                ))}
              </select>
            </label>

            <div className="restaurant-view-buttons" aria-label="Restaurant location filter">
              <button
                type="button"
                className={showNearby ? 'view-button active' : 'view-button'}
                onClick={handleNearbyClick}
                disabled={nearbyLoading}
              >
                {nearbyLoading ? 'Finding nearby...' : 'Nearby restaurants'}
              </button>
              <button
                type="button"
                className={!showNearby ? 'view-button active' : 'view-button'}
                onClick={() => handleCityChange('')}
              >
                All restaurants
              </button>
            </div>
          </div>

          <CategoryFilter
            selectedCategory={selectedCategory}
            onSelectCategory={setSelectedCategory}
          />

          {(loading || cityLoading) && <p className="page-status">Loading restaurants...</p>}
          {error && <p className="page-status page-error">{error}</p>}
          {nearbyLoading && showNearby && <p className="page-status">Finding restaurants near you...</p>}
          {nearbyError && showNearby && <p className="page-status page-error">{nearbyError}</p>}

          {!loading && !cityLoading && !error && !nearbyLoading && showNearby && nearbyRestaurants.length === 0 && !nearbyError && (
            <div className="nearby-empty-state">
              <strong>No nearby restaurants found.</strong>
              <p>Showing the available city catalogue instead, so you can keep exploring.</p>
            </div>
          )}

          {!loading && !cityLoading && !error && !nearbyLoading && (
            <RestaurantSection
              restaurants={showNearby && nearbyRestaurants.length > 0 ? nearbyRestaurants : filteredRestaurants}
              showNearby={showNearby && nearbyRestaurants.length > 0}
            />
          )}
        </main>
      )}

      {/* Keep the footer out of focused account and checkout screens. */}
      {activePage !== 'cart' && activePage !== 'profile' && <Footer />}

      {/* Fixed bottom navigation */}
      <BottomNav
        activePage={activePage}
        onNavigate={handleNavigation}
      />

    </div>
  )
}

export default App

