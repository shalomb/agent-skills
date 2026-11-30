Feature: Start and package a skill
  init_skill.py scaffolds a skill that already passes the validator.
  package_skill.py zips a skill only when the validator passes.

  Scenario: A new skill passes the validator with no errors
    When I run init_skill.py "pdf-forms" in the work folder
    Then the exit code is 0
    And the folder "pdf-forms" has a SKILL.md with name "pdf-forms"
    And SKILL.md has a "Gotchas" section and a "Use when" description
    And quick_validate.py reports no errors for "pdf-forms"

  Scenario: A new skill with scripts gets passing tests for them
    When I run init_skill.py "pdf-forms" with "--with-scripts" in the work folder
    Then the folder "pdf-forms" has "scripts/example.py"
    And the folder "pdf-forms" has "tests/features/example.feature"
    And every script in "pdf-forms" has an "Exit codes:" line in its docstring
    And quick_validate.py with "--run-tests" reports no errors for "pdf-forms"

  Scenario Outline: A bad skill name is refused
    When I run init_skill.py "<name>" in the work folder
    Then the exit code is 2
    And no folder "<name>" exists

    Examples:
      | name       |
      | Bad_Name   |
      | -leading   |

  Scenario: An existing folder is not overwritten
    Given a folder "pdf-forms" exists with a file "keep.txt"
    When I run init_skill.py "pdf-forms" in the work folder
    Then the exit code is 1
    And the folder "pdf-forms" has "keep.txt"

  Scenario: A valid skill is packaged as a .skill zip
    Given I ran init_skill.py "pdf-forms" in the work folder
    When I run package_skill.py on "pdf-forms"
    Then the exit code is 0
    And "pdf-forms.skill" holds "pdf-forms/SKILL.md"

  Scenario: A skill with validator errors is not packaged
    Given I ran init_skill.py "pdf-forms" in the work folder
    And the skill "pdf-forms" has a script with no test
    When I run package_skill.py on "pdf-forms"
    Then the exit code is 1
    And no file "pdf-forms.skill" exists
