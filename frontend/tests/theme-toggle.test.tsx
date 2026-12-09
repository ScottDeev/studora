import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider } from "next-themes";
import { describe, expect, it } from "vitest";

import { ThemeToggle } from "@/components/theme-toggle";

function renderToggle() {
  render(
    <ThemeProvider attribute="class">
      <ThemeToggle />
    </ThemeProvider>,
  );
}

describe("ThemeToggle", () => {
  it("offers light, dark and system", async () => {
    renderToggle();
    await userEvent.click(screen.getByRole("button", { name: "Change theme" }));
    for (const name of ["Light", "Dark", "System"]) {
      expect(await screen.findByRole("menuitemradio", { name })).toBeInTheDocument();
    }
  });

  it("applies the dark class when Dark is picked", async () => {
    renderToggle();
    await userEvent.click(screen.getByRole("button", { name: "Change theme" }));
    await userEvent.click(await screen.findByRole("menuitemradio", { name: "Dark" }));
    expect(document.documentElement).toHaveClass("dark");
  });
});
