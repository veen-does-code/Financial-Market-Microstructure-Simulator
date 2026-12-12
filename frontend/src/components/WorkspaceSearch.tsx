import { useEffect, useRef, useState } from "react";

export const destinations = [
  { name: "Overview", title: "Market overview", hint: "Chart, quotes and recent trades" },
  { name: "Trading", title: "Trading desk", hint: "Place an order and review its execution" },
  { name: "Experiments", title: "Market experiments", hint: "Run a scenario and explore market metrics" },
] as const;
export type View = typeof destinations[number]["name"];

export default function WorkspaceSearch({ navigate }: { navigate: (view: View) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const matches = destinations.filter(item =>
    (item.name + item.title + item.hint).toLowerCase().includes(query.trim().toLowerCase()));
  function open() {
    setQuery("");
    dialog.current?.showModal();
    input.current?.focus();
  }
  function choose(view: View) {
    dialog.current?.close();
    navigate(view);
  }
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || dialog.current?.open ||
        (e.target instanceof HTMLElement && e.target.closest("input,textarea,select,[contenteditable=true]"))) return;
      e.preventDefault();
      open();
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  return <>
    <button className="search-trigger" onClick={open}><i aria-hidden="true" className="lens" /> Search <kbd>/</kbd></button>
    <dialog ref={dialog} aria-label="Search workspace" onClick={e => { if (e.target === dialog.current) dialog.current.close(); }}>
      <div className="search-body">
        <div className="search-head"><h2>Search workspace</h2><button onClick={() => dialog.current?.close()} aria-label="Close search">×</button></div>
        <input ref={input} aria-label="Search views and tools" placeholder="Find a chart, order or scenario…" value={query} onChange={e => setQuery(e.target.value)}
          onKeyDown={e => { if (e.key === "Enter" && matches[0]) choose(matches[0].name); }} />
        {matches.map(item => <button key={item.name} className="search-result" onClick={() => choose(item.name)}><b>{item.title}</b><span>{item.hint}</span></button>)}
        {!matches.length && <p className="empty">No matching tools.</p>}
      </div>
    </dialog>
  </>;
}
