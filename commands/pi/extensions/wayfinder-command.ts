/**
 * Wayfinder Command Extension for Pi
 * Registers `/wayfinder` to chart a large piece of work as a map of decision tickets and resolve them.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("wayfinder", {
    description: "Chart a large piece of work as a map of decision tickets and resolve them",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:wayfinder ${query}`
        : "/skill:wayfinder Please assist with charting a large piece of work.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Wayfinder task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
