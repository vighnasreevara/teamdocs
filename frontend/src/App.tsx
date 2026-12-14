import { Component, lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { getSessionUser } from "./lib/session";
import { reportClientError } from "./lib/telemetry";
import { ToastProvider } from "./components/Toast";
import { Button, Spinner } from "./components/ui";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";

// The editor (Tiptap/ProseMirror) is the heaviest code; load it only when a document opens.
const EditorPage = lazy(() => import("./pages/EditorPage").then((m) => ({ default: m.EditorPage })));

const PageSpinner = () => (
  <div className="flex h-full items-center justify-center">
    <Spinner label="Loading" />
  </div>
);

function RequireUser({ children }: { children: (user: NonNullable<ReturnType<typeof getSessionUser>>) => ReactNode }) {
  const user = getSessionUser();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children(user)}</>;
}

class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error: Error) {
    reportClientError(error.message, { source: "react", stack: error.stack });
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
        <h1 className="text-2xl">Something went wrong</h1>
        <p className="text-sm text-ink-muted">The error was reported. Your saved work is safe.</p>
        <Button variant="primary" onClick={() => location.assign("/")}>
          Reload TeamDocs
        </Button>
      </div>
    );
  }
}

export default function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<RequireUser>{(u) => <HomePage key={u.id} user={u} />}</RequireUser>} />
            <Route
              path="/docs/:id"
              element={
                <RequireUser>
                  {(u) => (
                    <Suspense fallback={<PageSpinner />}>
                      <EditorPage key={u.id} user={u} />
                    </Suspense>
                  )}
                </RequireUser>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </ErrorBoundary>
  );
}
