/** Prefix a public file with the base path, so plain img and video tags work on GitHub Pages. */
export function asset(path: string): string {
  return `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}${path}`;
}

export const REPO = "https://github.com/DrCiroSmith/synthetic-claims-pipeline";
