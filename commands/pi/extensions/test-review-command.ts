/**
 * Test Suite Audit (Farley Index) Command Extension for Pi
 * Registers `/test-review` to audit and score an existing test suite against dave farley's properties of good tests.
 */
import type { ExtensionAPI } from "@mariozechner/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.registerCommand("test-review", {
    description: "Audit and score an existing test suite against Dave Farley's Properties of Good Tests",
    handler: async (args, ctx) => {
      const query = args.trim();
      const message = query
        ? `/skill:farley-tdd ${query}`
        : "/skill:farley-tdd Please assist with auditing test suite quality with the Farley Index.";

      if (!ctx.isIdle()) {
        pi.sendUserMessage(message, { deliverAs: "followUp", expandPromptTemplates: true });
        ctx.ui.notify("Test Suite Audit (Farley Index) task queued as follow-up", "info");
      } else {
        pi.sendUserMessage(message, { expandPromptTemplates: true });
      }
    },
  });
}
