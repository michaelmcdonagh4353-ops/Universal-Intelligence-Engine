# Universal Intelligence Engine

A unified Rust-based engineering platform with 100 registered capabilities.

## Current functionality

- CLI capability registry.
- File Genome: basic signature-based file identification.
- Automated Rust tests.
- Cross-platform CI configuration.

## Usage

    cargo run -- list
    cargo run -- identify README.md
    cargo test

See [the complete catalogue](docs/CATALOGUE.md).

## Implementation status

File Genome has an initial implementation. The other 99 capabilities
are registered proposals, not completed implementations.
File signature recognition is not full structural validation.

The desktop GUI, MCP server, plugin runtime and permission enforcement
remain future implementation milestones.

## Install as an AI skill

Universal Intelligence Engine supports the Agent Skills directory format.

    bash install.sh

Windows:

    .\install.ps1

See [installation documentation](docs/INSTALLATION.md).

The skill includes the complete capability catalogue and currently
implemented Rust functionality.
