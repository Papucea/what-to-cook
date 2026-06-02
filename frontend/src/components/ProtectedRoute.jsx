import { Navigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

export const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-brand-muted">
        Se încarcă...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return children;
};
