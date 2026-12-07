import React, { useState } from "react";
import { Lock, X } from "lucide-react";

const ADMIN_PIN = "1234";

export default function AdminPinModal({ onClose, onSuccess }) {
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (pin.trim() === ADMIN_PIN) {
      onSuccess();
      onClose();
    } else {
      setError("Incorrect PIN. Please enter 1234 to access the Restaurant Admin portal.");
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Lock size={20} /> Restaurant Admin Access
          </h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <p style={{ color: "#686b78", fontSize: "0.88rem", marginBottom: "1rem" }}>
          Enter the 4-digit Admin PIN to manage incoming orders and the restaurant menu.
          <br />
          <strong style={{ color: "#02060c" }}>Demo PIN: 1234</strong>
        </p>

        {error && <div className="form-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="admin-pin-input">
              Admin PIN
            </label>
            <input
              id="admin-pin-input"
              type="password"
              inputMode="numeric"
              maxLength={8}
              className="form-input"
              placeholder="Enter 1234"
              value={pin}
              onChange={(e) => {
                setPin(e.target.value);
                setError("");
              }}
              autoFocus
            />
          </div>

          <div className="modal-footer">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary">
              Unlock Admin Portal
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
