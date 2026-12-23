import "../../../styles/marketing.css";
import type { Metadata } from "next";
import JsonLd from "@/components/seo/JsonLd";
import {
  generateBreadcrumbSchema,
  generateFAQSchema,
  generatePageMetadata,
  generateProductSchema,
  generateWebPageSchema,
  siteConfig,
} from "@/lib/seo";
import { CLI_FAQS } from "./cliContent";
import { InstallPageClient } from "./InstallPageClient";

export const metadata: Metadata = generatePageMetadata({
  title: "Install harijiPA: Self-Host It With One Command",
  description:
    "Self-host harijiPA with one command: the installer sets up the harijiPA CLI, downloads harijiPA and starts it. Keep it running with gaia status, doctor, update and backup.",
  path: "/cli",
  keywords: [
    "harijiPA CLI",
    "Install harijiPA",
    "Self-host harijiPA",
    "Self-hosted AI assistant",
    "harijiPA installer",
    "gaia up",
    "Docker",
    "Command Line",
  ],
});

export default function InstallPage() {
  const webPageSchema = generateWebPageSchema(
    "Install harijiPA",
    "Self-host harijiPA with one command, then manage it with the harijiPA CLI",
    `${siteConfig.url}/cli`,
    [
      { name: "Home", url: siteConfig.url },
      { name: "Install", url: `${siteConfig.url}/cli` },
    ],
  );
  const breadcrumbSchema = generateBreadcrumbSchema([
    { name: "Home", url: siteConfig.url },
    { name: "Install", url: `${siteConfig.url}/cli` },
  ]);

  return (
    <>
      <JsonLd
        data={[
          webPageSchema,
          breadcrumbSchema,
          generateFAQSchema(CLI_FAQS),
          generateProductSchema(),
        ]}
      />
      <InstallPageClient />
    </>
  );
}
