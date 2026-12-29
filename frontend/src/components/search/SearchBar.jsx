
import './SearchBar.css'

function SearchBar({ query, onSearch }) {
  return (
    <section className="search-section">
      <h1>Find your next favourite.</h1>
      <p>Search restaurants, dishes and cuisines.</p>

      <div className="search-bar">
        <span className="search-icon">⌕</span>

        <input
          type="text"
          placeholder="Search dishes, cuisines, restaurants..."
          value={query}
          onChange={(event) => onSearch(event.target.value)}
        />
      </div>
    </section>
  )
}

export default SearchBar
