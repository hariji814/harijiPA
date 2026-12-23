/** What each `gaia` command does, in words a first-time self-hoster reads. */
export const CLI_COMMAND_DESCRIPTIONS = {
  up: "Install harijiPA and start it (or resume an earlier run)",
  status: "Show whether harijiPA is running and healthy",
  stop: "Stop harijiPA (your data is kept)",
  start: "Start harijiPA again after 'gaia stop'",
  update: "Move harijiPA to a newer release (keeps your data and settings)",
  doctor: "Find problems with your install and how to fix them",
  logs: "Show harijiPA's logs as they happen",
  bots: "Connect harijiPA to Telegram, Discord or Slack",
  connect: "Import browser logins so harijiPA's browser stays signed in",
  bridge: "Let harijiPA use tools and files on this computer",
  backup: "Save harijiPA's data and settings to a folder",
  restore: "Bring back harijiPA's data and settings from a backup",
  uninstall: "Remove harijiPA from this computer (asks before deleting your data)",
  init: "Set up a development copy of harijiPA from scratch",
  setup: "Configure an existing development copy",
  dev: "Run harijiPA from source with live reload",
} as const;

/** The canonical way to install the `gaia` CLI, per package manager. */
export const CLI_INSTALL_COMMANDS = {
  npm: "npm install -g @heygaia/cli",
  pnpm: "pnpm add -g @heygaia/cli",
  bun: "bun add -g @heygaia/cli",
} as const;
