Feature: Scaffold declarative-repository layout
  As an engineer adopting the declarative-repository spec
  I want scaffold.py to create the level files and optional ATDD directories safely
  So that new and brownfield repos get consistent knowledge planes without overwriting existing files

  Scenario: Scaffold an L1 repository with briefs template
    Given an empty target repository directory
    When I run scaffold.py with level "L1" and name "billing-service" and role "code=src/"
    Then the command exits with code 0
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/level: "L1"'
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/role.code: "src/"'
    And the file "briefs/BR-000-template/brief.md" exists
    And the file "product/prds/PRD-001-example.md" does not exist

  Scenario: Scaffold an L0 repository with minimal manifest files
    Given an empty target repository directory
    When I run scaffold.py with level "L0" and name "tiny-lib"
    Then the command exits with code 0
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/level: "L0"'
    And the file "AGENTS.md" does not exist

  Scenario: Scaffold with --with-atdd creates 4-layer directories and pre-fills roles
    Given an empty target repository directory
    When I run scaffold.py with level "L1" and name "orders-api" and flag "--with-atdd"
    Then the command exits with code 0
    And the directory "tests/acceptance/specs" exists
    And the directory "tests/acceptance/dsl" exists
    And the directory "tests/acceptance/drivers" exists
    And the directory "tests/acceptance/stubs" exists
    And the directory "tests/unit" exists
    And the directory "tests/fitness" exists
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/role.scenarios: "tests/acceptance/specs/,tests/acceptance/dsl/"'
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/role.tests: "tests/unit/,tests/acceptance/drivers/,tests/acceptance/stubs/"'
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/role.fitness: "tests/fitness/"'

  Scenario: Explicit --role overrides --with-atdd defaults
    Given an empty target repository directory
    When I run scaffold.py with level "L1" and name "orders-api" and flag "--with-atdd" and role "scenarios=features/"
    Then the command exits with code 0
    And the file "catalog-info.yaml" exists and contains 'declarative-repo/role.scenarios: "features/"'

  Scenario: Re-running scaffold never overwrites existing files
    Given an empty target repository directory
    And an existing file "README.md" with content "custom readme"
    When I run scaffold.py with level "L1" and name "billing-service"
    Then the command exits with code 0
    And the file "README.md" still has content "custom readme"
    And stdout contains "skipped README.md (exists)"

  Scenario: Invalid --role argument exits with code 2
    Given an empty target repository directory
    When I run scaffold.py with level "L1" and name "billing-service" and role "missing-equals"
    Then the command exits with code 2
