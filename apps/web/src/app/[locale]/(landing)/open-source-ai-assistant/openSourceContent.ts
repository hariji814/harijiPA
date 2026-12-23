import { SITE_URL } from "@/config/site";

export const OPEN_SOURCE_FAQS = [
  {
    question: "Is harijiPA an open source AI assistant?",
    answer:
      "Yes. harijiPA is open source under the MIT License: the complete code is public on GitHub, and you can read it, modify it, self-host it and redistribute it for personal or commercial use.",
  },
  {
    question: "Is harijiPA really free to self-host?",
    answer:
      "Yes. The MIT License lets you deploy harijiPA on your own infrastructure with one command and use it indefinitely with no software license fee, per-seat charge or expiring trial. Your costs are the server you run it on and the usage on your own LLM provider account.",
  },
  {
    question: "Can I host an AI assistant on my own server?",
    answer: `Yes. Run \`curl -fsSL ${SITE_URL}/install.sh | sh\` to install the harijiPA CLI, then \`gaia up\`. It installs Docker if it is missing and starts the web app, the API and every database in Docker on your machine or VPS. Open the address it prints, create the admin account and paste your AI provider key.`,
  },
  {
    question:
      "Is there an open source alternative to ChatGPT that manages email and calendar?",
    answer:
      "Yes. harijiPA is open source under the MIT License. You can read all of its code and self-host it for personal or commercial use, and it connects to Gmail, Outlook and Google Calendar to triage email, draft replies and manage your schedule.",
  },
  {
    question:
      "What data does self-hosted harijiPA store, and what leaves my server?",
    answer:
      "Conversations, memories, todos, workflows and files live in your own PostgreSQL, MongoDB and Redis, and memory embeddings are computed locally. Three things do leave the server: prompts go to the LLM provider whose API key you configure, connected apps like Gmail are reached through Composio with your Composio key, and analytics or error reports go out only if you add your own PostHog or Sentry keys.",
  },
  {
    question: "Can self-hosted harijiPA run a local LLM?",
    answer:
      "No. harijiPA calls a hosted model through your own API key (OpenAI or Google Gemini), so it needs an internet connection and a provider account. If your requirement is a fully offline assistant on local models, harijiPA is not the right fit today.",
  },
  {
    question: "Can I audit harijiPA's code?",
    answer:
      "Yes. The full source is on GitHub at github.com/theexperiencecompany/gaia. The backend, frontend and agent logic are all publicly readable, so you can inspect exactly how your data is processed, stored and sent to the providers you configure.",
  },
  {
    question: "What are the system requirements to self-host harijiPA?",
    answer:
      "A Linux server, macOS or Windows machine with at least 2 CPU cores, 8 GB of RAM and 10 GB of disk, plus Docker with Compose v2 (the installer sets Docker up for you on Ubuntu and Debian). You also need an API key for your LLM provider.",
  },
];

export const SELF_HOST_STEPS = [
  {
    name: "Install the harijiPA CLI",
    text: `Run \`curl -fsSL ${SITE_URL}/install.sh | sh\`. It sets up Node.js if needed and installs the \`gaia\` command.`,
  },
  {
    name: "Run gaia up",
    text: "Run `gaia up`. It installs Docker if it is missing, downloads harijiPA's setup files and images, writes the configuration, and starts every service: the API, worker, databases, and message broker. No Git needed.",
  },
  {
    name: "Finish setup in the browser",
    text: "Open the address `gaia up` prints, create the admin account, and paste your AI provider key. harijiPA is running on your server.",
  },
];
