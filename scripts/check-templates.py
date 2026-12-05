"""Fill the deploy workflow templates with sample values and check that each parses as a workflow."""

import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

BUILD = "\n".join(
    [
        '          docker build -t "ghcr.io/owner/repo:$TAG" -f \'Dockerfile\''
        ' --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" .',
        '          docker push "ghcr.io/owner/repo:$TAG"',
    ]
)

SAMPLES = {
    "templates/coolify-release.yml": {
        "__RUNS_ON__": "[self-hosted]",
        "__SERVER_UUID__": "server1",
        # The placeholder sits at column 0; the filled lines carry their own indentation.
        "__BUILD__": BUILD,
        "__APPLICATIONS__": "app1 app2",
    },
    "templates/cloudflare-workers.yml": {
        "__RUNS_ON__": "ubuntu-latest",
    },
}

failed = False
for path, values in SAMPLES.items():
    text = (ROOT / path).read_text()
    for placeholder, value in values.items():
        if text.count(placeholder) != 1:
            print(f"{path}: expected {placeholder} exactly once, found {text.count(placeholder)}")
            failed = True
        text = text.replace(placeholder, value)
    if "__" in text.replace("${{", ""):
        leftover = [line for line in text.splitlines() if "__" in line]
        print(f"{path}: unfilled placeholder: {leftover}")
        failed = True
    try:
        workflow = yaml.safe_load(text)
        assert workflow["jobs"], "no jobs"
        # PyYAML reads the `on:` key as the boolean True.
        assert "workflow_dispatch" in (workflow.get("on") or workflow.get(True)), "no workflow_dispatch trigger"
        print(f"{path}: ok")
    except Exception as error:  # noqa: BLE001 - report every template, then fail
        print(f"{path}: {error}")
        failed = True

sys.exit(1 if failed else 0)
