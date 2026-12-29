
import { useState } from 'react'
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
  initialProfile = null,
  onProfileSaved,
  onLogout
}) {
  const [diet, setDiet] = useState(initialProfile?.diet || 'veg')
  const [allergens, setAllergens] = useState(initialProfile?.allergens || [])
  const [city, setCity] = useState(initialProfile?.city || '')
  const [budget, setBudget] = useState(String(initialProfile?.budget ?? 0))
  const [address, setAddress] = useState(initialProfile?.address || '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [confirmLogout, setConfirmLogout] = useState(false)

  function toggleAllergen(value) {
    setAllergens((current) =>
      current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value]
    )
  }

  async function handleSubmit(event) {
    event.preventDefault()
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

      onProfileSaved?.({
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

  return (
    <div className="profile-page">
      <form className="profile-card" onSubmit={handleSubmit}>
        <h1>{initialProfile ? 'Your Profile 👤' : "Let's personalize Twiggy Genie 🍜"}</h1>
        <p>
          {initialProfile
            ? 'Manage your food preferences and delivery details.'
            : 'Tell us a little about your food preferences.'}
        </p>

        <label htmlFor="profile-diet">Food preference</label>
        <select
          id="profile-diet"
          value={diet}
          onChange={(event) => setDiet(event.target.value)}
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
          Select ingredients you are allergic to. These are treated as hard restrictions.
        </p>

        <div className="allergen-options">
          {allergenOptions.map((item) => (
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

        <label htmlFor="profile-city">City</label>
        <input
          id="profile-city"
          value={city}
          onChange={(event) => setCity(event.target.value)}
          placeholder="Enter your city"
          required
        />

        <label htmlFor="profile-budget">Default budget (₹)</label>
        <input
          id="profile-budget"
          type="number"
          min="0"
          value={budget}
          onChange={(event) => setBudget(event.target.value)}
          required
        />
        <small>Enter 0 if you don't want a default budget.</small>

        <label htmlFor="profile-address">Delivery address (optional)</label>
        <textarea
          id="profile-address"
          value={address}
          onChange={(event) => setAddress(event.target.value)}
          placeholder="Enter your delivery address"
        />

        {error && <p className="profile-error">{error}</p>}

        <button type="submit" disabled={loading}>
          {loading
            ? 'Saving...'
            : initialProfile
              ? 'Save changes'
              : 'Save and continue'}
        </button>
      </form>

      {initialProfile && (
        <section className="profile-signout-section">
          <h2>Account</h2>
          <p>Sign out of your Twiggy Genie account on this device.</p>

          {!confirmLogout ? (
            <button
              type="button"
              className="profile-signout-button"
              onClick={() => setConfirmLogout(true)}
            >
              Sign Out
            </button>
          ) : (
            <div className="profile-logout-confirm" role="alertdialog" aria-modal="true">
              <strong>Are you sure you want to sign out?</strong>
              <p>You can sign in again whenever you want.</p>
              <div className="profile-logout-actions">
                <button
                  type="button"
                  className="profile-logout-cancel"
                  onClick={() => setConfirmLogout(false)}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="profile-logout-confirm-button"
                  onClick={() => onLogout?.()}
                >
                  Sign Out
                </button>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

export default ProfilePage
