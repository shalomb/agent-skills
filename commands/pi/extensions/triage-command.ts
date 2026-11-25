/**
 * Triage Command Extension for Pi
 * Registers `/triage` to triage issues and backlog items using todo, jira or github labels.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("triage", {
    description: "Triage issues and backlog items using todo, Jira or GitHub labels",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:triage ${query}`
        : "/skill:triage Please assist with triaging issues.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp" });
        ctx.ui.notify("Triage task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message);
      }
    },
  });
}
