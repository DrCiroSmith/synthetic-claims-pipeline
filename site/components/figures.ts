import page from "../figures/page.json";

/* Every number on the page comes from page.json and pmpm.json, written by
   scripts/page_numbers.py from the pipeline's tables and checked against them in CI. */

export default page;

export const count = (n: number) => n.toLocaleString("en-US");

export const money = (v: string | number) =>
  Number(v).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
