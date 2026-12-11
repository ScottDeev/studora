"use client";

import { Info } from "lucide-react";
import { useMemo, type ComponentProps, type ReactNode } from "react";
import { Streamdown } from "streamdown";

import { CitationChip } from "@/components/chat/citation-chip";
import type { Source } from "@/lib/api/schemas";
import { markCitations, splitGeneralKnowledge } from "@/lib/chat/citations";

type Props = {
  text: string;
  sources: Source[];
  invalidCitations: number[];
  streaming: boolean;
};

function Markdown({ text, sources, invalidCitations, streaming }: Props) {
  const components = useMemo(
    () =>
      ({
        "cite-ref": ({ n }: { n?: string }) => {
          const number = Number(n);
          return (
            <CitationChip
              number={number}
              source={sources.find((source) => source.number === number)}
              invalid={invalidCitations.includes(number)}
            />
          );
        },
        a: ({ href, children }: { href?: string; children?: ReactNode }) => (
          <a
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-primary underline underline-offset-4"
          >
            {children}
          </a>
        ),
      }) as unknown as ComponentProps<typeof Streamdown>["components"],
    [sources, invalidCitations],
  );

  return (
    <Streamdown
      mode={streaming ? "streaming" : "static"}
      isAnimating={streaming}
      caret={streaming ? "circle" : undefined}
      allowedTags={{ "cite-ref": ["n"] }}
      components={components}
      className="text-[15px] leading-[1.7]"
    >
      {markCitations(text)}
    </Streamdown>
  );
}

/**
 * An answer exactly as the model wrote it. Only the presentation changes: citation markers become
 * chips, and a labelled general-knowledge part is set apart so it's never mistaken for your materials.
 */
export function AnswerBody(props: Props) {
  const [fromMaterials, general] = splitGeneralKnowledge(props.text);

  return (
    <div className="flex flex-col gap-4">
      {fromMaterials && <Markdown {...props} text={fromMaterials} streaming={props.streaming && !general} />}
      {general && (
        <div className="rounded-lg border border-general-knowledge-foreground/20 bg-general-knowledge px-4 py-3">
          <p className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-general-knowledge-foreground">
            <Info className="size-3.5" aria-hidden />
            Not from your materials
          </p>
          <Markdown {...props} text={general} />
        </div>
      )}
    </div>
  );
}
