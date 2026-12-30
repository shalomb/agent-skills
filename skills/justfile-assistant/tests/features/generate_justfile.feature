Feature: Generate project-aware justfile and Makefile wrapper
  As a developer adopting just
  I want generate_justfile.py to detect my project type and emit a justfile and Makefile
  So that every repository gets a consistent test ladder and standard recipes

  Scenario: Detect a Python project and generate justfile and Makefile
    Given an empty temporary project directory
    And a file "pyproject.toml" in the project directory
    When I run generate_justfile.py on the project directory
    Then the command exits with code 0
    And stdout contains "Detected project type: python"
    And the generated "justfile" contains "pytest"
    And the generated "Makefile" contains "@just test"

  Scenario: Detect a Node.js project
    Given an empty temporary project directory
    And a file "package.json" in the project directory
    When I run generate_justfile.py on the project directory
    Then the command exits with code 0
    And stdout contains "Detected project type: node"
    And the generated "justfile" contains "npm install"

  Scenario: Fallback to generic project when no marker files exist
    Given an empty temporary project directory
    When I run generate_justfile.py on the project directory
    Then the command exits with code 0
    And stdout contains "Detected project type: generic"
    And the generated "justfile" contains "test:"

  Scenario: Missing arguments exits with code 1
    Given an empty temporary project directory
    When I run generate_justfile.py with no arguments
    Then the command exits with code 1

  Scenario: Non-existent project directory exits with code 1
    Given an empty temporary project directory
    When I run generate_justfile.py on a missing directory
    Then the command exits with code 1
