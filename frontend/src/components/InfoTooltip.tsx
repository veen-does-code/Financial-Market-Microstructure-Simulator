import { useId, useLayoutEffect, useRef, useState } from "react";

export default function InfoTooltip({ label, text }: { label: string; text: string }) {
  const id = useId();
  const anchor = useRef<HTMLSpanElement>(null);
  const popup = useRef<HTMLSpanElement>(null);
  const [openedBy, setOpenedBy] = useState<"hover" | "focus" | "press" | null>(null);
  const open = openedBy !== null;

  useLayoutEffect(() => {
    if (!open) return;
    const trigger = anchor.current!;
    const tip = popup.current!;
    function position() {
      const rect = trigger.getBoundingClientRect();
      const rightLimit = document.documentElement.clientWidth - tip.offsetWidth - 8;
      tip.style.left = Math.max(8 - rect.left, Math.min(0, rightLimit - rect.left)) + "px";
      tip.style.top = rect.bottom + tip.offsetHeight > window.innerHeight && rect.top >= tip.offsetHeight
        ? -tip.offsetHeight + "px" : "100%";
    }
    function dismissOutside(event: PointerEvent) {
      if (!trigger.contains(event.target as Node)) setOpenedBy(null);
    }
    function dismissOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpenedBy(null);
    }
    position();
    window.addEventListener("resize", position);
    window.addEventListener("scroll", position, true);
    document.addEventListener("pointerdown", dismissOutside);
    document.addEventListener("keydown", dismissOnEscape);
    return () => {
      window.removeEventListener("resize", position);
      window.removeEventListener("scroll", position, true);
      document.removeEventListener("pointerdown", dismissOutside);
      document.removeEventListener("keydown", dismissOnEscape);
    };
  }, [open, text]);

  return <span ref={anchor} className="info-tooltip"
    onPointerEnter={e => { if (e.pointerType === "mouse") setOpenedBy(mode => mode ?? "hover"); }}
    onPointerLeave={() => setOpenedBy(mode => mode === "hover" ? null : mode)}>
    <button type="button" className="term-trigger" aria-describedby={id} aria-expanded={open}
      onFocus={e => { if (e.currentTarget.matches(":focus-visible")) setOpenedBy("focus"); }}
      onBlur={() => setOpenedBy(null)}
      onClick={() => setOpenedBy(mode => mode === "press" ? null : "press")}>{label}</button>
    <span id={id} ref={popup} role="tooltip" className="info-popup" hidden={!open}>{text}</span>
  </span>;
}
