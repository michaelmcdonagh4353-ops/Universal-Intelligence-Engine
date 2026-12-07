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

File Genome and thirty Python operations have bounded executable implementations. The remaining 69 capabilities are planned, not complete.
File signature recognition is not full structural validation.

The desktop GUI, MCP server, plugin runtime and permission enforcement
remain future implementation milestones.

## Engineering runtime

    python3 skills/universal-intelligence-engine/scripts/engineering_extra.py test

The Python tools are narrow functionality subsets; consult the capability registry for limitations.

## Install as an AI skill

Universal Intelligence Engine supports the Agent Skills directory format.

    bash install.sh

Windows:

    .\install.ps1

See [installation documentation](docs/INSTALLATION.md).

The skill includes the complete capability catalogue and currently
implemented Rust functionality.

## Experimental MCP stdio server

    python3 skills/universal-intelligence-engine/scripts/mcp_server.py

It exposes bounded Python operations (excluding backup writes) through the Model Context Protocol. The MCP integration has a test harness, but requires execution and compatibility validation. Use the client to restrict filesystem access to authorised paths. This is not a hardened multi-user service.

## Unified Python CLI

    python3 skills/universal-intelligence-engine/scripts/uie_tools.py status
    python3 skills/universal-intelligence-engine/scripts/uie_tools.py run 032 '[0,0,2,3]'
    python3 skills/universal-intelligence-engine/scripts/uie_tools.py test

It uses the shared 100-capability registry and exposes only the currently implemented Python operations.

## Unified CLI and scoped MCP

    python3 skills/universal-intelligence-engine/scripts/uie_tools.py status
    python3 skills/universal-intelligence-engine/scripts/uie_tools.py run 032 '[0,0,2,3]'
    python3 skills/universal-intelligence-engine/scripts/uie_tools.py test

For a local MCP client, set `UIE_WORKSPACE` to the approved project directory and start `python3 skills/universal-intelligence-engine/scripts/mcp_server.py`. File-reading MCP tools are disabled without an explicit workspace. The MCP server remains experimental and should not be exposed on an untrusted network.
