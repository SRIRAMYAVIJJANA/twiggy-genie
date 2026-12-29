import './Navbar.css'

function Navbar({ onOpenHistory, onNavigate }) {
  return (
    <nav className="navbar">
      <button
        type="button"
        className="navbar-logo"
        onClick={onOpenHistory}
        aria-label="Open chat history"
      >
        🌿 Twiggy Genie
      </button>

      <div className="nav-links">
        <button type="button" className="search-nav-button" onClick={() => onNavigate('search')} aria-label="Open search">
          🔍 Search
        </button>
        <button type="button" className="cart-nav-button" onClick={() => onNavigate('cart')} aria-label="Open cart">
          🛒 Cart
        </button>
      </div>
    </nav>
  )
}

export default Navbar
