#!/usr/bin/env python3
"""Turns the body of a "New client site" issue form into the client.json that infra-template reads.

An issue form renders as `### Label` sections; checkboxes as `- [x] text` / `- [ ] text`. The body is untrusted text (it comes
from an issue), so it is only parsed here, never executed or interpolated into a shell; infra-template validates every field."""

from __future__ import annotations

import json
import re
import sys

NO_RESPONSE = "_No response_"
# The rule infra-template's spec.validate() applies to the name (repo, Vercel and Neon project names).
NAME_RE = re.compile(r"^[a-z0-9-]{1,40}$")


def normalize_name(raw: str) -> str:
    """'Video Machine ' -> 'video-machine'. Case and spacing only; anything else is left for validation to reject."""
    return re.sub(r"[\s_]+", "-", raw.strip()).lower()


def sections(body: str) -> dict[str, str]:
    out: dict[str, str] = {}
    label = None
    lines: list[str] = []
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("### "):
            if label is not None:
                out[label] = "\n".join(lines).strip()
            label, lines = line[4:].strip(), []
        elif label is not None:
            lines.append(line)
    if label is not None:
        out[label] = "\n".join(lines).strip()
    return {k: ("" if v == NO_RESPONSE else v) for k, v in out.items()}


def ticked(section: str, text: str) -> bool:
    for line in section.splitlines():
        line = line.strip()
        if line.lower().startswith("- [x]") and text.lower() in line.lower():
            return True
    return False


def parse(body: str) -> tuple[dict, bool]:
    """Returns (spec dict, dry_run). A missing toggle section means "keep the default" (on)."""
    s = sections(body)
    toggles = s.get("Site options (site.config toggles)", "")
    options = s.get("Run options", "")
    spec = {
        "name": normalize_name(s.get("Repo name") or s.get("Client name", "")),  # "Client name" until 2026-12-14
        "domain": s.get("Domain", "").lower(),
        "site_name": s.get("Site name", ""),
        "template": s.get("Frontend template", "") or "ciuc123/frontend-base",
        "owner_email": s.get("Owner email", ""),
        "admin_emails": s.get("Owner email", ""),
        "admin_enabled": ticked(toggles, "Owner dashboard") if toggles else True,
        "accounts_enabled": ticked(toggles, "Visitor accounts") if toggles else True,
        "proxy_after_verify": ticked(options, "Cloudflare proxy"),
        "dev_enabled": ticked(options, "Dev version"),
    }
    return {k: v for k, v in spec.items() if v != ""}, ticked(options, "Dry run")


def main() -> int:
    body = sys.stdin.read()
    spec, dry_run = parse(body)
    if not spec.get("name") or not spec.get("domain"):
        print("The issue needs a repo name and a domain.", file=sys.stderr)
        return 1
    if not NAME_RE.match(spec["name"]):
        print(
            f"Repo name {spec['name']!r} is not valid: use lowercase letters, digits and hyphens, at most 40"
            " characters (for example acme-shop). Nothing was created. Open a new issue with a valid name.",
            file=sys.stderr,
        )
        return 1
    json.dump(spec, open(sys.argv[1], "w"), indent=2)
    print("dry-run" if dry_run else "real-run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
