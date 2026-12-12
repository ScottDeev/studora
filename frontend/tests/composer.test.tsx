import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { Composer } from "@/components/chat/composer";

import { API, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));

const server = setupMswServer();

function renderComposer() {
  return renderWithProviders(
    <Composer onSend={() => {}} onStop={() => {}} streaming={false} placeholder="Ask about your PDFs" />,
  );
}

describe("Composer's model note", () => {
  it("tells free users their answers come from an open-weight model", async () => {
    renderComposer();
    expect(
      await screen.findByText(/Free plan: answers by gpt-oss-20b, an open-weight model\. Check the cited pages\./),
    ).toBeInTheDocument();
  });

  it("names the premium model for premium users", async () => {
    server.use(http.get(`${API}/me`, () => HttpResponse.json({ id: "u1", tier: "premium", model: "premium-model" })));
    renderComposer();
    expect(await screen.findByText(/^Answers by premium-model\. Check the cited pages\./)).toBeInTheDocument();
  });

  it("shows the general note until the plan is known", () => {
    server.use(http.get(`${API}/me`, () => new Promise(() => {})));
    renderComposer();
    expect(screen.getByText("Answers come from your PDFs. Check the cited pages.")).toBeInTheDocument();
  });
});
