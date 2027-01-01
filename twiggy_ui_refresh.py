from pathlib import Path
import subprocess
import sys

ROOT = Path.cwd()
APP = ROOT / "frontend" / "src" / "App.jsx"
CSS = ROOT / "frontend" / "src" / "App.css"

EXPECTED_BRANCH = "feat/mcp-tool-calling-agent"
EXPECTED_HEAD = "62fa802"

START = "      {/* Existing assistant and MCP cart */}"
END = "      {/* Fixed bottom navigation */}"

def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True
    ).strip()

def stop(message):
    print(f"\nSTOPPED: {message}")
    sys.exit(1)

if not APP.exists() or not CSS.exists():
    stop("Run this script from the Twiggy Genie repository root.")

branch = git("branch", "--show-current")
head = git("rev-parse", "--short", "HEAD")

if branch != EXPECTED_BRANCH:
    stop(f"Expected branch {EXPECTED_BRANCH}, found {branch}.")

if not head.startswith(EXPECTED_HEAD):
    stop(f"Expected HEAD beginning {EXPECTED_HEAD}, found {head}.")

status = git("status", "--short")
allowed = {
    "?? backend/agent/mcp_agent.py",
    "?? backend/agent/mcp_client.py",
}
unexpected = [line for line in status.splitlines() if line not in allowed]

if unexpected:
    stop("Unexpected working-tree changes detected:\n" + "\n".join(unexpected))

app = APP.read_text(encoding="utf-8")
css = CSS.read_text(encoding="utf-8")

if app.count(START) != 1 or app.count(END) != 1:
    stop("The expected App.jsx section markers were not found exactly once.")

start = app.index(START)
end = app.index(END)

if end <= start:
    stop("The App.jsx section markers are in an unexpected order.")

replacement = '''      {/* Assistant stays mounted so conversation state is preserved */}
      <div className={`assistant-home-shell ${activePage === 'search' || activePage === 'profile' ? 'assistant-hidden' : ''}`}>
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
        <main className="page-container home-discovery">
          <section className="home-intro">
            <p className="eyebrow">YOUR FOOD, YOUR MOOD</p>
            <h1>What are you craving today?</h1>
            <p>Chat with Twiggy or explore restaurants picked from our catalogue.</p>
            <button
              className="explore-search-button"
              onClick={() => handleNavigation('search')}
            >
              Explore restaurants
            </button>
          </section>

          <section className="home-category-section">
            <div className="home-section-heading">
              <h2>Explore by category</h2>
            </div>
            <CategoryFilter
              selectedCategory={selectedCategory}
              onSelectCategory={setSelectedCategory}
            />
          </section>

          <section className="home-restaurant-section">
            <div className="home-section-heading">
              <div>
                <h2>Restaurants to explore</h2>
                <p>Discover what's available in the catalogue.</p>
              </div>
              <button
                className="see-all-button"
                onClick={() => handleNavigation('search')}
              >
                See all
              </button>
            </div>

            {(loading || cityLoading) && <p>Loading restaurants...</p>}
            {error && <p>{error}</p>}

            {!loading && !cityLoading && !error && (
              <RestaurantSection
                restaurants={
                  showNearby
                    ? nearbyRestaurants.slice(0, 6)
                    : filteredRestaurants.slice(0, 6)
                }
                showNearby={showNearby}
              />
            )}
          </section>
        </main>
      )}

      {/* Search page: search bar is deliberately first */}
      {activePage === 'search' && (
        <main className="page-container search-page">
          <section className="search-page-heading">
            <p className="eyebrow">FIND YOUR NEXT FAVOURITE</p>
            <h1>Explore restaurants</h1>
            <p>Search by restaurant, cuisine, or city.</p>
          </section>

          <div id="search-section" className="search-page-bar">
            <SearchBar query={query} onSearch={setQuery} />
          </div>

          <div className="location-controls">
            <label className="city-selector-label" htmlFor="restaurant-city-select">
              Browse city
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

            <div className="restaurant-view-buttons">
              <button
                className={showNearby ? 'view-button active' : 'view-button'}
                onClick={handleNearbyClick}
              >
                Nearby restaurants
              </button>
              <button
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

          {(loading || cityLoading) && <p>Loading restaurants...</p>}
          {error && <p>{error}</p>}
          {nearbyLoading && showNearby && <p>Finding nearby restaurants...</p>}
          {nearbyError && showNearby && <p>{nearbyError}</p>}

          {!loading && !cityLoading && !error && !nearbyLoading && (
            <RestaurantSection
              restaurants={showNearby ? nearbyRestaurants : filteredRestaurants}
              showNearby={showNearby}
            />
          )}
        </main>
      )}

      {activePage !== 'cart' && activePage !== 'profile' && <Footer />}

'''

new_app = app[:start] + replacement + app[end:]

css_addition = '''

/* Twiggy UI refresh */
.assistant-hidden {
  display: none;
}

.home-discovery,
.search-page {
  width: 100%;
}

.home-intro {
  max-width: 900px;
  margin: 24px auto 42px;
  padding: 42px 36px;
  border-radius: 24px;
  background: var(--surface, #fff);
  text-align: center;
}

.home-intro h1,
.search-page-heading h1 {
  margin: 8px 0 12px;
  color: var(--text);
  font-size: clamp(28px, 4vw, 42px);
  line-height: 1.15;
}

.home-intro p,
.search-page-heading p {
  color: var(--muted, #737373);
}

.eyebrow {
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 1.5px;
  color: var(--primary);
}

.explore-search-button,
.see-all-button {
  border: 0;
  border-radius: 24px;
  padding: 12px 22px;
  background: var(--primary);
  color: white;
  font-weight: 700;
  cursor: pointer;
}

.home-section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin: 28px 0 18px;
}

.home-section-heading h2 {
  margin: 0;
  color: var(--text);
  font-size: 23px;
}

.home-section-heading p {
  margin: 6px 0 0;
  color: var(--muted, #737373);
}

.search-page-heading {
  margin: 18px 0 24px;
}

.search-page-bar {
  margin: 0 0 22px;
  scroll-margin-top: 90px;
}

@media (max-width: 600px) {
  .home-intro {
    margin: 12px auto 28px;
    padding: 30px 18px;
  }

  .home-section-heading {
    align-items: flex-start;
  }

  .home-section-heading h2 {
    font-size: 20px;
  }

  .search-page-heading h1 {
    font-size: 30px;
  }
}
'''

if "/* Twiggy UI refresh */" in css:
    stop("The UI refresh CSS already appears to be present.")

new_css = css.rstrip() + "\n\n" + css_addition.lstrip()

# Backups are created before either source file is changed.
APP_BACKUP = APP.with_name("App.jsx.twiggy-backup")
CSS_BACKUP = CSS.with_name("App.css.twiggy-backup")

if APP_BACKUP.exists() or CSS_BACKUP.exists():
    stop("A backup file already exists. No files were changed.")

APP_BACKUP.write_text(app, encoding="utf-8")
CSS_BACKUP.write_text(css, encoding="utf-8")

try:
    APP.write_text(new_app, encoding="utf-8")
    CSS.write_text(new_css, encoding="utf-8")
except Exception:
    APP.write_text(app, encoding="utf-8")
    CSS.write_text(css, encoding="utf-8")
    stop("A write failed. Original source files were restored.")

print("Twiggy UI refresh applied.")
print("Updated: frontend/src/App.jsx")
print("Updated: frontend/src/App.css")
print("Backups: App.jsx.twiggy-backup and App.css.twiggy-backup")
print("No commit, push, or deployment was performed.")