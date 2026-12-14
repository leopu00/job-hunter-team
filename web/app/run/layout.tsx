import type { Metadata } from "next";
import BreadcrumbJsonLd from "../components/BreadcrumbJsonLd";
import { type ServerLocale } from "@/lib/server-locale";
import { getRequestLocale } from "@/lib/request-locale";

const META: Record<
  ServerLocale,
  {
    title: string;
    description: string;
    ogTitle: string;
    ogDesc: string;
    crumb: string;
  }
> = {
  it: {
    title: "Come si avvia",
    description:
      "Configura e controlla il team dal terminale, sul tuo PC, su un computer dedicato o su una VPS.",
    ogTitle: "Come si avvia | Job Hunter Team",
    ogDesc:
      "PC, computer dedicato o VPS: scegli dove far girare la squadra e gestiscila dal terminale.",
    crumb: "Come si avvia",
  },
  en: {
    title: "How to run it",
    description:
      "Set up and control the team from the terminal, on your PC, a dedicated computer, or a VPS.",
    ogTitle: "How to run it | Job Hunter Team",
    ogDesc:
      "PC, dedicated computer or VPS: choose where the team runs and manage it from the terminal.",
    crumb: "How to run it",
  },
  es: {
    title: "Cómo se inicia",
    description:
      "Configura y controla el equipo desde el terminal, en tu PC, en un ordenador dedicado o en una VPS.",
    ogTitle: "Cómo se inicia | Job Hunter Team",
    ogDesc:
      "PC, ordenador dedicado o VPS: elige dónde funciona el equipo y gestiónalo desde el terminal.",
    crumb: "Cómo se inicia",
  },
  fr: {
    title: "Comment le lancer",
    description:
      "Configurez et pilotez l'équipe depuis le terminal, sur votre PC, un ordinateur dédié ou un VPS.",
    ogTitle: "Comment le lancer | Job Hunter Team",
    ogDesc:
      "PC, ordinateur dédié ou VPS : choisissez où l'équipe tourne et pilotez-la depuis le terminal.",
    crumb: "Comment le lancer",
  },
  de: {
    title: "So wird es gestartet",
    description:
      "Richte das Team im Terminal ein und steuere es von dort, auf deinem PC, einem dedizierten Computer oder einem VPS.",
    ogTitle: "So wird es gestartet | Job Hunter Team",
    ogDesc:
      "PC, dedizierter Computer oder VPS: Wähle, wo das Team läuft, und steuere es im Terminal.",
    crumb: "So wird es gestartet",
  },
  hu: {
    title: "Hogyan indítható",
    description:
      "A terminálból állítsd be és irányítsd a csapatot a saját gépeden, egy dedikált számítógépen vagy VPS-en.",
    ogTitle: "Hogyan indítható | Job Hunter Team",
    ogDesc:
      "Saját gép, dedikált számítógép vagy VPS: válaszd ki, hol fusson a csapat, és a terminálból kezeld.",
    crumb: "Hogyan indítható",
  },
  pt: {
    title: "Como se inicia",
    description:
      "Configura e controla a equipa a partir do terminal, no teu PC, num computador dedicado ou num VPS.",
    ogTitle: "Como se inicia | Job Hunter Team",
    ogDesc:
      "PC, computador dedicado ou VPS: escolhe onde a equipa funciona e gere-a a partir do terminal.",
    crumb: "Como se inicia",
  },
};

export async function generateMetadata(): Promise<Metadata> {
  const m = META[await getRequestLocale()];
  return {
    title: m.title,
    description: m.description,
    openGraph: { title: m.ogTitle, description: m.ogDesc },
  };
}

export default async function SetupLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const m = META[await getRequestLocale()];
  return (
    <>
      <BreadcrumbJsonLd items={[{ name: m.crumb, path: "/run" }]} />
      {children}
    </>
  );
}
