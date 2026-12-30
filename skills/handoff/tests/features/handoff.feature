Feature: Agent handoff persistence and reconciliation
  As an agent pausing or switching sessions
  I want handoff.py to save handoffs in XDG cache and reconcile git state on load
  So that context transfers cleanly without polluting the workspace or /tmp

  Scenario: Write a handoff document into the XDG cache directory
    Given a clean temporary git repository and cache directory
    When I run handoff.py write with title "Auth refactor" and todo "t-1" and skills "implement,tdd" and body "Next step: wire token refresh"
    Then the command exits with code 0
    And the printed handoff path is inside the cache directory
    And the saved handoff contains "# Handoff: Auth refactor"
    And the saved handoff contains "**Todo ids:** t-1"
    And the saved handoff contains "**Suggested skills:** implement,tdd"
    And the saved handoff contains "Next step: wire token refresh"

  Scenario: List handoffs newest first and report when empty
    Given a clean temporary git repository and cache directory
    When I run handoff.py load with no arguments
    Then the command exits with code 0
    And stdout contains "No handoffs"
    When I run handoff.py write with title "First note" and body "alpha"
    And I run handoff.py write with title "Second note" and body "beta"
    And I run handoff.py load with no arguments
    Then the command exits with code 0
    And stdout lists "second-note" before "first-note"

  Scenario: Load a handoff by index and reconcile against current git state
    Given a clean temporary git repository and cache directory
    When I run handoff.py write with title "Checkout flow" and todo "t-42" and body "Resume at payment stub"
    And I run handoff.py load with argument "1"
    Then the command exits with code 0
    And stdout contains "Resume at payment stub"
    And stdout contains "## Reconcile (recorded vs now)"
    And stdout contains "Todo ids to re-check with `todo`: t-42"

  Scenario: Load a non-existent handoff exits with code 1
    Given a clean temporary git repository and cache directory
    When I run handoff.py write with title "Existing note" and body "hello"
    And I run handoff.py load with argument "does-not-exist"
    Then the command exits with code 1
    And stderr contains "No handoff matches"

  Scenario: Write without required --title exits with code 2
    Given a clean temporary git repository and cache directory
    When I run handoff.py write without a title
    Then the command exits with code 2
