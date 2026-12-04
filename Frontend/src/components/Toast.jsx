import React from "react";
import { AlertCircle, CheckCircle2 } from "lucide-react";

export default function Toast({ toast }) {
  if (!toast) return null;
  const isError = toast.type === "error";

  return (
    <div className={`toast ${isError ? "error" : ""}`} role="status">
      {isError ? <AlertCircle size={18} /> : <CheckCircle2 size={18} color="#4ade80" />}
      <span>{toast.message}</span>
    </div>
  );
}
