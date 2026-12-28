/**
 * Scaffold Command Extension for Pi
 * Registers `/scaffold` to apply the declarative-repository spec to a repo at a compliance level (default l1).
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("scaffold", {
    description: "Apply the declarative-repository spec to a repo at a compliance level (default L1)",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:scaffold ${query}`
        : "/skill:scaffold Please assist with scaffolding a repo to the declarative-repository spec.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Scaffold task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
