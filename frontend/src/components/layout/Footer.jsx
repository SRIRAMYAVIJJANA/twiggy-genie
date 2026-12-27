import './Footer.css'

function Footer() {
  return (
    <footer className="footer">
      <div className="footer-content">
        <div className="footer-brand">
          <h2>🍃 Twiggy Genie</h2>
          <p>Your cravings, our little magic.</p>
        </div>

        <div className="footer-links">
          <h3>Explore</h3>
          <p>Discover delicious food</p>
          <p>Find your favourites</p>
        </div>

        <div className="footer-links">
          <h3>Account</h3>
          <p>Manage your profile</p>
          <p>Track your orders</p>
        </div>

        <div className="footer-links">
          <h3>Support</h3>
          <p>Help & Support</p>
          <p>Contact Us</p>
        </div>
      </div>

      <div className="footer-bottom">
        © {new Date().getFullYear()} Twiggy Genie. All rights reserved.
      </div>
    </footer>
  )
}

export default Footer