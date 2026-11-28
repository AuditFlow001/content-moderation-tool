"use client";

// Single-page shell: the landing view and the console live on one route and swap
// client-side. The hash (#console) keeps the view across refreshes and back/forward.

import { useCallback, useSyncExternalStore } from "react";
import Landing from "./Landing";
import Console from "./console/Console";

type View = "home" | "console";

function subscribe(cb: () => void) {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
}
const getView = (): View => (window.location.hash === "#console" ? "console" : "home");
const getServerView = (): View => "home";

export default function AuditFlowApp() {
  const view = useSyncExternalStore(subscribe, getView, getServerView);

  const go = useCallback((next: View) => {
    window.location.hash = next === "console" ? "console" : "";
    if (next === "home") history.replaceState(null, "", window.location.pathname);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    window.scrollTo({ top: 0 });
  }, []);

  return view === "console" ? (
    <Console onHome={() => go("home")} />
  ) : (
    <Landing onStart={() => go("console")} />
  );
}
