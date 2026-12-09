FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UIE_WORKSPACE=/data
COPY skills/universal-intelligence-engine/scripts/*.py /opt/uie/
WORKDIR /data
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "-c", "import sys,runpy;sys.path.insert(0,'/opt/uie');runpy.run_path('/opt/uie/mcp_server.py',run_name='__main__')"]
