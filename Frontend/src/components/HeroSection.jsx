import React from "react";
import { ArrowRight, ExternalLink, MapPin, Plus } from "lucide-react";
import { API_BASE_URL } from "../api/menuApi";
import { THEMES } from "../themes";

export default function HeroSection({
  apiOnline,
  stats,
  availableCount,
  onOpenAdd,
  themeKey,
  onChangeTheme,
}) {
  const totalItems = stats?.total_items ?? 0;
  const avgPrice = stats?.avg_price ?? 0;
  const minPrice = stats?.min_price ?? 0;
  const maxPrice = stats?.max_price ?? 0;

  return (
    <header className="hero">
      <div className="hero-inner">
        <nav className="navbar">
          <div className="brand">
            <div className="brand-mark">
              <MapPin size={24} strokeWidth={2.6} />
            </div>
            <span className="brand-name">CraveBite</span>
          </div>

          <div className="nav-actions">
            <div className="theme-switcher" role="group" aria-label="Switch brand theme">
              {Object.entries(THEMES).map(([key, theme]) => (
                <button
                  key={key}
                  type="button"
                  className={`theme-dot ${themeKey === key ? "active" : ""}`}
                  style={{ backgroundColor: theme.primary }}
                  onClick={() => onChangeTheme(key)}
                  aria-label={`Switch theme to ${theme.name}`}
                  title={theme.name}
                />
              ))}
            </div>
            <span className="status-pill">
              <span className={`status-dot ${apiOnline ? "online" : "offline"}`} />
              {apiOnline ? "FastAPI Online" : "FastAPI Offline"}
            </span>
            <a
              className="nav-docs-link"
              href={`${API_BASE_URL}/docs`}
              target="_blank"
              rel="noreferrer"
            >
              Swagger Docs <ExternalLink size={14} />
            </a>
            {apiOnline && (
              <button className="nav-add-btn" onClick={onOpenAdd}>
                <Plus size={16} strokeWidth={2.8} />
                Add Dish
              </button>
            )}
          </div>
        </nav>

        <h1 className="hero-headline">
          Order-ready restaurant menus.
          <br />
          Discover best dishes. Swiggy style!
        </h1>
        <p className="hero-subline">
          Manage your live 20-dish restaurant catalog with instant search, 1-click stock control,
          and real-time FastAPI sync.
        </p>

        <div className="trio-grid">
          <div className="trio-card">
            <div>
              <div className="trio-title">Menu Catalog</div>
              <div className="trio-sub">Live Restaurant Dishes</div>
              <span className="trio-pill orange">4 Categories Curated</span>
            </div>
            <div className="trio-bottom">
              <div>
                <div className="trio-metric">{totalItems} Dishes</div>
                <div className="trio-metric-sub">{availableCount} currently in stock</div>
              </div>
              <div className="trio-arrow">
                <ArrowRight size={18} strokeWidth={2.6} />
              </div>
            </div>
          </div>

          <div className="trio-card">
            <div>
              <div className="trio-title">Price Insights</div>
              <div className="trio-sub">Real-Time NumPy Analytics</div>
              <span className="trio-pill green">Live Menu Pricing</span>
            </div>
            <div className="trio-bottom">
              <div>
                <div className="trio-metric">₹{Math.round(avgPrice)} avg</div>
                <div className="trio-metric-sub">
                  Range ₹{Math.round(minPrice)} – ₹{Math.round(maxPrice)}
                </div>
              </div>
              <div className="trio-arrow">
                <ArrowRight size={18} strokeWidth={2.6} />
              </div>
            </div>
          </div>

          <div className="trio-card">
            <div>
              <div className="trio-title">Kitchen Studio</div>
              <div className="trio-sub">Create • Edit • Restock</div>
              <span className="trio-pill orange">Instant CSV Sync</span>
            </div>
            <div className="trio-bottom">
              <div>
                <div className="trio-metric">Full CRUD</div>
                <div className="trio-metric-sub">Zero-flicker React SPA</div>
              </div>
              <div className="trio-arrow">
                <ArrowRight size={18} strokeWidth={2.6} />
              </div>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
