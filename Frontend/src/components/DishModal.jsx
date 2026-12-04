import React, { useEffect, useState } from "react";
import { X } from "lucide-react";

const BASE_CATEGORIES = ["Starter", "Main Course", "Dessert", "Beverage"];

export default function DishModal({ mode, initialItem, onClose, onSubmit }) {
  const isEdit = mode === "edit";
  const [name, setName] = useState(initialItem?.name || "");
  const [category, setCategory] = useState(initialItem?.category || "Starter");
  const [customCategory, setCustomCategory] = useState("");
  const [price, setPrice] = useState(initialItem?.price ? String(initialItem.price) : "199");
  const [available, setAvailable] = useState(initialItem?.available ?? true);
  const [image, setImage] = useState(initialItem?.image || "");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const categoryOptions = Array.from(
    new Set([...BASE_CATEGORIES, ...(initialItem?.category ? [initialItem.category] : [])])
  );

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const trimmedName = name.trim();
    const finalCategory = category === "__custom__" ? customCategory.trim() : category;
    const numericPrice = Number(price);

    if (!trimmedName) {
      setError("Please enter a valid dish name.");
      return;
    }
    if (!finalCategory) {
      setError("Please enter a category name.");
      return;
    }
    if (!Number.isFinite(numericPrice) || numericPrice <= 0) {
      setError("Price must be greater than ₹0.");
      return;
    }

    setSubmitting(true);
    try {
      await onSubmit({
        name: trimmedName,
        category: finalCategory,
        price: numericPrice,
        available,
        image: image.trim(),
      });
      onClose();
    } catch (err) {
      setError(err.message || "Failed to save dish.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title">{isEdit ? "Edit Menu Dish" : "Add New Dish"}</h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {error && <div className="form-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="dish-name">
              Dish Name
            </label>
            <input
              id="dish-name"
              type="text"
              className="form-input"
              placeholder="e.g., Paneer Tikka"
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoFocus
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="dish-category">
              Category
            </label>
            <select
              id="dish-category"
              className="form-input"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              {categoryOptions.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
              <option value="__custom__">+ Custom Category</option>
            </select>
          </div>

          {category === "__custom__" && (
            <div className="form-group">
              <label className="form-label" htmlFor="custom-category">
                Custom Category Name
              </label>
              <input
                id="custom-category"
                type="text"
                className="form-input"
                placeholder="e.g., Street Food"
                value={customCategory}
                onChange={(e) => setCustomCategory(e.target.value)}
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label" htmlFor="dish-price">
              Price (₹)
            </label>
            <input
              id="dish-price"
              type="number"
              min="1"
              step="0.5"
              className="form-input"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="dish-image">
              Image Path (Optional)
            </label>
            <input
              id="dish-image"
              type="text"
              className="form-input"
              placeholder="/images/paneer_tikka.jpg (optional)"
              value={image}
              onChange={(e) => setImage(e.target.value)}
            />
          </div>

          <label className="form-checkbox-row">
            <input
              type="checkbox"
              checked={available}
              onChange={(e) => setAvailable(e.target.checked)}
            />
            Available for ordering
          </label>

          <div className="modal-footer">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? "Saving..." : isEdit ? "Save Changes" : "Add Dish"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
