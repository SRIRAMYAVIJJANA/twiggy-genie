
import './CategoryFilter.css'

const categories = [
  'All',
  'South Indian',
  'North Indian',
  'Biryani',
  'Chinese',
  'Seafood',
  'Desserts',
  'Healthy',
  'Street Food'
]

function CategoryFilter({ selectedCategory, onSelectCategory }) {
  return (
    <section className="category-section">
      <h2>Explore Categories</h2>

      <div className="category-list">
        {categories.map((category) => (
          <button
            key={category}
            className={
              selectedCategory === category
                ? 'category-button active'
                : 'category-button'
            }
            onClick={() => onSelectCategory(category)}
          >
            {category}
          </button>
        ))}
      </div>
    </section>
  )
}

export default CategoryFilter
