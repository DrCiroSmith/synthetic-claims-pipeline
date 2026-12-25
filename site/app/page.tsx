import Hero from "@/components/Hero";
import Story from "@/components/Story";
import Walk from "@/components/Walk";
import Costs from "@/components/Costs";
import Engineers from "@/components/Engineers";
import Film from "@/components/Film";

export default function Page() {
  return (
    <>
      <main id="main">
        <Hero />
        <Story />
        <Walk />
        <Costs />
        <Engineers />
        <Film />
      </main>
      <footer>
        <p>Built by Roi Castrellon. All data is synthetic. No real patient information.</p>
        <ul>
          <li>
            <a href="https://github.com/DrCiroSmith">GitHub</a>
          </li>
          <li>
            <a href="https://www.linkedin.com/in/roicast">LinkedIn</a>
          </li>
        </ul>
      </footer>
    </>
  );
}
