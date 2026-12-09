# Running MCP in a container

Build from the repository root with Docker:

```sh
docker build -f packaging/mcp.Dockerfile -t uie-mcp .
```

For Linux or macOS, replace the source directory below with a folder containing only the files you intend to inspect. The unprivileged container account must be able to read them.

```sh
docker run --rm -i --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --memory 256m --cpus 1 --pids-limit 32 \
  --mount type=bind,src=/absolute/path/to/samples,dst=/data,readonly \
  uie-mcp
```

Use this command as the stdio transport in your MCP client. Pass paths under
`/data` to file tools. The process runs as UID 65532. The runtime limits apply
only to this deployment. The ordinary host installation still relies on its
workspace checks. Do not mount credentials, your home folder, or the Docker
socket. Operations that require temporary storage may fail in read-only mode.
