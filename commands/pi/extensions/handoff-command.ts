/**
 * Handoff Command Extension for Pi
 * Registers `/handoff` to write a handoff document for the next session, or load one with --load.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("handoff", {
    description: "Write a handoff document for the next session, or load one with --load",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:handoff ${query}`
        : "/skill:handoff Please assist with writing a handoff document for the next agent.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Handoff task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
