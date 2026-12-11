import { describe, expect, it } from "vitest";

import { starterQuestions } from "@/components/chat/starters";
import { markCitations, pageLabel, splitGeneralKnowledge } from "@/lib/chat/citations";

const chip = (n: number) => `<cite-ref n="${n}"></cite-ref>`;

describe("markCitations", () => {
  it("turns each cited number into a chip, as the backend parses them", () => {
    expect(markCitations("ATP [1].")).toBe(`ATP ${chip(1)}.`);
    expect(markCitations("Both [1, 3] agree")).toBe(`Both ${chip(1)}${chip(3)} agree`);
    expect(markCitations("Full-width 【2】 and ［4］")).toBe(`Full-width ${chip(2)} and ${chip(4)}`);
  });

  it("leaves code alone, including a fence still being streamed", () => {
    expect(markCitations("Use `arr[1]` here [2]")).toBe(`Use \`arr[1]\` here ${chip(2)}`);
    expect(markCitations("See [1]\n```py\nx = a[1]\n```\nend [2]")).toBe(
      `See ${chip(1)}\n\`\`\`py\nx = a[1]\n\`\`\`\nend ${chip(2)}`,
    );
    expect(markCitations("Text [1]\n```py\nx = a[1]")).toBe(`Text ${chip(1)}\n\`\`\`py\nx = a[1]`);
  });

  it("changes nothing else in the text", () => {
    const text = "No citations, just **markdown** and [a link](https://example.com).";
    expect(markCitations(text)).toBe(text);
  });
});

describe("splitGeneralKnowledge", () => {
  it("splits at the label without changing either part", () => {
    expect(splitGeneralKnowledge("ATP [1].\n\nFrom general knowledge: it's also in bacteria.")).toEqual([
      "ATP [1].",
      "From general knowledge: it's also in bacteria.",
    ]);
  });

  it("matches the label in any case, like the backend", () => {
    expect(splitGeneralKnowledge("from General Knowledge: x")[1]).toBe("from General Knowledge: x");
    expect(splitGeneralKnowledge("Only materials [1].")).toEqual(["Only materials [1].", ""]);
  });
});

describe("pageLabel", () => {
  it("uses p. for one page and pp. for a range", () => {
    expect(pageLabel(11, 11)).toBe("p. 11");
    expect(pageLabel(11, 13)).toBe("pp. 11–13");
  });
});

describe("starterQuestions", () => {
  it("names a real document, without the extension", () => {
    expect(starterQuestions("bio_ch4_cells.pdf").map((starter) => starter.text)).toEqual([
      "Summarise the main ideas in bio_ch4_cells",
      "What are the key terms in bio_ch4_cells, and what do they mean?",
      "Quiz me with three questions on bio_ch4_cells",
    ]);
  });
});
