"use client";

import { Search } from "lucide-react";
import { useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { Kbd, KbdGroup } from "@/components/ui/kbd";
import { useAppDispatch } from "@/lib/store";
import { setCommandOpen } from "@/lib/store/ui-slice";

const noSubscribe = () => () => {};

/** ⌘ on Apple devices, Ctrl elsewhere. Read via useSyncExternalStore so server and client renders agree. */
function useModifierLabel() {
  return useSyncExternalStore(
    noSubscribe,
    () => (/Mac|iPhone|iPad/.test(navigator.userAgent) ? "⌘" : "Ctrl"),
    () => "⌘",
  );
}

export function SearchButton() {
  const dispatch = useAppDispatch();
  const modifier = useModifierLabel();
  const open = () => dispatch(setCommandOpen(true));

  return (
    <>
      <Button
        variant="outline"
        className="hidden w-64 justify-between font-normal text-muted-foreground md:inline-flex"
        onClick={open}
      >
        <span className="inline-flex items-center gap-2">
          <Search />
          Search courses…
        </span>
        <KbdGroup>
          <Kbd>{modifier}</Kbd>
          <Kbd>K</Kbd>
        </KbdGroup>
      </Button>
      <Button variant="ghost" size="icon" className="md:hidden" aria-label="Search" onClick={open}>
        <Search />
      </Button>
    </>
  );
}
