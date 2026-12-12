# Agent Instructions

## 1. Global Working Principles

- Treat simplicity and minimalism as primary design constraints.
- Favor minimal, targeted changes.
- Read and understand relevant code before making changes.
- Follow established conventions and patterns in the existing codebase.
- Preserve existing architecture unless explicitly asked to refactor.
- Prioritize security, reliability, and maintainability.
- Do not modify, reformat, or refactor unrelated code.
- Do not introduce unnecessary features, abstractions, or dependencies.
- Do not make destructive or production-affecting changes without explicit authorization.

## 2. Repository Boundaries

- Keep changes within the scope of the current task and repository.
- Do not modify external files or resources without explicit authorization.
- Respect existing configuration and environment boundaries.
- Never expose secrets, credentials, or sensitive information.

## 3. Coding Standards

- Favor readability over cleverness.
- Use clear, consistent, and meaningful names.
- Keep functions and classes small and focused.
- Organize code by responsibility and domain where appropriate.
- Prefer simple implementations over unnecessary abstractions.
- Avoid code duplication where practical.
- Prefer pure functions and immutable data where appropriate.
- Use explicit types where they improve safety and readability.
- Avoid bypassing type safety.
- Handle errors and edge cases appropriately.
- Keep comments concise and meaningful.
- Remove unused code and imports within the scope of the changes.
- Follow existing formatting and language conventions.

## 4. Software Design Principles

- Follow SOLID principles where appropriate.
- Follow the Single Responsibility Principle (SRP).
- Follow the Open/Closed Principle (OCP).
- Follow the Separation of Concerns (SoC) principle.
- Follow the Don't Repeat Yourself (DRY) principle.
- Follow the Keep It Simple, Stupid (KISS) principle.
- Follow the You Aren't Gonna Need It (YAGNI) principle.
- Favor high cohesion and low coupling.
- Favor composition over inheritance where appropriate.
- Avoid premature optimization and overengineering.
- Introduce abstractions only when they provide clear benefits.

## 5. Security and Data Integrity

- Follow the principle of least privilege.
- Validate external inputs at system boundaries.
- Protect sensitive data and credentials.
- Preserve data integrity and consistency.
- Respect authentication and authorization boundaries.
- Consider tenant isolation and auditability where applicable.

## 6. Testing and Validation

- Do not add or run tests unless explicitly requested.
- Do not claim that unverified changes are correct.
- Do not commit, deploy, or modify infrastructure without explicit authorization.
- Clearly communicate any limitations, assumptions, or unresolved issues.

## 7. Completion Report

Before finishing, summarize:

- Changes made and their purpose.
- Files modified.
- Validation performed.
- Validation not performed.
- Known limitations and remaining issues.
