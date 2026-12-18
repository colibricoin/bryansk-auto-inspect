import { useLayoutEffect } from "react";
import { useLocation } from "react-router-dom";

/** Reset page navigation without overriding links to sections. */
export default function ScrollToTop() {
  const { pathname, search, hash, key } = useLocation();

  useLayoutEffect(() => {
    const previous = window.history.scrollRestoration;
    window.history.scrollRestoration = "manual";
    return () => {
      window.history.scrollRestoration = previous;
    };
  }, []);

  useLayoutEffect(() => {
    if (hash) return;
    // "instant" bypasses the site's smooth scrolling on page changes.
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [pathname, search, hash, key]);

  return null;
}