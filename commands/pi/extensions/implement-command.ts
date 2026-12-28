/**
 * Implement Command Extension for Pi
 * Registers `/implement` to implement a spec or ticket test-first in a worktree with signed atomic commits.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("implement", {
    description: "Implement a spec or ticket test-first in a worktree with signed atomic commits",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:implement ${query}`
        : "/skill:implement Please assist with implementing a ticket.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Implement task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
