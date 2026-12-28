/**
 * Improve Architecture Command Extension for Pi
 * Registers `/improve-arch` to find deepening opportunities in a codebase and propose refactors.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("improve-arch", {
    description: "Find deepening opportunities in a codebase and propose refactors",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:improve-codebase-architecture ${query}`
        : "/skill:improve-codebase-architecture Please assist with finding architecture improvements.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Improve Architecture task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
