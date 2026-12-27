import './Navbar.css'

function Navbar({ onLogout, onNavigate }) {
  return (
    <nav className="navbar">
      <button
        className="navbar-logo"
        onClick={() => onNavigate('home')}
      >
        🌿 Twiggy Genie
      </button>

      <div className="nav-links">
        <button onClick={() => onNavigate('home')}>
          Explore
        </button>

        <button
          className="logout-button"
          onClick={onLogout}
        >
          Sign out
        </button>
      </div>
    </nav>
  )
}

export default Navbar