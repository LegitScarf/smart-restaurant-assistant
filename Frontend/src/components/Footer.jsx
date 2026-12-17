import React from "react";
import { API_BASE_URL } from "../api/menuApi";

export default function Footer() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <div>
          <div className="footer-brand">CraveBite Menu Studio</div>
        </div>
        <div className="footer-links">
          <a href={`${API_BASE_URL}/docs`} target="_blank" rel="noreferrer">
            Swagger Docs (/docs)
          </a>
        </div>
      </div>
    </footer>
  );
}
