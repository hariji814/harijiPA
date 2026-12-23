import { ADVERTISED_PRO_MONTHLY_PRICE } from "@/features/pricing/advertisedPrice";

import type { FAQItem } from "./faq";

/**
 * Page-specific FAQ data for GEO optimization.
 * Adding FAQ schema to key pages boosts AI search visibility by up to 40%
 * according to Princeton GEO research.
 */

export const pricingFAQs: FAQItem[] = [
  {
    question: "What is included in harijiPA Pro?",
    answer:
      "harijiPA Pro is the one hosted plan: email automation, calendar management, task organization, workflow automation, and integrations with the tools you already use, billed monthly or yearly. There is no free hosted plan; Enterprise adds what larger teams need.",
  },
  {
    question: "How does harijiPA's pricing compare to competitors?",
    answer: `harijiPA Pro is $${ADVERTISED_PRO_MONTHLY_PRICE}/month, comparable to ChatGPT Plus ($20/month) and Motion ($19/month). Unlike these tools, harijiPA can be self-hosted free under the MIT License, and one plan combines capabilities that would otherwise require multiple subscriptions (email management, calendar AI, workflow automation, task management).`,
  },
  {
    question: "Can I self-host harijiPA for free?",
    answer:
      "Yes. harijiPA is open source under the MIT License, so personal and commercial self-hosting costs nothing beyond your own server and model API usage. Our Docker-based setup makes deployment straightforward.",
  },
];
