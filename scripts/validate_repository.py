"""Offline notebook/schema and example-policy checks. Not deployment validation."""
import ast
from pathlib import Path
import re
import sys

import nbformat
import yaml

ROOT = Path(__file__).resolve().parents[1]


def main():
    notebooks = sorted(ROOT.glob("*.ipynb"))
    assert len(notebooks) == 2, "Expected both study notebooks"
    for path in notebooks:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                ast.parse(cell.source)
                assert not any(o.output_type == "error" for o in cell.get("outputs", []))
        print(f"OK notebook schema + syntax: {path.name}")
    config = yaml.safe_load((ROOT / "Vaultwarden/docker-compose.yml").read_text(encoding="utf8"))
    services = config["services"]
    assert set(services) == {"vaultwarden", "guacamole", "guacd", "guacamole-db", "portainer"}
    for name, service in services.items():
        assert re.fullmatch(r"[^\s]+:[\d.]+@sha256:[0-9a-f]{64}", service["image"]), name
        assert "deploy" not in service
        for port in service.get("ports", []):
            assert port.startswith("127.0.0.1:"), name
        for variable, value in service.get("environment", {}).items():
            if any(word in variable for word in ("PASSWORD", "TOKEN")):
                assert variable.endswith("_FILE") and value.startswith("/run/secrets/"), name
                assert value.rsplit("/", 1)[1] in service.get("secrets", []), name
    assert "ports" not in services["guacd"] and "ports" not in services["guacamole-db"]
    assert services["guacamole"]["environment"]["LDAP_ENABLED"] == "false"
    assert services["vaultwarden"]["environment"]["SIGNUPS_ALLOWED"] == "false"
    assert services["portainer"]["profiles"] == ["management"]
    assert services["portainer"]["ports"] == ["127.0.0.1:9443:9443"]
    assert "--tlsskipverify" not in services["portainer"]["command"]
    assert config["networks"]["database"]["internal"] is True
    assert services["guacamole-db"]["environment"]["POSTGRES_USER"] == "postgres"
    assert "guac_postgres_admin_password" not in services["guacamole"]["secrets"]
    bootstrap = (ROOT / "Vaultwarden/initdb/002-create-app.sql").read_text(encoding="utf8")
    assert "NOSUPERUSER NOCREATEDB NOCREATEROLE" in bootstrap
    assert "pg_read_file('/run/secrets/guac_postgres_password')" in bootstrap
    properties = (ROOT / "Vaultwarden/guacamole.properties").read_text(encoding="utf8")
    active = [line for line in properties.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    assert active == ["enable-environment-properties: true"]
    workflow = yaml.load((ROOT / ".github/workflows/validate.yml").read_text(encoding="utf8"), Loader=yaml.BaseLoader)
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["on"]) == {"push", "pull_request"}
    for step in workflow["jobs"]["validate"]["steps"]:
        if "uses" in step:
            assert re.fullmatch(r"actions/[a-z-]+@[0-9a-f]{40}", step["uses"])
    for path in [ROOT / "README.md", ROOT / "Vaultwarden/README.md", ROOT / "docs/joinville.md"]:
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf8")):
            if not target.startswith(("https://", "http://", "#")):
                assert (path.parent / target.split("#")[0]).exists(), f"Broken link: {path.name} -> {target}"
    print("OK example security policy + local documentation links")
    print("Not performed by this validator: Docker/Compose CLI, deployment, live API, TLS, LDAP, restore")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, ValueError) as exc:
        sys.exit(f"Validation failed: {exc}")
