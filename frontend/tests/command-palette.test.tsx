import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { ThemeProvider } from "next-themes";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CommandPalette } from "@/components/command/command-palette";

import { API, course, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const server = setupMswServer();

beforeEach(() => {
  push.mockClear();
  server.use(
    http.get(`${API}/courses`, () =>
      HttpResponse.json([course({ id: "bio", title: "Biology" }), course({ id: "chem", title: "Chemistry" })]),
    ),
  );
});

function renderPalette() {
  return renderWithProviders(
    <ThemeProvider attribute="class">
      <CommandPalette />
    </ThemeProvider>,
  );
}

describe("CommandPalette", () => {
  it("opens with ⌘K and jumps to a course by name", async () => {
    renderPalette();
    await userEvent.keyboard("{Meta>}k{/Meta}");
    const input = await screen.findByPlaceholderText("Search courses and actions…");
    await userEvent.type(input, "chem");
    await userEvent.click(await screen.findByRole("option", { name: /Chemistry/ }));
    expect(push).toHaveBeenCalledWith("/courses/chem");
  });

  it("opens with Ctrl+K too, and hands over to the new-course dialog", async () => {
    const { store } = renderPalette();
    await userEvent.keyboard("{Control>}k{/Control}");
    await userEvent.click(await screen.findByRole("option", { name: "New course" }));
    expect(store.getState().ui).toMatchObject({ commandOpen: false, createCourseOpen: true });
  });
});
