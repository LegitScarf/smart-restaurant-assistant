import React, { useState } from "react";
import { X } from "lucide-react";

export default function DeleteModal({ item, onClose, onConfirm }) {
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  const handleConfirm = async () => {
    setDeleting(true);
    setError("");
    try {
      await onConfirm(item);
      onClose();
    } catch (err) {
      setError(err.message || "Failed to delete dish.");
      setDeleting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title">Delete Menu Dish</h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {error && <div className="form-error">{error}</div>}

        <p style={{ color: "#4d4d4d", lineHeight: 1.55, fontSize: "0.94rem" }}>
          Are you sure you want to remove <strong>{item.name}</strong> (Item #{item.id} • ₹
          {Number(item.price).toFixed(2)}) from the restaurant menu?
        </p>

        <div className="modal-footer">
          <button type="button" className="btn-secondary" onClick={onClose} disabled={deleting}>
            Cancel
          </button>
          <button type="button" className="btn-danger" onClick={handleConfirm} disabled={deleting}>
            {deleting ? "Deleting..." : "Confirm Delete"}
          </button>
        </div>
      </div>
    </div>
  );
}
