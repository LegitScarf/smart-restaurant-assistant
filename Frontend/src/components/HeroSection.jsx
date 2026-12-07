import React from "react";
import {
  ArrowRight,
  Clock,
  ExternalLink,
  MapPin,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Store,
} from "lucide-react";
import { API_BASE_URL } from "../api/menuApi";
import { THEMES } from "../themes";

export default function HeroSection({
  apiOnline,
  stats,
  availableCount,
  role,
  cartCount,
  trackedOrderCount,
  onOpenCart,
  onOpenTracker,
  onSwitchToAdmin,
  onSwitchToCustomer,
  onOpenAdd,
  themeKey,
  onChangeTheme,
}) {
  const totalItems = stats?.total_items ?? 0;
  const avgPrice = stats?.avg_price ?? 0;
  const minPrice = stats?.min_price ?? 0;
  const maxPrice = stats?.max_price ?? 0;

  const isAdmin = role === "admin";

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

            {isAdmin ? (
              <>
                <a
                  className="nav-docs-link"
                  href={`${API_BASE_URL}/docs`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Swagger Docs <ExternalLink size={14} />
                </a>
                {apiOnline && (
                  <button className="nav-pill-btn" onClick={onOpenAdd}>
                    <Plus size={15} strokeWidth={2.8} /> Add Dish
                  </button>
                )}
                <button className="nav-add-btn" onClick={onSwitchToCustomer}>
                  <Store size={15} /> Customer View
                </button>
              </>
            ) : (
              <>
                <button className="nav-pill-btn" onClick={onOpenTracker}>
                  <Clock size={15} /> Track Orders
                  {trackedOrderCount > 0 && (
                    <span className="cart-badge-count">{trackedOrderCount}</span>
                  )}
                </button>
                <button className="nav-pill-btn" onClick={onOpenCart}>
                  <ShoppingBag size={15} /> Cart
                  {cartCount > 0 && <span className="cart-badge-count">{cartCount}</span>}
                </button>
                <button className="nav-add-btn" onClick={onSwitchToAdmin}>
                  <ShieldCheck size={15} /> Restaurant Admin
                </button>
              </>
            )}
          </div>
        </nav>

        <h1 className="hero-headline">
          {isAdmin ? (
            <>
              Restaurant Admin Portal.
              <br />
              Manage orders &amp; live menu.
            </>
          ) : (
            <>
              Order-ready restaurant menus.
              <br />
              Discover best dishes.
            </>
          )}
        </h1>
        <p className="hero-subline">
          {isAdmin
            ? "Track incoming customer orders in real time, upgrade order states, or update your 20-dish catalog."
            : "Browse fresh dishes, add to cart, place your order in seconds, and track live kitchen progress."}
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
              <div className="trio-sub">Freshly Priced Menu</div>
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
              <div className="trio-title">{isAdmin ? "Live Order Queue" : "Instant Ordering"}</div>
              <div className="trio-sub">
                {isAdmin ? "Accept • Dispatch • Deliver" : "Cart • Checkout • Track"}
              </div>
              <span className="trio-pill orange">Real-Time Kitchen Sync</span>
            </div>
            <div className="trio-bottom">
              <div>
                <div className="trio-metric">{isAdmin ? "Admin Mode" : "Order Online"}</div>
                <div className="trio-metric-sub">
                  {isAdmin ? "Full order & menu control" : "Live status updates every 5s"}
                </div>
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
