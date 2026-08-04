// Client-mount detection without `useEffect` + `setState` (React 19 /
// react-hooks discourages cascading renders from sync setState in effects).
// `useSyncExternalStore` with a no-op subscribe returns `false` on the
// server snapshot and `true` on the client — same hydration-safe behavior
// as the old `hasMounted` effect pattern used by Header / RequireAuth /
// GuestOnly.
import { useSyncExternalStore } from "react";

function subscribe(): () => void {
  return () => {};
}

function getClientSnapshot(): boolean {
  return true;
}

function getServerSnapshot(): boolean {
  return false;
}

export function useHasMounted(): boolean {
  return useSyncExternalStore(subscribe, getClientSnapshot, getServerSnapshot);
}
