import React from "react";
import { API_BASE_URL } from "../api/menuApi";

export default function Footer() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <div>
          <div className="footer-brand">CraveBite Menu Studio</div>
          <div className="footer-meta">
            Built with React • Vite • FastAPI • Pandas • NumPy • OOP (100% Locally Hosted)
          </div>
        </div>
        <div className="footer-links">
          <a href={API_BASE_URL} target="_blank" rel="noreferrer">
            API Root (:8000)
          </a>
          <a href={`${API_BASE_URL}/docs`} target="_blank" rel="noreferrer">
            Swagger Docs (/docs)
          </a>
        </div>
      </div>
    </footer>
  );
}
