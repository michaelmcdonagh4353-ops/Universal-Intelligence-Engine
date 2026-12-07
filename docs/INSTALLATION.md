# Install Universal Intelligence Engine

## Requirements

- Git
- Rust and Cargo
- Access to this repository

## macOS and Linux

Clone the repository, enter its directory and run:

    bash install.sh

## Windows

From PowerShell in the repository directory:

    .\install.ps1

## Claude Code

    bash install.sh "$HOME/.claude/skills"

## Project-specific installation

    bash install.sh "$PWD/.agents/skills"

Other Agent Skills-compatible clients can use their own skill directory
as the installer argument.

## Verification

The installer runs Rust tests, builds the executable and checks that
the capability registry is readable.

## Current limitations

All 100 capability records are included. Only implemented capabilities
are executable. The remaining records are engineering plans.

The repository is private. Installation requires authorised access.
Client-specific skill discovery and Windows compatibility require
separate testing.
