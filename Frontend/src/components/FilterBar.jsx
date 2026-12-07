import React from "react";
import { Plus, Search } from "lucide-react";

export default function FilterBar({
  searchQuery,
  onSearchChange,
  availabilityFilter,
  onAvailabilityChange,
  sortBy,
  onSortChange,
  categories,
  selectedCategory,
  onSelectCategory,
  onOpenAdd,
  showAddButton = false,
}) {
  return (
    <section className="filter-panel">
      <div
        className="filter-top-row"
        style={showAddButton ? undefined : { gridTemplateColumns: "1fr auto auto" }}
      >
        <div className="search-box">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            className="search-input"
            placeholder="Search for Paneer Tikka, Biryani, Pizza, Coffee..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>

        <select
          className="filter-select"
          aria-label="Filter by availability"
          value={availabilityFilter}
          onChange={(e) => onAvailabilityChange(e.target.value)}
        >
          <option value="all">All Stock</option>
          <option value="available">Available Only</option>
          <option value="soldout">Sold Out Only</option>
        </select>

        <select
          className="filter-select"
          aria-label="Sort dishes"
          value={sortBy}
          onChange={(e) => onSortChange(e.target.value)}
        >
          <option value="default">Sort: Featured</option>
          <option value="price-asc">Price: Low to High</option>
          <option value="price-desc">Price: High to Low</option>
          <option value="name-asc">Name: A to Z</option>
        </select>

        {showAddButton && (
          <button className="btn-primary" onClick={onOpenAdd}>
            <Plus size={17} strokeWidth={2.8} />
            Add New Dish
          </button>
        )}
      </div>

      <div className="category-pills">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            className={`cat-pill ${selectedCategory === cat ? "active" : ""}`}
            onClick={() => onSelectCategory(cat)}
          >
            {cat}
          </button>
        ))}
      </div>
    </section>
  );
}
