import html
import streamlit as st


def _render_html(markup: str) -> None:
    """Strip indentation so Markdown never misinterprets HTML lines as code blocks."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)

CATEGORY_THEMES = {
    "starter": {
        "gradient": "linear-gradient(135deg, #ff7b39 0%, #d9381e 100%)",
        "svg": """
            <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
              <circle cx="32" cy="36" r="18" fill="rgba(255,255,255,0.18)"/>
              <path d="M14 34h36c0 10-7.5 17-18 17S14 44 14 34Z" fill="#fff" fill-opacity="0.92"/>
              <path d="M23 24c0-3 2-5 2-8M32 23c0-3 2-5 2-8M41 24c0-3 2-5 2-8" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
              <rect x="22" y="51" width="20" height="3.5" rx="1.75" fill="#fff" fill-opacity="0.85"/>
            </svg>
        """,
    },
    "main course": {
        "gradient": "linear-gradient(135deg, #ff5200 0%, #9b2226 100%)",
        "svg": """
            <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
              <circle cx="32" cy="34" r="20" fill="rgba(255,255,255,0.18)"/>
              <path d="M12 40h40a2 2 0 0 1 0 4H12a2 2 0 0 1 0-4Z" fill="#fff"/>
              <path d="M16 38c0-9.5 7.2-17 16-17s16 7.5 16 17H16Z" fill="#fff" fill-opacity="0.92"/>
              <circle cx="32" cy="18" r="3" fill="#fff"/>
            </svg>
        """,
    },
    "dessert": {
        "gradient": "linear-gradient(135deg, #f472b6 0%, #be185d 100%)",
        "svg": """
            <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
              <circle cx="32" cy="34" r="19" fill="rgba(255,255,255,0.18)"/>
              <path d="M18 32c0-7.7 6.3-14 14-14s14 6.3 14 14H18Z" fill="#fff" fill-opacity="0.95"/>
              <path d="M20 34h24l-3 15a2 2 0 0 1-2 1.6H25a2 2 0 0 1-2-1.6l-3-15Z" fill="#fff" fill-opacity="0.82"/>
              <circle cx="32" cy="14" r="3.5" fill="#ffe4e6"/>
            </svg>
        """,
    },
    "beverage": {
        "gradient": "linear-gradient(135deg, #0ea5e9 0%, #1d4ed8 100%)",
        "svg": """
            <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
              <circle cx="32" cy="34" r="19" fill="rgba(255,255,255,0.18)"/>
              <path d="M21 22h22l-2.5 28a2 2 0 0 1-2 1.8h-13a2 2 0 0 1-2-1.8L21 22Z" fill="#fff" fill-opacity="0.92"/>
              <path d="M18 22h28" stroke="#fff" stroke-width="3" stroke-linecap="round"/>
              <path d="M35 12l-3 10" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/>
            </svg>
        """,
    },
    "default": {
        "gradient": "linear-gradient(135deg, #fb923c 0%, #ea580c 100%)",
        "svg": """
            <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
              <circle cx="32" cy="34" r="19" fill="rgba(255,255,255,0.18)"/>
              <path d="M14 40h36c0 6-6.5 11-18 11S14 46 14 40Z" fill="#fff" fill-opacity="0.92"/>
              <circle cx="32" cy="32" r="9" fill="#fff" fill-opacity="0.85"/>
            </svg>
        """,
    },
}


def inject_custom_css() -> None:
    """Inject Swiggy-inspired design system CSS into the Streamlit app."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"], .stApp {
            font-family: 'Plus Jakarta Sans', 'Segoe UI', Arial, sans-serif !important;
            color: #02060c;
            background-color: #ffffff;
        }

        /* Remove excessive top whitespace so the orange hero sits cleanly at the top */
        [data-testid="stAppViewContainer"] > .main > .block-container {
            padding-top: 0rem !important;
            padding-bottom: 2rem !important;
            padding-left: 0rem !important;
            padding-right: 0rem !important;
            max-width: 100% !important;
        }

        [data-testid="stHeader"] {
            background: transparent !important;
            height: 0rem !important;
        }

        #MainMenu, footer {
            visibility: hidden;
        }

        /* Centered content wrapper for Streamlit native sections below the hero */
        .page-section-pad {
            max-width: 1220px;
            margin: 0 auto;
            padding: 0 2rem;
        }

        /* ================= HERO SECTION (#ff5200) ================= */
        .swiggy-hero {
            background: #ff5200;
            color: #ffffff;
            padding: 1.5rem 2.5rem 2.75rem 2.5rem;
            position: relative;
            overflow: hidden;
            margin-bottom: 1.75rem;
        }

        .swiggy-hero-inner {
            max-width: 1200px;
            margin: 0 auto;
            position: relative;
            z-index: 2;
        }

        .swiggy-nav {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 2.2rem;
            flex-wrap: wrap;
            gap: 1rem;
        }

        .swiggy-brand {
            display: flex;
            align-items: center;
            gap: 0.65rem;
        }

        .swiggy-logo-box {
            width: 42px;
            height: 42px;
            border-radius: 12px;
            background: #ffffff;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
        }

        .swiggy-wordmark {
            font-size: 1.55rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #ffffff;
            line-height: 1;
        }

        .swiggy-nav-right {
            display: flex;
            align-items: center;
            gap: 0.85rem;
            flex-wrap: wrap;
        }

        .nav-status-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.45rem 0.95rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 700;
            background: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.35);
            color: #ffffff;
        }

        .dot-online {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #4ade80;
            display: inline-block;
            box-shadow: 0 0 0 3px rgba(74, 222, 128, 0.25);
        }

        .dot-offline {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #fecaca;
            display: inline-block;
        }

        .nav-docs-btn {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.5rem 1.05rem;
            border-radius: 12px;
            font-size: 0.86rem;
            font-weight: 700;
            color: #ffffff !important;
            text-decoration: none !important;
            border: 1.5px solid rgba(255, 255, 255, 0.75);
            transition: background 0.2s ease;
        }

        .nav-docs-btn:hover {
            background: rgba(255, 255, 255, 0.15);
        }

        .hero-headline {
            text-align: center;
            font-size: 2.65rem;
            font-weight: 800;
            line-height: 1.18;
            letter-spacing: -0.03em;
            max-width: 780px;
            margin: 0 auto 0.65rem auto;
            color: #ffffff;
        }

        .hero-subline {
            text-align: center;
            font-size: 1.02rem;
            font-weight: 500;
            color: rgba(255, 255, 255, 0.9);
            margin: 0 auto 2rem auto;
            max-width: 620px;
        }

        /* Hero 3-Card Trio (Swiggy Food Delivery / Instamart / Dineout style) */
        .trio-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.15rem;
            max-width: 1060px;
            margin: 0 auto;
        }

        @media (max-width: 860px) {
            .trio-grid {
                grid-template-columns: 1fr;
            }
            .hero-headline {
                font-size: 1.9rem;
            }
        }

        .trio-card {
            background: #ffffff;
            border-radius: 22px;
            padding: 1.35rem 1.4rem;
            color: #02060c;
            box-shadow: 0 10px 28px rgba(2, 6, 12, 0.12);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 148px;
            position: relative;
            overflow: hidden;
        }

        .trio-title {
            font-size: 1.18rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #02060c;
            text-transform: uppercase;
            margin: 0;
        }

        .trio-sub {
            font-size: 0.78rem;
            font-weight: 700;
            color: #686b78;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-top: 0.2rem;
        }

        .trio-pill-orange {
            display: inline-block;
            margin-top: 0.65rem;
            padding: 0.28rem 0.65rem;
            border-radius: 8px;
            font-size: 0.76rem;
            font-weight: 800;
            color: #ff5200;
            background: linear-gradient(90deg, #fff0e6 0%, #fff8f3 100%);
            width: fit-content;
        }

        .trio-pill-green {
            display: inline-block;
            margin-top: 0.65rem;
            padding: 0.28rem 0.65rem;
            border-radius: 8px;
            font-size: 0.76rem;
            font-weight: 800;
            color: #0f8a65;
            background: #e6f9f1;
            width: fit-content;
        }

        .trio-bottom {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            margin-top: 0.85rem;
        }

        .trio-metric {
            font-size: 1.45rem;
            font-weight: 800;
            color: #02060c;
            line-height: 1.1;
        }

        .trio-metric-small {
            font-size: 0.78rem;
            font-weight: 600;
            color: #686b78;
            margin-top: 0.15rem;
        }

        .trio-arrow {
            width: 34px;
            height: 34px;
            border-radius: 50%;
            background: #ff5200;
            color: #ffffff;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 800;
            font-size: 1rem;
            flex-shrink: 0;
        }

        /* ================= SECTION HEADINGS ================= */
        .section-heading {
            font-size: 1.45rem;
            font-weight: 800;
            color: #02060c;
            letter-spacing: -0.025em;
            margin: 0.25rem 0 0.2rem 0;
        }

        .section-sub {
            font-size: 0.9rem;
            color: #686b78;
            margin-bottom: 1rem;
        }

        /* ================= DISH CARD STYLING ================= */
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 18px !important;
            border: 1px solid #e6e6e6 !important;
            background: #ffffff !important;
            box-shadow: 0 2px 10px rgba(2, 6, 12, 0.04) !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease !important;
            overflow: hidden !important;
        }

        [data-testid="stVerticalBlockBorderWrapper"]:hover {
            transform: translateY(-3px);
            box-shadow: 0 10px 24px rgba(2, 6, 12, 0.09) !important;
        }

        .dish-banner {
            height: 138px;
            border-radius: 13px;
            position: relative;
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 0.75rem;
        }

        .dish-scrim {
            position: absolute;
            inset: 0;
            background: linear-gradient(
                to top,
                rgba(2, 6, 12, 0.86) 0%,
                rgba(2, 6, 12, 0.22) 55%,
                rgba(2, 6, 12, 0.0) 100%
            );
        }

        .dish-banner-footer {
            position: absolute;
            left: 0.85rem;
            right: 0.85rem;
            bottom: 0.7rem;
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 0.5rem;
            z-index: 2;
        }

        .dish-title {
            color: #ffffff;
            font-size: 1rem;
            font-weight: 800;
            line-height: 1.22;
            letter-spacing: -0.015em;
            margin: 0;
            min-width: 0;
            flex: 1;
            overflow-wrap: break-word;
            text-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
        }

        .badge-avail {
            background: #1ba672;
            color: #ffffff;
            font-size: 0.7rem;
            font-weight: 700;
            padding: 0.22rem 0.52rem;
            border-radius: 999px;
            white-space: nowrap;
            flex-shrink: 0;
        }

        .badge-unavail {
            background: #e23744;
            color: #ffffff;
            font-size: 0.7rem;
            font-weight: 700;
            padding: 0.22rem 0.52rem;
            border-radius: 999px;
            white-space: nowrap;
            flex-shrink: 0;
        }

        .dish-meta-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.55rem;
        }

        .dish-category-text {
            font-size: 0.84rem;
            font-weight: 600;
            color: #686b78;
        }

        .dish-price-text {
            font-size: 1.12rem;
            font-weight: 800;
            color: #02060c;
        }

        .dish-offer-strip-mint {
            background: #e6f9f1;
            color: #0f8a65;
            font-size: 0.76rem;
            font-weight: 700;
            padding: 0.38rem 0.65rem;
            border-radius: 8px;
            margin-bottom: 0.65rem;
        }

        .dish-offer-strip-blush {
            background: #fde8ea;
            color: #b91c1c;
            font-size: 0.76rem;
            font-weight: 700;
            padding: 0.38rem 0.65rem;
            border-radius: 8px;
            margin-bottom: 0.65rem;
        }

        /* ================= NATIVE STREAMLIT WIDGET POLISH ================= */
        [data-testid="stTextInput"] input {
            border-radius: 14px !important;
            border: 1.5px solid #e2e4e9 !important;
            padding: 0.65rem 1rem !important;
            font-size: 0.94rem !important;
            background: #ffffff !important;
        }

        [data-testid="stTextInput"] input:focus {
            border-color: #ff5200 !important;
            box-shadow: 0 0 0 2px rgba(255, 82, 0, 0.14) !important;
        }

        div[data-testid="stButton"] > button {
            border-radius: 12px !important;
            font-weight: 700 !important;
            font-size: 0.86rem !important;
            transition: all 0.15s ease !important;
        }

        div[data-testid="stButton"] > button[kind="primary"] {
            background-color: #ff5200 !important;
            border-color: #ff5200 !important;
            color: #ffffff !important;
        }

        div[data-testid="stButton"] > button[kind="primary"]:hover {
            background-color: #e04800 !important;
            border-color: #e04800 !important;
        }

        div[data-testid="stButton"] > button[kind="secondary"] {
            border: 1.5px solid #e2e4e9 !important;
            color: #02060c !important;
            background: #ffffff !important;
        }

        div[data-testid="stButton"] > button[kind="secondary"]:hover {
            border-color: #ff5200 !important;
            color: #ff5200 !important;
            background: #fff7f3 !important;
        }

        /* ================= DARK API INSPECTOR STRIP ================= */
        .api-dark-banner {
            background: #171a29;
            color: #ffffff;
            border-radius: 20px;
            padding: 1.4rem 1.8rem;
            margin: 2rem 0 0.75rem 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }

        .api-dark-title {
            font-size: 1.15rem;
            font-weight: 800;
            color: #ffffff;
            margin: 0;
        }

        .api-dark-sub {
            font-size: 0.84rem;
            color: #a9abb6;
            margin: 0.2rem 0 0 0;
        }

        .api-method-pill {
            display: inline-block;
            padding: 0.32rem 0.75rem;
            border-radius: 8px;
            font-weight: 800;
            font-size: 0.78rem;
            background: #ff5200;
            color: #ffffff;
            margin-right: 0.45rem;
        }

        .api-status-ok {
            display: inline-block;
            padding: 0.32rem 0.75rem;
            border-radius: 8px;
            font-weight: 800;
            font-size: 0.78rem;
            background: #1ba672;
            color: #ffffff;
        }

        .api-status-err {
            display: inline-block;
            padding: 0.32rem 0.75rem;
            border-radius: 8px;
            font-weight: 800;
            font-size: 0.78rem;
            background: #e23744;
            color: #ffffff;
        }

        /* ================= FOOTER (#eef0f5) ================= */
        .swiggy-footer {
            background: #eef0f5;
            padding: 2rem 2.5rem;
            margin-top: 2.5rem;
            border-top: 1px solid #e2e4e9;
        }

        .swiggy-footer-inner {
            max-width: 1200px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }

        .footer-brand {
            font-size: 1.25rem;
            font-weight: 800;
            color: #ff5200;
        }

        .footer-meta {
            font-size: 0.84rem;
            color: #686b78;
        }

        .footer-links a {
            color: #02060c;
            font-weight: 700;
            font-size: 0.84rem;
            text-decoration: none;
            margin-left: 1.25rem;
        }

        .footer-links a:hover {
            color: #ff5200;
        }

        /* Offline Warning Card */
        .offline-card {
            max-width: 720px;
            margin: 2rem auto;
            padding: 2rem;
            border-radius: 20px;
            border: 1.5px solid #fecaca;
            background: #fff5f5;
            text-align: center;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_banner(api_online: bool, stats: dict) -> None:
    """Render the Swiggy-inspired orange hero header + 3 KPI trio cards."""
    status_dot = "dot-online" if api_online else "dot-offline"
    status_label = "FastAPI Online" if api_online else "FastAPI Offline"

    total_items = int(stats.get("total_items", 0))
    avg_price = float(stats.get("avg_price", 0.0))
    min_price = float(stats.get("min_price", 0.0))
    max_price = float(stats.get("max_price", 0.0))

    _render_html(
        f"""
        <div class="swiggy-hero">
          <div class="swiggy-hero-inner">
            <div class="swiggy-nav">
              <div class="swiggy-brand">
                <div class="swiggy-logo-box">
                  <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
                    <path d="M12 2C7.58 2 4 5.58 4 10c0 5.25 6.4 10.95 7.42 11.82a.9.9 0 0 0 1.16 0C13.6 20.95 20 15.25 20 10c0-4.42-3.58-8-8-8Zm0 11.2a3.2 3.2 0 1 1 0-6.4 3.2 3.2 0 0 1 0 6.4Z" fill="#ff5200"/>
                  </svg>
                </div>
                <span class="swiggy-wordmark">CraveBite</span>
              </div>
              <div class="swiggy-nav-right">
                <span class="nav-status-pill">
                  <span class="{status_dot}"></span> {status_label}
                </span>
                <a class="nav-docs-btn" href="http://127.0.0.1:8000/docs" target="_blank">
                  Swagger Docs ↗
                </a>
              </div>
            </div>

            <div class="hero-headline">
              Manage restaurant menus.<br/>Explore live dishes. Swiggy style!
            </div>
            <p class="hero-subline">
              Every action on this page talks directly to your local FastAPI backend &amp; Pandas menu store.
            </p>

            <div class="trio-grid">
              <div class="trio-card">
                <div>
                  <p class="trio-title">Menu Catalog</p>
                  <div class="trio-sub">From Local Kitchen Store</div>
                  <span class="trio-pill-orange">GET /menu</span>
                </div>
                <div class="trio-bottom">
                  <div>
                    <div class="trio-metric">{total_items} Dishes</div>
                    <div class="trio-metric-small">Live in Pandas DataFrame</div>
                  </div>
                  <div class="trio-arrow">→</div>
                </div>
              </div>

              <div class="trio-card">
                <div>
                  <p class="trio-title">Price Insights</p>
                  <div class="trio-sub">Real-Time NumPy Stats</div>
                  <span class="trio-pill-green">GET /menu/stats</span>
                </div>
                <div class="trio-bottom">
                  <div>
                    <div class="trio-metric">₹{avg_price:,.0f} avg</div>
                    <div class="trio-metric-small">Range ₹{min_price:,.0f} – ₹{max_price:,.0f}</div>
                  </div>
                  <div class="trio-arrow">→</div>
                </div>
              </div>

              <div class="trio-card">
                <div>
                  <p class="trio-title">Menu Studio</p>
                  <div class="trio-sub">Create • Update • Delete</div>
                  <span class="trio-pill-orange">POST / PUT / DELETE</span>
                </div>
                <div class="trio-bottom">
                  <div>
                    <div class="trio-metric">Instant Sync</div>
                    <div class="trio-metric-small">Backed by Database/menu.csv</div>
                  </div>
                  <div class="trio-arrow">→</div>
                </div>
              </div>
            </div>
          </div>
        </div>
        """
    )


def render_dish_card_visual(item: dict) -> None:
    """Render the HTML-escaped visual top half + metadata of a Swiggy-style dish card."""
    safe_name = html.escape(str(item.get("name", "Untitled Dish")))
    safe_category = html.escape(str(item.get("category", "General")))
    item_id = int(item.get("id", 0))
    price = float(item.get("price", 0.0))
    available = bool(item.get("available", True))

    theme = CATEGORY_THEMES.get(safe_category.lower(), CATEGORY_THEMES["default"])
    badge_cls = "badge-avail" if available else "badge-unavail"
    badge_txt = "★ Available" if available else "● Sold Out"
    strip_cls = "dish-offer-strip-mint" if available else "dish-offer-strip-blush"
    strip_txt = (
        f"Ready to order • Item #{item_id}"
        if available
        else f"Paused • Edit #{item_id} to restock"
    )

    _render_html(
        f"""
        <div class="dish-banner" style="background: {theme['gradient']};">
          {theme['svg']}
          <div class="dish-scrim"></div>
          <div class="dish-banner-footer">
            <div class="dish-title">{safe_name}</div>
            <span class="{badge_cls}">{badge_txt}</span>
          </div>
        </div>
        <div class="dish-meta-row">
          <span class="dish-category-text">{safe_category} • #{item_id}</span>
          <span class="dish-price-text">₹{price:,.2f}</span>
        </div>
        <div class="{strip_cls}">{strip_txt}</div>
        """
    )


def render_api_inspector_banner(last_call: dict) -> None:
    """Render Swiggy-style dark charcoal strip summarizing the latest FastAPI request."""
    method = html.escape(str(last_call.get("method", "GET")))
    url = html.escape(str(last_call.get("url", "")))
    status = int(last_call.get("status_code") or 0)
    status_cls = "api-status-ok" if 200 <= status < 300 else "api-status-err"
    status_text = f"HTTP {status}" if status else "OFFLINE"

    _render_html(
        f"""
        <div class="api-dark-banner">
          <div>
            <p class="api-dark-title">Live FastAPI Inspector</p>
            <p class="api-dark-sub">{url}</p>
          </div>
          <div>
            <span class="api-method-pill">{method}</span>
            <span class="{status_cls}">{status_text}</span>
          </div>
        </div>
        """
    )


def render_footer() -> None:
    """Render Swiggy-inspired cool-gray footer."""
    _render_html(
        """
        <div class="swiggy-footer">
          <div class="swiggy-footer-inner">
            <div>
              <div class="footer-brand">CraveBite Menu Studio</div>
              <div class="footer-meta">Built with FastAPI • Pandas • NumPy • OOP • Streamlit (100% Locally Hosted)</div>
            </div>
            <div class="footer-links">
              <a href="http://127.0.0.1:8000" target="_blank">API Root (:8000)</a>
              <a href="http://127.0.0.1:8000/docs" target="_blank">Swagger Docs (/docs)</a>
            </div>
          </div>
        </div>
        """
    )
