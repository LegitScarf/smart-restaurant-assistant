import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, RefreshCw } from "lucide-react";
import { API_BASE_URL, IS_LOCAL_API, menuApi } from "./api/menuApi";
import DeleteModal from "./components/DeleteModal";
import DishCard from "./components/DishCard";
import DishModal from "./components/DishModal";
import FilterBar from "./components/FilterBar";
import Footer from "./components/Footer";
import HeroSection from "./components/HeroSection";
import Toast from "./components/Toast";
import { THEMES } from "./themes";

const DEFAULT_CATEGORIES = ["Starter", "Main Course", "Dessert", "Beverage"];

export default function App() {
  const [apiOnline, setApiOnline] = useState(true);
  const [loading, setLoading] = useState(true);
  const [slowWake, setSlowWake] = useState(false);
  const [allItems, setAllItems] = useState([]);
  const [menuItems, setMenuItems] = useState([]);
  const [stats, setStats] = useState({
    total_items: 0,
    avg_price: 0,
    min_price: 0,
    max_price: 0,
  });

  const [selectedCategory, setSelectedCategory] = useState("All");
  const [searchQuery, setSearchQuery] = useState("");
  const [availabilityFilter, setAvailabilityFilter] = useState("all");
  const [sortBy, setSortBy] = useState("default");

  const [modalMode, setModalMode] = useState(null); // "add" | "edit" | null
  const [editingItem, setEditingItem] = useState(null);
  const [deletingItem, setDeletingItem] = useState(null);
  const [toast, setToast] = useState(null);
  const [themeKey, setThemeKey] = useState(
    () => localStorage.getItem("cravebite_theme") || "orange"
  );

  useEffect(() => {
    const active = THEMES[themeKey] || THEMES.orange;
    const root = document.documentElement;
    root.style.setProperty("--swiggy-orange", active.primary);
    root.style.setProperty("--swiggy-orange-hover", active.hover);
    root.style.setProperty("--swiggy-orange-soft", active.soft);
    localStorage.setItem("cravebite_theme", themeKey);
  }, [themeKey]);

  const showToast = useCallback((message, type = "success") => {
    setToast({ message, type });
    setTimeout(() => {
      setToast((prev) => (prev?.message === message ? null : prev));
    }, 3200);
  }, []);

  const refreshData = useCallback(async (categoryToLoad = selectedCategory) => {
    setLoading(true);
    setSlowWake(false);
    const wakeTimer = setTimeout(() => setSlowWake(true), 3000);
    try {
      const [fullList, filteredList, statsData] = await Promise.all([
        menuApi.getMenu("All"),
        menuApi.getMenu(categoryToLoad),
        menuApi.getStats(),
      ]);
      setApiOnline(true);
      setAllItems(fullList);
      setMenuItems(filteredList);
      setStats(statsData);
    } catch {
      setApiOnline(false);
    } finally {
      clearTimeout(wakeTimer);
      setSlowWake(false);
      setLoading(false);
    }
  }, [selectedCategory]);

  useEffect(() => {
    refreshData("All");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCategorySelect = async (category) => {
    setSelectedCategory(category);
    try {
      const filtered = await menuApi.getMenu(category);
      setMenuItems(filtered);
      setApiOnline(true);
    } catch (err) {
      setApiOnline(false);
      showToast(err.message, "error");
    }
  };

  const categories = useMemo(() => {
    const dynamic = Array.from(new Set(allItems.map((i) => i.category))).sort();
    return ["All", ...Array.from(new Set([...DEFAULT_CATEGORIES, ...dynamic]))];
  }, [allItems]);

  const availableCount = useMemo(
    () => allItems.filter((item) => item.available).length,
    [allItems]
  );

  const displayedItems = useMemo(() => {
    let list = [...menuItems];

    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      list = list.filter(
        (item) =>
          item.name.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q)
      );
    }

    if (availabilityFilter === "available") {
      list = list.filter((item) => item.available);
    } else if (availabilityFilter === "soldout") {
      list = list.filter((item) => !item.available);
    }

    if (sortBy === "price-asc") {
      list.sort((a, b) => a.price - b.price);
    } else if (sortBy === "price-desc") {
      list.sort((a, b) => b.price - a.price);
    } else if (sortBy === "name-asc") {
      list.sort((a, b) => a.name.localeCompare(b.name));
    }

    return list;
  }, [menuItems, searchQuery, availabilityFilter, sortBy]);

  const handleAddSubmit = async (payload) => {
    const created = await menuApi.createItem(payload);
    await refreshData(selectedCategory);
    showToast(`Added "${created.name}" (#${created.id}) to the menu!`);
  };

  const handleEditSubmit = async (payload) => {
    const updated = await menuApi.updateItem(editingItem.id, payload);
    await refreshData(selectedCategory);
    showToast(`Updated "${updated.name}" (#${updated.id}).`);
  };

  const handleDeleteConfirm = async (item) => {
    await menuApi.deleteItem(item.id);
    await refreshData(selectedCategory);
    showToast(`Removed "${item.name}" (#${item.id}) from the menu.`);
  };

  const handleToggleAvailability = async (item) => {
    try {
      const updated = await menuApi.updateItem(item.id, {
        name: item.name,
        category: item.category,
        price: item.price,
        available: !item.available,
        image: item.image || "",
      });
      await refreshData(selectedCategory);
      showToast(
        `"${updated.name}" marked as ${updated.available ? "Available" : "Sold Out"}.`
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const activeHeading =
    selectedCategory === "All"
      ? "Order our best menu options"
      : `${selectedCategory} Specials`;

  return (
    <>
      <Toast toast={toast} />

      <HeroSection
        apiOnline={apiOnline}
        stats={stats}
        availableCount={availableCount}
        themeKey={themeKey}
        onChangeTheme={(key) => {
          setThemeKey(key);
          showToast(`Theme switched to ${THEMES[key].name}`);
        }}
        onOpenAdd={() => {
          setEditingItem(null);
          setModalMode("add");
        }}
      />

      <main className="main-container">
        {!apiOnline ? (
          <div className="state-card offline">
            <h2 style={{ color: "#b91c1c", fontSize: "1.35rem", fontWeight: 800 }}>
              FastAPI Backend is Offline
            </h2>
            {IS_LOCAL_API ? (
              <>
                <p style={{ color: "#4d4d4d", marginTop: "0.45rem" }}>
                  Start your local FastAPI server in a terminal, then click Retry:
                </p>
                <div className="code-chip">python -m uvicorn Backend.main:app --reload</div>
              </>
            ) : (
              <p style={{ color: "#4d4d4d", margin: "0.6rem 0 1.25rem" }}>
                Could not reach <strong>{API_BASE_URL}</strong>. If hosted on Render Free Tier,
                the server may still be waking up—please click Retry.
              </p>
            )}
            <div>
              <button className="btn-primary" onClick={() => refreshData(selectedCategory)}>
                <RefreshCw size={16} /> Retry Connection
              </button>
            </div>
          </div>
        ) : (
          <>
            <FilterBar
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              availabilityFilter={availabilityFilter}
              onAvailabilityChange={setAvailabilityFilter}
              sortBy={sortBy}
              onSortChange={setSortBy}
              categories={categories}
              selectedCategory={selectedCategory}
              onSelectCategory={handleCategorySelect}
              onOpenAdd={() => {
                setEditingItem(null);
                setModalMode("add");
              }}
            />

            <div className="section-header">
              <h2 className="section-title">{activeHeading}</h2>
              <span className="section-count">
                Showing {displayedItems.length} of {stats.total_items} dishes
              </span>
            </div>

            {loading ? (
              <>
                {slowWake && !IS_LOCAL_API && (
                  <p
                    style={{
                      textAlign: "center",
                      color: "#686b78",
                      fontSize: "0.9rem",
                      fontWeight: 600,
                      marginBottom: "1rem",
                    }}
                  >
                    Waking up cloud backend on Render (first load can take 30–45 seconds)...
                  </p>
                )}
                <div className="dish-grid">
                  {[1, 2, 3, 4, 5, 6].map((n) => (
                    <div key={n} className="skeleton-card" />
                  ))}
                </div>
              </>
            ) : displayedItems.length === 0 ? (
              <div className="state-card">
                <h3 style={{ fontSize: "1.2rem", fontWeight: 800 }}>No dishes match your filter</h3>
                <p style={{ color: "#686b78", margin: "0.4rem 0 1.2rem" }}>
                  Try clearing your search or add a fresh dish to this category.
                </p>
                <button
                  className="btn-primary"
                  onClick={() => {
                    setEditingItem(null);
                    setModalMode("add");
                  }}
                >
                  <Plus size={16} /> Add a Dish Now
                </button>
              </div>
            ) : (
              <div className="dish-grid">
                {displayedItems.map((item) => (
                  <DishCard
                    key={item.id}
                    item={item}
                    onEdit={(dish) => {
                      setEditingItem(dish);
                      setModalMode("edit");
                    }}
                    onDelete={(dish) => setDeletingItem(dish)}
                    onToggleAvailability={handleToggleAvailability}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </main>

      <Footer />

      {modalMode && (
        <DishModal
          mode={modalMode}
          initialItem={editingItem}
          onClose={() => {
            setModalMode(null);
            setEditingItem(null);
          }}
          onSubmit={modalMode === "edit" ? handleEditSubmit : handleAddSubmit}
        />
      )}

      {deletingItem && (
        <DeleteModal
          item={deletingItem}
          onClose={() => setDeletingItem(null)}
          onConfirm={handleDeleteConfirm}
        />
      )}
    </>
  );
}
