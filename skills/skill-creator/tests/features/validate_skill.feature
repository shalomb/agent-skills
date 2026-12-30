Feature: Validate a skill against the spec and the authoring principles
  A skill author runs quick_validate.py before a commit.
  Errors fail the run. Advice fails the run only with --strict.
  A skill that ships code must ship tests for it.

  Background:
    Given a skill folder "demo-skill" with a valid SKILL.md

  Scenario: A valid skill with no code passes
    When I validate the skill
    Then the exit code is 0
    And the output has no errors

  Scenario Outline: Frontmatter that breaks the spec is an error
    Given the frontmatter field "<field>" is "<value>"
    When I validate the skill
    Then the exit code is 1
    And the output has error "<rule>"

    Examples:
      | field       | value                  | rule                 |
      | name        | Demo_Skill             | name-format          |
      | name        | other-skill            | name-matches-folder  |
      | description | Has <xml> tags         | description-format   |
      | colour      | blue                   | frontmatter-keys     |

  Scenario: A description over 1024 characters is an error
    Given the description is 1025 characters long
    When I validate the skill
    Then the output has error "description-length"

  Scenario: A SKILL.md body over 500 lines is an error
    Given the SKILL.md body has 501 lines
    When I validate the skill
    Then the output has error "body-length"

  Scenario: A link to a missing file is an error
    Given SKILL.md links to "references/missing.md"
    When I validate the skill
    Then the output has error "broken-link"

  Scenario: A reserved word in the name is advice, not an error
    Given the frontmatter field "name" is "claude-helper"
    And the folder is named "claude-helper"
    When I validate the skill
    Then the output has advice "name-reserved"
    And the output has no error "name-reserved"

  Scenario: Links and dates inside code are examples, not content
    Given SKILL.md has a code fence that links to "FORMS.md"
    And SKILL.md has inline code "before August 2025"
    When I validate the skill
    Then the output has no error "broken-link"
    And the output has no advice "dated-text"

  Scenario: Advice is reported but passes without --strict
    Given the description has no "Use when" clause
    When I validate the skill
    Then the exit code is 0
    And the output has advice "description-when"

  Scenario: Advice fails with --strict
    Given the description has no "Use when" clause
    When I validate the skill with "--strict"
    Then the exit code is 1

  Scenario: A reference that links to another reference is advised against
    Given a reference "references/a.md" that links to "b.md"
    And a reference "references/b.md" with 3 lines
    When I validate the skill
    Then the output has advice "nested-reference"

  Scenario: A reference that names a path outside the skill is not nested
    Given a reference "references/a.md" that links to "./src/GLOSSARY.md"
    When I validate the skill
    Then the output has no advice "nested-reference"

  Scenario: A long reference without a contents list is advised against
    Given a reference "references/long.md" with 120 lines
    When I validate the skill
    Then the output has advice "reference-contents"

  Scenario: Code without tests is an error
    Given a script "scripts/run.py"
    When I validate the skill
    Then the exit code is 1
    And the output has error "code-without-tests"

  Scenario: A script that no test names is an error
    Given a script "scripts/run.py"
    And a script "scripts/other.sh"
    And a test "tests/test_run.py" that names "run.py"
    When I validate the skill
    Then the output has error "script-untested" for "other.sh"
    And the output has no error "script-untested" for "run.py"

  Scenario: A Python module imported by a test counts as tested
    Given a script "scripts/client_lib.py"
    And a test "tests/test_client.py" that names "from client_lib import Client"
    When I validate the skill
    Then the output has no error "script-untested" for "client_lib.py"
    And the output has no error "code-without-tests"

  Scenario: A Python module imported via a dotted package path counts as tested
    Given a script "scripts/pkg/helper.py"
    And a test "tests/test_pkg.py" that names "from pkg.helper import run"
    When I validate the skill
    Then the output has no error "script-untested" for "helper.py"

  Scenario: A feature file counts as a test
    Given a script "scripts/run.py"
    And a test "tests/features/run.feature" that names "run.py"
    When I validate the skill
    Then the output has no error "code-without-tests"

  Scenario: Virtualenv directories under scripts are ignored
    Given a script "scripts/run.py"
    And a script "scripts/.venv/lib/site-packages/pkg.py"
    And a test "tests/test_run.py" that names "run.py"
    When I validate the skill
    Then the exit code is 0
    And the output has no error "script-untested"

  Scenario: --run-tests fails when the skill tests fail
    Given a script "scripts/run.py"
    And a failing test "tests/test_run.py" that names "run.py"
    When I validate the skill with "--run-tests"
    Then the exit code is 1
    And the output has error "tests-failed"

  Scenario: --run-tests passes when the skill tests pass
    Given a script "scripts/run.py"
    And a test "tests/test_run.py" that names "run.py"
    When I validate the skill with "--run-tests"
    Then the output has no error "tests-failed"

  Scenario: --run-tests works with a relative skill path
    Given a script "scripts/run.py"
    And a test "tests/test_run.py" that names "run.py"
    When I validate the skill by its relative path with "--run-tests"
    Then the exit code is 0
    And the output has no error "tests-failed"

  Scenario: Several skills are validated in one run
    Given a second skill folder "other-skill" with a valid SKILL.md
    When I validate both skills
    Then the exit code is 0
    And the output names "demo-skill" and "other-skill"

  Scenario: A folder without SKILL.md is a usage error
    When I validate a folder with no SKILL.md
    Then the exit code is 2
