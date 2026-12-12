import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { Composer } from "@/components/chat/composer";

import { API, renderWithProviders, setupMswServer, usage } from "./utils";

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

describe("Composer's daily allowance", () => {
  it("says nothing while plenty of questions are left", async () => {
    renderComposer();
    await screen.findByText(/Free plan/);
    expect(screen.queryByText(/left today/)).not.toBeInTheDocument();
  });

  it("counts down the last few questions", async () => {
    server.use(http.get(`${API}/me/usage`, () => HttpResponse.json(usage({ chat: 27 }))));
    renderComposer();
    expect(await screen.findByText("3 questions left today")).toBeInTheDocument();
  });

  it("stops sending once today's questions are used up", async () => {
    server.use(http.get(`${API}/me/usage`, () => HttpResponse.json(usage({ chat: 30 }))));
    renderComposer();
    expect(await screen.findByText(/No questions left today\. More at/)).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox"), "What makes ATP?");
    expect(screen.getByRole("button", { name: "Send question" })).toBeDisabled();
  });
});
