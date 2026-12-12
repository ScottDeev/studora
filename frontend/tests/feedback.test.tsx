import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { UserMenu } from "@/components/app/user-menu";
import { FeedbackPrompt } from "@/components/feedback/feedback-prompt";

import { API, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("@/lib/firebase/auth", () => ({ signOut: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const server = setupMswServer();

/** The API asks (or doesn't), and every event and answer sent to it is kept for the test to check. */
function feedbackApi(shouldAsk: boolean, submitStatus = 201) {
  const events: string[] = [];
  const sent: unknown[] = [];
  const asked = { status: 0 };
  server.use(
    http.get(`${API}/feedback/status`, () => {
      asked.status += 1;
      return HttpResponse.json({ shouldAsk });
    }),
    http.post(`${API}/feedback/prompt`, async ({ request }) => {
      events.push(((await request.json()) as { event: string }).event);
      return new HttpResponse(null, { status: 204 });
    }),
    http.post(`${API}/feedback`, async ({ request }) => {
      sent.push(await request.json());
      return submitStatus === 201
        ? HttpResponse.json({ id: "f1" }, { status: 201 })
        : HttpResponse.json({ detail: "Boom" }, { status: submitStatus });
    }),
  );
  return { events, sent, asked };
}

async function fillForm(user: ReturnType<typeof userEvent.setup>, comment?: string) {
  await user.click(screen.getByRole("radio", { name: "4 stars" }));
  await user.click(screen.getByRole("radio", { name: "Satisfied" }));
  await user.click(screen.getByRole("radio", { name: "Maybe" }));
  if (comment) await user.type(screen.getByRole("textbox", { name: /anything else/i }), comment);
}

describe("feedback prompt", () => {
  it("stays hidden until the API says it's time", async () => {
    const { events, asked } = feedbackApi(false);
    renderWithProviders(<FeedbackPrompt />);
    await waitFor(() => expect(asked.status).toBe(1));
    expect(events).toEqual([]);
    expect(screen.queryByRole("region", { name: /how is studora/i })).not.toBeInTheDocument();
  });

  it("reports that it was shown, once, and goes away for good on Not now", async () => {
    const user = userEvent.setup();
    const { events } = feedbackApi(true);
    renderWithProviders(<FeedbackPrompt />);

    const card = await screen.findByRole("region", { name: "How is Studora working for you?" });
    await waitFor(() => expect(events).toEqual(["shown"]));
    await user.click(screen.getAllByRole("button", { name: "Not now" })[1]);

    expect(card).not.toBeInTheDocument();
    await waitFor(() => expect(events).toEqual(["shown", "dismissed"]));
  });

  it("sends the answers as a prompted reply and stops asking", async () => {
    const user = userEvent.setup();
    const { sent } = feedbackApi(true);
    renderWithProviders(<FeedbackPrompt />);

    await user.click(await screen.findByRole("button", { name: "Share feedback" }));
    const send = screen.getByRole("button", { name: "Send feedback" });
    expect(send).toBeDisabled(); // every question but the comment needs an answer
    await fillForm(user, "Love the citations");
    await user.click(send);

    await waitFor(() =>
      expect(sent).toEqual([
        {
          rating: 4,
          satisfaction: "satisfied",
          premiumInterest: "maybe",
          comment: "Love the citations",
          source: "prompt",
        },
      ]),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.queryByRole("region", { name: /how is studora/i })).not.toBeInTheDocument();
  });

  it("comes back if the form is closed without sending", async () => {
    const user = userEvent.setup();
    feedbackApi(true);
    renderWithProviders(<FeedbackPrompt />);

    await user.click(await screen.findByRole("button", { name: "Share feedback" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(await screen.findByRole("region", { name: /how is studora/i })).toBeInTheDocument();
  });
});

describe("feedback from the account menu", () => {
  it("can be sent any time, without a comment, and says so if sending fails", async () => {
    const user = userEvent.setup();
    const { sent } = feedbackApi(false, 500);
    renderWithProviders(<UserMenu />);

    await user.click(screen.getByRole("button", { name: "Account menu" }));
    await user.click(await screen.findByRole("menuitem", { name: "Send feedback" }));
    await fillForm(user);
    await user.click(screen.getByRole("button", { name: "Send feedback" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't send your feedback. Try again.");
    expect(sent).toEqual([{ rating: 4, satisfaction: "satisfied", premiumInterest: "maybe", source: "menu" }]);
    expect(screen.getByRole("dialog")).toBeInTheDocument(); // answers kept, so they can try again
  });

  it("passes axe's checks", async () => {
    const user = userEvent.setup();
    feedbackApi(false);
    renderWithProviders(<UserMenu />);
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    await user.click(await screen.findByRole("menuitem", { name: "Send feedback" }));
    await fillForm(user);

    const results = await axe.run(screen.getByRole("dialog"), { rules: { "color-contrast": { enabled: false } } });
    expect(results.violations.map((violation) => violation.id)).toEqual([]);
  });
});
