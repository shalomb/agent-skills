/**
 * Wait, What? Command Extension for Pi
 * Registers `/wait-what` to re-pitch the last message in plain, glossary-aligned language.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("wait-what", {
    description: "Re-pitch the last message in plain, glossary-aligned language",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:wait-what ${query}`
        : "/skill:wait-what Please assist with re-explaining the last message.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Wait, What? task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
