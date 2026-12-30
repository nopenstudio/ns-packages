#!/usr/bin/env python3
"""Strict validator for the NopenScript static package registry (ns-packages v1).

Validates index.json, schema/index.schema.json, and all packages/*/*/manifest.json
files with zero external dependencies. Supports --verify-artifact <id> <path> to
verify real .nbl artifact SHA-256 digests against the registry.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
INDEX_NAMES = ("index.json", "index-v2.json")

RE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RE_SEMVER = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
RE_SHA256 = re.compile(r"^[0-9a-f]{64}$")
RE_MIN_API = re.compile(r"^[0-9]+(?:\.[0-9]+)?[A-Za-z]?$")
RE_POLICY = re.compile(r"^[a-z]+:[a-z0-9_-]+$")
RE_ISO_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
RE_HTTPS_URL = re.compile(r"^https://[^\s]+$")
RE_HTTPS_NBL = re.compile(r"^https://[^\s]+\.nbl$")
VALID_PROTOCOL_STATUS = {"LIVE_VERIFIED", "OFFLINE_SPEC_PENDING", "LOCAL_ONLY"}

INDEX_REQUIRED_KEYS = {
    "id",
    "name",
    "version",
    "minOsApi",
    "policies",
    "repo",
    "url",
    "sha256",
    "protocolStatus",
    "summary",
    "manifestPath",
}

MANIFEST_REQUIRED_KEYS = {
    "schema",
    "id",
    "name",
    "version",
    "minOsApi",
    "module",
    "artifact",
    "sha256",
    "repo",
    "url",
    "protocolStatus",
    "policies",
    "policyDescriptions",
    "nativeProviders",
    "summary",
    "exports",
}


def fail(msg: str):
    raise ValueError(msg)


def validate_safe_manifest_path(repo_root: Path, manifest_path: str, pkg_id: str, version: str) -> Path:
    if not isinstance(manifest_path, str) or not manifest_path:
        fail("manifestPath must be a non-empty string")
    if "\\" in manifest_path or manifest_path.startswith("/") or ".." in manifest_path.split("/"):
        fail(f"manifestPath path-traversal rejected: {manifest_path!r}")
    expected_rel = f"packages/{pkg_id}/{version}/manifest.json"
    if manifest_path != expected_rel:
        fail(f"manifestPath mismatch: got {manifest_path!r}, expected {expected_rel!r}")
    candidate = (repo_root / manifest_path).resolve()
    packages_root = (repo_root / "packages").resolve()
    try:
        candidate.relative_to(packages_root)
    except ValueError:
        fail(f"manifestPath escapes packages/ root: {manifest_path!r}")
    if not candidate.is_file():
        fail(f"manifestPath does not exist: {manifest_path}")
    return candidate


def validate_exports(exports, label: str):
    if not isinstance(exports, list) or len(exports) == 0:
        fail(f"{label}: exports must be a non-empty list")
    seen_names = set()
    seen_symbols = set()
    for i, item in enumerate(exports):
        if not isinstance(item, dict):
            fail(f"{label}: exports[{i}] must be an object")
        for key in ("name", "symbol", "kind", "params", "returns", "summary"):
            if key not in item:
                fail(f"{label}: exports[{i}] missing required key {key!r}")
        if not isinstance(item["name"], str) or not item["name"]:
            fail(f"{label}: exports[{i}].name invalid")
        if not isinstance(item["symbol"], str) or not item["symbol"]:
            fail(f"{label}: exports[{i}].symbol invalid")
        if item["kind"] not in ("fiil", "nesne"):
            fail(f"{label}: exports[{i}].kind must be 'fiil' or 'nesne'")
        if not isinstance(item["params"], list):
            fail(f"{label}: exports[{i}].params must be a list")
        for j, p in enumerate(item["params"]):
            if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not isinstance(p.get("type"), str):
                fail(f"{label}: exports[{i}].params[{j}] must have string name and type")
        if not isinstance(item["returns"], str) or not item["returns"]:
            fail(f"{label}: exports[{i}].returns invalid")
        if not isinstance(item["summary"], str) or not item["summary"]:
            fail(f"{label}: exports[{i}].summary invalid")
        if item["name"] in seen_names:
            fail(f"{label}: duplicate export name {item['name']!r}")
        if item["symbol"] in seen_symbols:
            fail(f"{label}: duplicate export symbol {item['symbol']!r}")
        seen_names.add(item["name"])
        seen_symbols.add(item["symbol"])


def validate_index_entry(entry: dict, idx: int, repo_root: Path):
    if not isinstance(entry, dict):
        fail(f"packages[{idx}] must be an object")
    keys = set(entry.keys())
    missing = INDEX_REQUIRED_KEYS - keys
    extra = keys - INDEX_REQUIRED_KEYS
    if missing:
        fail(f"packages[{idx}] missing keys: {sorted(missing)}")
    if extra:
        fail(f"packages[{idx}] unexpected keys: {sorted(extra)}")

    pkg_id = entry["id"]
    version = entry["version"]
    if not isinstance(pkg_id, str) or not RE_ID.match(pkg_id):
        fail(f"packages[{idx}].id invalid (must be lowercase/hyphen): {pkg_id!r}")
    if not isinstance(entry["name"], str) or not entry["name"].strip():
        fail(f"packages[{idx}].name invalid")
    if not isinstance(version, str) or not RE_SEMVER.match(version):
        fail(f"packages[{idx}].version invalid SemVer: {version!r}")
    if not isinstance(entry["minOsApi"], str) or not RE_MIN_API.match(entry["minOsApi"]):
        fail(f"packages[{idx}].minOsApi invalid: {entry['minOsApi']!r}")
    if not isinstance(entry["policies"], list) or len(entry["policies"]) != len(set(entry["policies"])):
        fail(f"packages[{idx}].policies must be a list of unique policy strings")
    for pol in entry["policies"]:
        if not isinstance(pol, str) or not RE_POLICY.match(pol):
            fail(f"packages[{idx}].policies invalid entry: {pol!r}")
    if not isinstance(entry["repo"], str) or not RE_HTTPS_URL.match(entry["repo"]):
        fail(f"packages[{idx}].repo must be an https:// URL: {entry['repo']!r}")
    if not isinstance(entry["url"], str) or not RE_HTTPS_NBL.match(entry["url"]):
        fail(f"packages[{idx}].url must be an https:// .nbl URL: {entry['url']!r}")
    if not isinstance(entry["sha256"], str) or not RE_SHA256.match(entry["sha256"]):
        fail(f"packages[{idx}].sha256 must be 64 lowercase hex chars: {entry['sha256']!r}")
    if entry["protocolStatus"] not in VALID_PROTOCOL_STATUS:
        fail(f"packages[{idx}].protocolStatus invalid: {entry['protocolStatus']!r}")
    if not isinstance(entry["summary"], str) or not entry["summary"].strip():
        fail(f"packages[{idx}].summary invalid")

    manifest_file = validate_safe_manifest_path(repo_root, entry["manifestPath"], pkg_id, version)
    return manifest_file


def validate_manifest(manifest_file: Path, index_entry: dict, repo_root: Path):
    label = str(manifest_file.relative_to(repo_root.resolve()))
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        fail(f"{label}: root must be an object")
    missing = MANIFEST_REQUIRED_KEYS - set(manifest.keys())
    if missing:
        fail(f"{label}: missing keys: {sorted(missing)}")
    if manifest["schema"] != 1:
        fail(f"{label}: schema must be 1")

    for field in ("id", "name", "version", "minOsApi", "sha256", "repo", "url", "protocolStatus", "policies", "summary"):
        if manifest[field] != index_entry[field]:
            fail(f"{label}: field {field!r} disagrees with index.json")

    if not isinstance(manifest["module"], str) or not manifest["module"] or " " in manifest["module"] or "." in manifest["module"]:
        fail(f"{label}: invalid module identifier {manifest['module']!r}")
    if not isinstance(manifest["artifact"], str) or not manifest["artifact"].endswith(".nbl"):
        fail(f"{label}: artifact must end with .nbl")
    if not isinstance(manifest["policyDescriptions"], dict):
        fail(f"{label}: policyDescriptions must be an object")
    for pol in manifest["policies"]:
        desc = manifest["policyDescriptions"].get(pol)
        if not isinstance(desc, str) or not desc.strip():
            fail(f"{label}: missing policyDescriptions entry for {pol!r}")
    if not isinstance(manifest["nativeProviders"], list) or not all(isinstance(p, str) and p for p in manifest["nativeProviders"]):
        fail(f"{label}: nativeProviders must be a list of non-empty strings")

    validate_exports(manifest["exports"], label)
    return manifest


def validate_index(repo_root: Path, index_name: str):
    index_path = repo_root / index_name
    if not index_path.is_file():
        fail(f"Missing {index_name}")
    index_doc = json.loads(index_path.read_text(encoding="utf-8"))
    if not isinstance(index_doc, dict):
        fail("index.json root must be an object")
    if set(index_doc.keys()) != {"schema", "updatedAt", "packages"}:
        fail(f"index.json unexpected top-level keys: {sorted(index_doc.keys())}")
    if index_doc["schema"] != 1:
        fail("index.json schema must be 1")
    if not isinstance(index_doc["updatedAt"], str) or not RE_ISO_UTC.match(index_doc["updatedAt"]):
        fail(f"index.json updatedAt invalid ISO-8601 UTC timestamp: {index_doc['updatedAt']!r}")
    packages = index_doc["packages"]
    if not isinstance(packages, list) or len(packages) == 0:
        fail("index.json packages must be a non-empty list")

    seen_pairs = set()
    indexed_manifests = set()
    entries_by_id = {}

    for i, entry in enumerate(packages):
        manifest_file = validate_index_entry(entry, i, repo_root)
        pair = (entry["id"], entry["version"])
        if pair in seen_pairs:
            fail(f"Duplicate package id+version in index.json: {pair[0]}@{pair[1]}")
        seen_pairs.add(pair)
        indexed_manifests.add(manifest_file.resolve())
        manifest = validate_manifest(manifest_file, entry, repo_root)
        entries_by_id.setdefault(entry["id"], []).append((entry, manifest))

    print(f"PASS {index_name} schema=1 packages={len(packages)} manifests={len(indexed_manifests)}")
    return entries_by_id, indexed_manifests


def validate_registry(repo_root: Path, verify_artifact=None, index_name=INDEX_NAMES[0]):
    schema_path = repo_root / "schema/index.schema.json"
    if not schema_path.is_file():
        fail("Missing schema/index.schema.json")
    schema_doc = json.loads(schema_path.read_text(encoding="utf-8"))
    if schema_doc.get("properties", {}).get("schema", {}).get("const") != 1:
        fail("schema/index.schema.json must enforce schema const == 1")

    indexes = {}
    indexed_manifests = set()
    for name in INDEX_NAMES:
        entries, manifests = validate_index(repo_root, name)
        indexes[name] = entries
        indexed_manifests.update(manifests)

    disk_manifests = {p.resolve() for p in (repo_root / "packages").glob("*/*/manifest.json")}
    orphans = disk_manifests - indexed_manifests
    if orphans:
        fail(f"Unindexed manifest files found on disk: {[str(p.relative_to(repo_root)) for p in sorted(orphans)]}")

    if verify_artifact:
        entries_by_id = indexes[index_name]
        pkg_id, artifact_str = verify_artifact
        if pkg_id not in entries_by_id:
            fail(f"--verify-artifact: package id {pkg_id!r} not found in {index_name}")
        artifact_path = Path(artifact_str).resolve()
        if not artifact_path.is_file():
            fail(f"--verify-artifact: file not found: {artifact_path}")
        actual_bytes = artifact_path.read_bytes()
        actual_sha256 = hashlib.sha256(actual_bytes).hexdigest()
        entry, manifest = entries_by_id[pkg_id][-1]
        if actual_sha256 != entry["sha256"]:
            fail(
                f"--verify-artifact SHA-256 mismatch for {pkg_id}@{entry['version']}: "
                f"file={actual_sha256} registry={entry['sha256']}"
            )
        if "sizeBytes" in manifest and manifest["sizeBytes"] != len(actual_bytes):
            fail(
                f"--verify-artifact size mismatch for {pkg_id}@{entry['version']}: "
                f"file={len(actual_bytes)} manifest={manifest['sizeBytes']}"
            )
        print(
            f"PASS artifact-verified id={pkg_id} version={entry['version']} "
            f"size={len(actual_bytes)} sha256={actual_sha256}"
        )


def main():
    parser = argparse.ArgumentParser(description="Validate NopenScript package registry (ns-packages)")
    parser.add_argument("--index", choices=INDEX_NAMES, default=INDEX_NAMES[0],
                        help="Select the catalog for --verify-artifact")
    parser.add_argument(
        "--verify-artifact",
        nargs=2,
        metavar=("PACKAGE_ID", "NBL_PATH"),
        help="Verify local .nbl artifact SHA-256 against the registry entry for PACKAGE_ID",
    )
    args = parser.parse_args()
    try:
        validate_registry(REPO_ROOT, verify_artifact=args.verify_artifact, index_name=args.index)
    except Exception as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
