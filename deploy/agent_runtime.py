"""Prepare the managed runtime config. Provision only with --apply after approval."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile


def deployment(args):
    return {
        "display_name": "VyaparVoice Enterprise Operations",
        "staging_bucket": args.bucket if args.bucket.startswith("gs://") else f"gs://{args.bucket}",
        "service_account": args.service_account,
        "min_instances": 0,
        "max_instances": 1,
        "container_concurrency": 2,
        "resource_limits": {"cpu": "1", "memory": "1Gi"},
        "requirements": [
            "google-adk==2.16.0", "google-genai==3.6.1", "google-auth==2.63.2",
            "httpx==0.29.0", "google-cloud-agentplatform[adk]==2.10.0",
            "cloudpickle==3.1.2", "pydantic==2.14.4",
        ],
        "env_vars": {
            "GOOGLE_GENAI_USE_VERTEXAI": "true",
            "GOOGLE_CLOUD_LOCATION": "global",
            "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": "false",
            "VYAPARVOICE_OPERATIONS_ORIGIN": args.operations_origin,
            "VYAPARVOICE_OPERATIONS_TOKEN": {"secret": "vyaparvoice-ops-token", "version": args.secret_version},
        },
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("project", "bucket", "service-account", "operations-origin", "secret-version"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    config = deployment(args)
    if not args.apply:
        print(json.dumps(config, indent=2))
        return
    import agentplatform
    from agentplatform.frameworks.adk import AdkApp

    backend = Path(__file__).resolve().parents[1] / "backend"
    sys.path.insert(0, str(backend))
    from enterprise_agent.agent import root_agent

    client = agentplatform.Client(project=args.project, location="asia-south1")
    with tempfile.TemporaryDirectory() as workspace:
        package = Path(workspace) / "enterprise_agent"
        package.mkdir()
        for path in ("__init__.py", "agent.py"):
            shutil.copy(backend / "enterprise_agent" / path, package / path)
        # The SDK preserves archive member paths. Stage the package at the import root.
        previous_directory = Path.cwd()
        try:
            os.chdir(workspace)
            runtime = client.runtimes.create(
                agent=AdkApp(agent=root_agent),
                config={**config, "extra_packages": ["enterprise_agent"]},
            )
        finally:
            os.chdir(previous_directory)
        print(runtime.api_resource.name)


if __name__ == "__main__":
    main()
