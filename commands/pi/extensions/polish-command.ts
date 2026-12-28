/**
 * Polish Command Extension for Pi
 * Registers `/polish` to get the current branch ready to merge: warn about parallel work on the same files, tidy history, rebase, run the gate. nothing is pushed.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("polish", {
    description: "Get the current branch ready to merge: warn about parallel work on the same files, tidy history, rebase, run the gate. Nothing is pushed",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:landing ${query}`
        : "/skill:landing Please assist with polishing the current branch for /land.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Polish task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
