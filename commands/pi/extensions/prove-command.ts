/**
 * Prove Command Extension for Pi
 * Registers `/prove` to try to falsify a claim with the cheapest sufficient method; proven only if a check that could have failed passes.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("prove", {
    description: "Try to falsify a claim with the cheapest sufficient method; PROVEN only if a check that could have failed passes",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:prove ${query}`
        : "/skill:prove Please assist with proving or disproving a claim.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp" });
        ctx.ui.notify("Prove task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message);
      }
    },
  });
}
