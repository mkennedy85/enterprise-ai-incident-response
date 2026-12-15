"""Render Lightsail user data from allowlisted synthetic demo inputs."""
import argparse
import base64
import lzma
import hashlib
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import textwrap

REPO = Path(__file__).resolve().parents[1]
ASSET_REVISION = "6ae5ca4e1434edd56c4a81df81e5f3128fc2b55c"
ASSET_ORIGIN = "https://raw.githubusercontent.com/mkennedy85/enterprise-ai-incident-response"
MANIFEST = (
    "incident_tracker.py", "bedrock_demo_client.py", "incident_agent/__init__.py", "incident_agent/client.py",
    "incident_agent/engine.py", "data/incidents.json", "manifest.json",
    "config/settings.json", "config/response_schema.json", "prompts/investigator-v1.txt",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new directory for user data and separate credential")
    args = parser.parse_args()
    htpasswd = shutil.which("htpasswd") or "/usr/sbin/htpasswd"
    password = secrets.token_urlsafe(24)
    result = subprocess.run([htpasswd, "-niB", "-C", "10", "demo"], input=password + "\n",
                            text=True, capture_output=True, check=True).stdout.strip()
    if not re.fullmatch(r"demo:\$2[aby]\$10\$[./A-Za-z0-9]{53}", result):
        raise ValueError("Unexpected bcrypt htpasswd format")

    statements = []
    for name in MANIFEST:
        local = REPO / name
        statements.append(f"install -d -m 0755 /opt/sre-tracker/{Path(name).parent}")
        body = local.read_bytes()
        pinned = subprocess.run(["git", "-C", str(REPO), "show", f"{ASSET_REVISION}:{name}"],
                                capture_output=True, check=False)
        if pinned.returncode or pinned.stdout != body:
            text = local.read_text()
            terminator = "SRE_DEMO_FILE_END"
            if terminator in text.splitlines():
                raise ValueError(f"Unsafe file sentinel in {name}")
            statements.append(f"cat >/opt/sre-tracker/{name} <<'{terminator}'\n{text.rstrip()}\n{terminator}")
        else:
            upstream = f"{ASSET_ORIGIN}/{ASSET_REVISION}"
            destination = f"/opt/sre-tracker/{name}"
            digest = hashlib.sha256(body).hexdigest()
            statements.append(f"curl -fsS --retry 3 --max-time 30 '{upstream}/{name}' -o '{destination}'")
            statements.append(f"printf '%s  %s\\n' '{digest}' '{destination}' | sha256sum -c -")
        statements.append(f"chmod 0644 /opt/sre-tracker/{name}")
    template = (REPO / "deploy/lightsail-bootstrap.sh.in").read_text()
    script = template.replace("@@PAYLOAD@@", "\n".join(statements))
    script = script.replace("@@HTPASSWD@@", result)
    if "@@" in script or password in script:
        raise ValueError("Invalid launch script; check placeholders and credential separation")
    compressed = base64.b64encode(lzma.compress(script.encode(), preset=9)).decode()
    outer = "#!/bin/sh\n/bin/bash -e -o pipefail -s <<'SRE_BASH_BOOTSTRAP'\nbase64 -d <<'BOOTSTRAP' | /usr/bin/python3 -c 'import lzma,sys;sys.stdout.buffer.write(lzma.decompress(sys.stdin.buffer.read()))' | /bin/bash\n"
    script = outer + "\n".join(textwrap.wrap(compressed, 76)) + "\nBOOTSTRAP\nSRE_BASH_BOOTSTRAP\n"
    if len(base64.b64encode(script.encode())) > 16384:
        raise ValueError(f"Launch data exceeds the 16 KiB encoded limit. Use a Git checkout with the pinned asset revision {ASSET_REVISION} available.")
    subprocess.run(["bash", "-n"], input=lzma.decompress(base64.b64decode(compressed)).decode(),
                   text=True, check=True)
    args.directory.mkdir(mode=0o700)
    for name, contents in (("lightsail-user-data.sh", script), ("demo-password.txt", password + "\n")):
        path = args.directory / name
        path.touch(mode=0o600, exist_ok=False)
        path.write_text(contents)
    print(f"Rendered {len(script.encode())} bytes of launch data; demo password saved separately.")


if __name__ == "__main__":
    main()
