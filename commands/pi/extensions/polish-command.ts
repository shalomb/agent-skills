/**
 * Polish and land Command Extension for Pi
 * Registers `/polish` to land the current work on main (local merge, or pr once ci is green), push, then clean up its branches and worktrees.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("polish", {
    description: "Land the current work on main (local merge, or PR once CI is green), push, then clean up its branches and worktrees",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:branch-doctor ${query}`
        : "/skill:branch-doctor Please assist with landing the current branch and its worktree.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp" });
        ctx.ui.notify("Polish and land task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message);
      }
    },
  });
}
