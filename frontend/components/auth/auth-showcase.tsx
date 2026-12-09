import { FileText } from "lucide-react";

function Cite({ n }: { n: number }) {
  return (
    <span className="mx-0.5 inline-grid size-5 place-items-center rounded-full bg-primary/10 align-[0.1em] font-mono text-[11px] font-medium text-primary">
      {n}
    </span>
  );
}

/** The quiet product panel beside the sign-in form: what a cited answer looks like. */
export function AuthShowcase() {
  return (
    <div className="flex w-full max-w-md flex-col gap-10">
      <figure aria-hidden className="flex flex-col gap-4 rounded-2xl border bg-card p-6 shadow-sm">
        <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Biology 101</p>

        <p className="self-end rounded-2xl rounded-br-md bg-muted px-4 py-2.5 text-sm">
          What does the mitochondrion do?
        </p>

        <p className="text-[15px] leading-relaxed">
          It makes most of the cell&apos;s ATP through cellular respiration
          <Cite n={1} />. Its inner membrane folds into cristae, which gives that work more surface area
          <Cite n={2} />.
        </p>

        <div className="flex flex-wrap gap-2 border-t pt-4">
          {[
            { n: 1, page: 11 },
            { n: 2, page: 12 },
          ].map(({ n, page }) => (
            <span
              key={n}
              className="inline-flex items-center gap-2 rounded-lg border bg-background px-2.5 py-1.5 text-xs text-muted-foreground"
            >
              <span className="font-mono text-primary">{n}</span>
              <FileText className="size-3.5" />
              bio_ch4_cells.pdf
              <span className="font-mono">p. {page}</span>
            </span>
          ))}
        </div>
      </figure>

      <p className="text-xl font-medium tracking-tight text-balance">
        Answers from your own course materials, with the page they came from.
      </p>
    </div>
  );
}
