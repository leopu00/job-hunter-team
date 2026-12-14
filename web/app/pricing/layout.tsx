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
    title: "Prezzi",
    description:
      "Job Hunter Team è open source: la piattaforma è gratuita, paghi solo il provider AI che scegli (OpenAI o Claude).",
    ogTitle: "Prezzi | Job Hunter Team",
    ogDesc:
      "Piattaforma open source e gratuita. Paghi solo il provider AI.",
    crumb: "Prezzi",
  },
  en: {
    title: "Pricing",
    description:
      "Job Hunter Team is open source: the platform is free, you only pay for the AI provider you choose (OpenAI or Claude).",
    ogTitle: "Pricing | Job Hunter Team",
    ogDesc:
      "Open source and free platform. You only pay for the AI provider.",
    crumb: "Pricing",
  },
  es: {
    title: "Precios",
    description:
      "Job Hunter Team es open source: la plataforma es gratuita, solo pagas el proveedor de IA que elijas (OpenAI o Claude).",
    ogTitle: "Precios | Job Hunter Team",
    ogDesc:
      "Plataforma open source y gratuita. Solo pagas el proveedor de IA.",
    crumb: "Precios",
  },
  fr: {
    title: "Tarifs",
    description:
      "Job Hunter Team est open source : la plateforme est gratuite, vous ne payez que le fournisseur d'IA que vous choisissez (OpenAI ou Claude).",
    ogTitle: "Tarifs | Job Hunter Team",
    ogDesc:
      "Plateforme open source et gratuite. Vous ne payez que le fournisseur d'IA.",
    crumb: "Tarifs",
  },
  de: {
    title: "Preise",
    description:
      "Job Hunter Team ist Open Source: Die Plattform ist kostenlos, du zahlst nur den KI-Anbieter, den du wählst (OpenAI oder Claude).",
    ogTitle: "Preise | Job Hunter Team",
    ogDesc:
      "Open-Source- und kostenlose Plattform. Du zahlst nur den KI-Anbieter.",
    crumb: "Preise",
  },
  hu: {
    title: "Árak",
    description:
      "A Job Hunter Team nyílt forráskódú: a platform ingyenes, csak az általad választott AI-szolgáltatóért fizetsz (OpenAI vagy Claude).",
    ogTitle: "Árak | Job Hunter Team",
    ogDesc:
      "Nyílt forráskódú és ingyenes platform. Csak az AI-szolgáltatóért fizetsz.",
    crumb: "Árak",
  },
  pt: {
    title: "Preços",
    description:
      "O Job Hunter Team é open source: a plataforma é gratuita, só pagas o fornecedor de IA que escolheres (OpenAI ou Claude).",
    ogTitle: "Preços | Job Hunter Team",
    ogDesc:
      "Plataforma open source e gratuita. Só pagas o fornecedor de IA.",
    crumb: "Preços",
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

export default async function PricingLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const m = META[await getRequestLocale()];
  return (
    <>
      <BreadcrumbJsonLd items={[{ name: m.crumb, path: "/pricing" }]} />
      {children}
    </>
  );
}
