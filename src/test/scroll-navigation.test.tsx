import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, useNavigate } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import ScrollToTop from "@/components/layout/ScrollToTop";

function Navigation() {
  const navigate = useNavigate();
  return <>
    <ScrollToTop />
    <button onClick={() => navigate("/prices")}>Prices</button>
    <button onClick={() => navigate("/admin/requests")}>Admin</button>
    <button onClick={() => navigate("/#reviews")}>Reviews</button>
    <button onClick={() => navigate(-1)}>Back</button>
  </>;
}

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("page scroll navigation", () => {
  it("opens initial, public, admin and history pages at the top", () => {
    const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    render(<MemoryRouter><Navigation /></MemoryRouter>);
    expect(scroll).toHaveBeenLastCalledWith({ top: 0, left: 0, behavior: "instant" });
    for (const name of ["Prices", "Admin", "Back"]) {
      scroll.mockClear();
      fireEvent.click(screen.getByRole("button", { name, exact: true }));
      expect(scroll).toHaveBeenCalledExactlyOnceWith({ top: 0, left: 0, behavior: "instant" });
    }
  });

  it("does not reset section links to the top", () => {
    const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    render(<MemoryRouter initialEntries={["/prices"]}><Navigation /></MemoryRouter>);
    scroll.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Reviews", exact: true }));
    expect(scroll).not.toHaveBeenCalled();
  });

  it("disables automatic browser restoration while mounted", () => {
    window.history.scrollRestoration = "auto";
    const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    const { unmount } = render(<MemoryRouter><ScrollToTop /></MemoryRouter>);
    expect(window.history.scrollRestoration).toBe("manual");
    unmount();
    expect(window.history.scrollRestoration).toBe("auto");
    expect(scroll).toHaveBeenCalled();
  });
});