/**
 * Implement Spec Command Extension for Pi
 * Registers `/implement-spec` to implement a whole spec and its tickets on one integration branch.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("implement-spec", {
    description: "Implement a whole spec and its tickets on one integration branch",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:implement-spec ${query}`
        : "/skill:implement-spec Please assist with implementing a spec and its tickets.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Implement Spec task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
