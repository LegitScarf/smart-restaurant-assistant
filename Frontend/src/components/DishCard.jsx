import React, { useState } from "react";
import { Minus, Pencil, Plus, Star, Trash2, UtensilsCrossed } from "lucide-react";
import { resolveImageUrl } from "../api/menuApi";

export default function DishCard({
  item,
  mode = "customer",
  cartQty = 0,
  onUpdateCartQty,
  onEdit,
  onDelete,
  onToggleAvailability,
}) {
  const [imgError, setImgError] = useState(false);
  const [toggling, setToggling] = useState(false);

  const imageUrl = resolveImageUrl(item.image);
  const showImage = Boolean(imageUrl) && !imgError;

  const handleToggle = async () => {
    if (toggling) return;
    setToggling(true);
    try {
      await onToggleAvailability(item);
    } finally {
      setToggling(false);
    }
  };

  return (
    <article className="dish-card">
      <div className="dish-media">
        {showImage ? (
          <img
            src={imageUrl}
            alt={item.name}
            className="dish-img"
            loading="lazy"
            onError={() => setImgError(true)}
          />
        ) : (
          <div className="dish-fallback">
            <UtensilsCrossed size={44} strokeWidth={1.8} />
          </div>
        )}
        <div className="dish-scrim" />
        <div className="dish-media-overlay">
          <div className="dish-name">{item.name}</div>
          <span className={`badge ${item.available ? "available" : "soldout"}`}>
            {item.available ? (
              <>
                <Star size={11} fill="#ffffff" /> Available
              </>
            ) : (
              "Sold Out"
            )}
          </span>
        </div>
      </div>

      <div className="dish-body">
        <div className="dish-meta">
          <span className="dish-cat">
            {item.category} • #{item.id}
          </span>
          <span className="dish-price">₹{Number(item.price).toFixed(2)}</span>
        </div>

        {mode === "admin" ? (
          <>
            <div className={`dish-stock-row ${item.available ? "available" : "soldout"}`}>
              <span>{item.available ? "In Stock • Ordering Active" : "Paused • Out of Stock"}</span>
              <button
                type="button"
                className={`toggle-switch ${item.available ? "on" : "off"}`}
                onClick={handleToggle}
                disabled={toggling}
                title="Toggle availability"
                aria-label={`Toggle availability for ${item.name}`}
              >
                <span className="toggle-knob" />
              </button>
            </div>

            <div className="dish-actions">
              <button type="button" className="btn-card" onClick={() => onEdit(item)}>
                <Pencil size={14} /> Edit
              </button>
              <button type="button" className="btn-card danger" onClick={() => onDelete(item)}>
                <Trash2 size={14} /> Delete
              </button>
            </div>
          </>
        ) : cartQty > 0 ? (
          <div className="qty-stepper">
            <button
              type="button"
              className="qty-btn"
              onClick={() => onUpdateCartQty(item, cartQty - 1)}
              aria-label={`Remove one ${item.name}`}
            >
              <Minus size={16} />
            </button>
            <span className="qty-value">{cartQty}</span>
            <button
              type="button"
              className="qty-btn"
              onClick={() => onUpdateCartQty(item, cartQty + 1)}
              aria-label={`Add one more ${item.name}`}
            >
              <Plus size={16} />
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="btn-add-cart"
            disabled={!item.available}
            onClick={() => onUpdateCartQty(item, 1)}
          >
            {item.available ? (
              <>
                <Plus size={16} strokeWidth={2.8} /> ADD TO CART
              </>
            ) : (
              "Currently Sold Out"
            )}
          </button>
        )}
      </div>
    </article>
  );
}
