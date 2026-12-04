import React, { useState } from "react";
import { Pencil, Star, Trash2, UtensilsCrossed } from "lucide-react";
import { resolveImageUrl } from "../api/menuApi";

export default function DishCard({ item, onEdit, onDelete, onToggleAvailability }) {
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
      </div>
    </article>
  );
}
