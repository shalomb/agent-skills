Feature: GitHub PR helper scripts for reviewing-adversarially
  The skill ships two offline-testable scripts (pr_context.py and post_pr_review.py)
  that wrap native gh CLI calls with validated inputs and defined exit codes.

  Scenario: pr_context.py parses a PR URL with trailing path and returns linked issues, Jira keys, and failed CI jobs
    Given a fake gh CLI returning PR metadata and a failed workflow run
    When I run pr_context.py with "https://github.com/acme/widget/pull/42/files"
    Then the command exits with code 0
    And the JSON output has "owner" equal to "acme"
    And the JSON output has "number" equal to 42
    And the JSON output lists linked issue 17 and Jira key "PLAT-901"
    And the JSON output includes changed file "src/timeout.py", failed status check "tfc/plan", and 1 unresolved thread
    And the JSON output reports 1 failed CI run with failed job "unit-tests" queried by databaseId
    And the JSON output reports truncation flag "files" equal to true and ignores stale CI runs

  Scenario: pr_context.py skips gh run list for cross-repository fork PRs
    Given a fake gh CLI returning a cross-repository fork PR
    When I run pr_context.py with "acme/widget#77"
    Then the command exits with code 0
    And the JSON output has "is_cross_repository" equal to true
    And the JSON output has "failed_ci_runs" equal to 0
    And the JSON output has "ci_error" equal to null
    And the JSON output field "ci_note" mentions "fork PR"

  Scenario: pr_context.py rejects an invalid PR reference with exit code 2
    When I run pr_context.py with "not-a-pr-url"
    Then the command exits with code 2

  Scenario: pr_context.py surfaces a GitHub API failure with exit code 1
    Given a fake gh CLI that fails with status 1 and stderr "HTTP 404: Not Found"
    When I run pr_context.py with "acme/widget#999"
    Then the command exits with code 1

  Scenario: post_pr_review.py validates inline comments and supports dry-run without calling gh
    Given a verdict file and valid inline comments JSON
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "REQUEST_CHANGES"
    Then the command exits with code 0
    And the JSON output has "dry_run" equal to true
    And the JSON output has "endpoint" equal to "repos/acme/widget/pulls/42/reviews"

  Scenario: post_pr_review.py posts a review through gh api
    Given a fake gh CLI that accepts a review POST and returns review id 555
    And a verdict file and valid inline comments JSON
    When I run post_pr_review.py for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 0
    And the JSON output has "review_id" equal to 555
    And the JSON output has "inline_comment_count" equal to 1

  Scenario: post_pr_review.py rejects malformed inline comments with exit code 2
    Given a verdict file and invalid inline comments JSON
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 2

  Scenario: post_pr_review.py preserves valid multi-line inline comments in dry-run mode
    Given a verdict file and valid multi-line inline comments JSON
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 0
    And the dry-run payload preserves start_line 38 and start_side "RIGHT" on the first inline comment

  Scenario: post_pr_review.py rejects start_line equal to line with exit code 2
    Given a verdict file and inline comments with start_line equal to line
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 2
    And stderr mentions "start_line"

  Scenario: post_pr_review.py rejects start_side without start_line with exit code 2
    Given a verdict file and inline comments with start_side but no start_line
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 2
    And stderr mentions "start_side"

  Scenario: post_pr_review.py rejects invalid start_side with exit code 2
    Given a verdict file and inline comments with an invalid start_side
    When I run post_pr_review.py in dry-run mode for "acme/widget#42" with event "COMMENT"
    Then the command exits with code 2
    And stderr mentions "start_side"

  Scenario: post_pr_review.py gives an actionable hint on GitHub 422 errors with exit code 1
    Given a fake gh CLI that fails with status 1 and stderr "gh: Unprocessable Entity (HTTP 422)"
    And a verdict file and valid inline comments JSON
    When I run post_pr_review.py for "acme/widget#42" with event "APPROVE"
    Then the command exits with code 1
    And stderr mentions "422"
