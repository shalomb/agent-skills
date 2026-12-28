/**
 * Land Command Extension for Pi
 * Registers `/land` to land the current work on main (direct fast-forward for private repos you own, pr once ci is green otherwise), push, then delete only its branches and worktrees. arguments: [worktree|branch|pr number|pr url] [wait=5m|<duration>|<hh:mm>|forever].
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("land", {
    description: "Land the current work on main (direct fast-forward for private repos you own, PR once CI is green otherwise), push, then delete only its branches and worktrees. Arguments: [worktree|branch|PR number|PR URL] [wait=5m|<duration>|<HH:MM>|forever]",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:landing ${query}`
        : "/skill:landing Please assist with landing the current branch with the default 5 minute CI wait.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Land task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
