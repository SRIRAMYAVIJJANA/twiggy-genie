import './BottomNav.css'

function BottomNav({ activePage, onNavigate }) {
  const items = [
    { id: 'home', icon: '⌂', label: 'Home' },
    { id: 'search', icon: '⌕', label: 'Search' },
    { id: 'cart', icon: '🛒', label: 'Cart' },
    { id: 'profile', icon: '👤', label: 'Profile' }
  ]

  return (
    <nav className="bottom-nav">
      {items.map((item) => (
        <button
          key={item.id}
          className={activePage === item.id ? 'bottom-nav-item active' : 'bottom-nav-item'}
          onClick={() => onNavigate(item.id)}
        >
          <span className="bottom-nav-icon">{item.icon}</span>
          <span>{item.label}</span>
        </button>
      ))}
    </nav>
  )
}

export default BottomNav