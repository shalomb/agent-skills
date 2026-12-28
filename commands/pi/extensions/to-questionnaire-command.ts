/**
 * To Questionnaire Command Extension for Pi
 * Registers `/to-questionnaire` to turn a decision you cannot answer alone into a questionnaire for someone else.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("to-questionnaire", {
    description: "Turn a decision you cannot answer alone into a questionnaire for someone else",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:to-questionnaire ${query}`
        : "/skill:to-questionnaire Please assist with drafting a questionnaire.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("To Questionnaire task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
