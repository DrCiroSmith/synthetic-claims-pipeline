import Nav from "@/components/Nav";
import Hero from "@/components/Hero";
import { Bento, Proof, RunIt, Footer } from "@/components/Sections";

export default function Page() {
  return (
    <>
      <Nav />
      <main id="main">
        <Hero />
        <Bento />
        <Proof />
        <RunIt />
      </main>
      <Footer />
    </>
  );
}
