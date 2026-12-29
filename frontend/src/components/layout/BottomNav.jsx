
import './BottomNav.css'

function BottomNav({ activePage, onNavigate }) {
  const items = [
    { id: 'home', icon: '⌂', label: 'Home' },
    { id: 'search', icon: '⌕', label: 'Search' },
    { id: 'orders', icon: '📦', label: 'My Orders' },
    { id: 'profile', icon: '👤', label: 'Profile' }
  ]

  return (
    <nav className="bottom-nav" aria-label="Main navigation">
      {items.map((item) => (
        <button
          type="button"
          key={item.id}
          className={
            activePage === item.id
              ? 'bottom-nav-item active'
              : 'bottom-nav-item'
          }
          onClick={() => onNavigate(item.id)}
          aria-current={activePage === item.id ? 'page' : undefined}
        >
          <span className="bottom-nav-icon">{item.icon}</span>
          <span>{item.label}</span>
        </button>
      ))}
    </nav>
  )
}

export default BottomNav
