import type { BotPlatform } from "@/config/botPlatforms";

export {
  LINKED_ACCOUNTS_SETTINGS_PATH,
  NOTIFICATIONS_SETTINGS_PATH,
} from "@shared/constants/routes";

interface LinkedPlatformDetails {
  description: string;
  connectedDescription: string;
  premium?: boolean;
  requiresPhone?: boolean;
  /** The linked account has a DM chat the web app can open. */
  chat?: boolean;
}

export const LINKED_PLATFORM_DETAILS: Record<
  BotPlatform,
  LinkedPlatformDetails
> = {
  telegram: {
    description: "Chat with harijiPA on Telegram",
    connectedDescription: "Message your bot on Telegram to chat with harijiPA",
    chat: true,
  },
  whatsapp: {
    description: "Connect harijiPA to WhatsApp (Beta)",
    connectedDescription: "Message harijiPA on WhatsApp",
    chat: true,
  },
  imessage: {
    description: "Text harijiPA over iMessage (Pro)",
    connectedDescription: "Message harijiPA from your iPhone or Mac",
    premium: true,
    requiresPhone: true,
    chat: true,
  },
  slack: {
    description: "Bring harijiPA into your Slack workspace",
    connectedDescription: "Use /gaia in Slack to chat with harijiPA",
  },
  discord: {
    description: "Use harijiPA directly from Discord servers and DMs",
    connectedDescription: "Use /gaia in Discord to chat with harijiPA",
  },
};
