/**
 * Retrospective Command Extension for Pi
 * Registers `/retro` to run a retrospective on a session and propose environment improvements.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("retro", {
    description: "Run a retrospective on a session and propose environment improvements",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:retro ${query}`
        : "/skill:retro Please assist with running a retrospective on the coding session.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Retrospective task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
