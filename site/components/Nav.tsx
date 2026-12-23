import { REPO } from "./asset";

const links = [
  { href: "#layers", label: "Layers" },
  { href: "#proof", label: "Proof" },
  { href: "#run", label: "Run it" },
];

export default function Nav() {
  return (
    <header className="sticky top-0 z-40 border-b border-rule/70 bg-cream/85 backdrop-blur-xl backdrop-saturate-150">
      <nav aria-label="Main" className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-6 md:px-10">
        <a href="#top" className="shrink-0 font-display text-lg tracking-tight">
          Claims Pipeline
        </a>
        <div className="flex items-center gap-6 md:gap-9">
          <ul className="flex gap-4 text-sm text-muted sm:gap-8">
            {links.map((l) => (
              <li key={l.href}>
                <a href={l.href} className="transition-colors hover:text-ink">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
          <a
            href={REPO}
            className="hidden rounded-full bg-ink px-5 py-2 text-sm text-cream transition-opacity hover:opacity-85 sm:inline-block"
          >
            GitHub
          </a>
        </div>
      </nav>
    </header>
  );
}
