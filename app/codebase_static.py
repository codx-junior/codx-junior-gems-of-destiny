"""Bounded local evidence collection for codebase audits.

The codebase auditor never executes the project it reviews. This module walks a
local directory (an uploaded folder or a shallow repository clone), builds a
small set of deterministic metrics, redacts credential-like values, and picks
the source excerpts that are safe to put in front of the council.

Everything here is deliberately bounded: large trees are truncated and the
limits are reported in the audit record rather than hidden.
"""

from __future__ import annotations

import json
import os
import re
import stat
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .text import truncate


class CodebaseSourceError(RuntimeError):
    """The source could not be collected safely."""


MAX_EXAMINED_FILES = 12_000
MAX_SCAN_BYTES = 80_000_000
MAX_FILE_BYTES = 2_000_000
MAX_UPLOAD_FILE_BYTES = 5_000_000
MAX_EXCERPT_CHARS = 42_000
MAX_DUPLICATE_LINES = 250_000
MAX_SECRET_SIGNALS = 80

MAX_UPLOAD_FILES = 5_000
MAX_UPLOAD_BYTES = 100_000_000

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".bzr",
        ".venv",
        "venv",
        "env",
        ".env",
        "node_modules",
        "bower_components",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".parcel-cache",
        ".turbo",
        ".cache",
        "dist",
        "build",
        "out",
        "target",
        "vendor",
        "coverage",
        "htmlcov",
        ".coverage",
        ".idea",
        ".vscode",
        "Pods",
        "DerivedData",
        ".gradle",
        "bin",
        "obj",
    }
)

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".pyw": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "SCSS",
    ".less": "Less",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".c": "C",
    ".h": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".dart": "Dart",
    ".scala": "Scala",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".fish": "Shell",
    ".sql": "SQL",
    ".lua": "Lua",
    ".r": "R",
    ".tf": "Terraform",
    ".tfvars": "Terraform",
    ".json": "JSON",
    ".jsonc": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".ini": "INI",
    ".cfg": "INI",
    ".md": "Markdown",
    ".mdx": "Markdown",
    ".rst": "Text",
    ".txt": "Text",
    ".xml": "XML",
    ".gradle": "Groovy",
    ".groovy": "Groovy",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".erl": "Erlang",
    ".hs": "Haskell",
    ".clj": "Clojure",
    ".proto": "Protocol Buffers",
    ".graphql": "GraphQL",
    ".gql": "GraphQL",
}

LANGUAGE_BY_NAME: dict[str, str] = {
    "dockerfile": "Dockerfile",
    "containerfile": "Dockerfile",
    "makefile": "Makefile",
    "gnumakefile": "Makefile",
    "procfile": "Procfile",
    "gemfile": "Ruby",
    "rakefile": "Ruby",
    "podfile": "Ruby",
    "justfile": "Just",
    "brewfile": "Ruby",
}

# Languages that describe executable/configuration content rather than prose.
SOURCE_LANGUAGES: frozenset[str] = frozenset(
    {
        "Python",
        "JavaScript",
        "TypeScript",
        "Vue",
        "Svelte",
        "HTML",
        "CSS",
        "SCSS",
        "Less",
        "Go",
        "Rust",
        "Java",
        "Kotlin",
        "C",
        "C++",
        "C#",
        "Ruby",
        "PHP",
        "Swift",
        "Dart",
        "Scala",
        "Shell",
        "SQL",
        "Lua",
        "R",
        "Terraform",
        "Dockerfile",
        "Makefile",
        "Groovy",
        "Elixir",
        "Erlang",
        "Haskell",
        "Clojure",
        "Protocol Buffers",
        "GraphQL",
    }
)

DOC_LANGUAGES: frozenset[str] = frozenset({"Markdown", "Text", "RST"})

MANIFEST_NAMES: frozenset[str] = frozenset(
    {
        "package.json",
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "pipfile",
        "cargo.toml",
        "go.mod",
        "gemfile",
        "composer.json",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "pubspec.yaml",
        "mix.exs",
        "deno.json",
        "bunfig.toml",
    }
)

LOCKFILE_NAMES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "npm-shrinkwrap.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lock",
        "bun.lockb",
        "poetry.lock",
        "pipfile.lock",
        "uv.lock",
        "pdm.lock",
        "cargo.lock",
        "go.sum",
        "gemfile.lock",
        "composer.lock",
        "gradle.lockfile",
        "packages.lock.json",
        "pubspec.lock",
        "flake.lock",
        "package.resolved",
    }
)

CI_NAMES: frozenset[str] = frozenset(
    {
        ".gitlab-ci.yml",
        "jenkinsfile",
        ".travis.yml",
        "azure-pipelines.yml",
        "appveyor.yml",
        "bitbucket-pipelines.yml",
        "woodpecker.yml",
    }
)

CI_DIRS: tuple[str, ...] = (".github/workflows/", ".circleci/", ".buildkite/")

FORMATTER_NAMES: frozenset[str] = frozenset(
    {
        ".prettierrc",
        ".prettierrc.json",
        ".prettierrc.yml",
        ".prettierrc.yaml",
        ".prettierrc.js",
        ".prettierrc.cjs",
        "prettier.config.js",
        "prettier.config.cjs",
        "prettier.config.mjs",
        ".clang-format",
        "rustfmt.toml",
        ".stylelintrc",
        ".stylelintrc.json",
        ".editorconfig",
        "biome.json",
        "dprint.json",
    }
)

LINTER_NAMES: frozenset[str] = frozenset(
    {
        ".eslintrc",
        ".eslintrc.js",
        ".eslintrc.cjs",
        ".eslintrc.json",
        ".eslintrc.yml",
        "eslint.config.js",
        "eslint.config.mjs",
        "eslint.config.cjs",
        "eslint.config.ts",
        "ruff.toml",
        ".ruff.toml",
        ".flake8",
        ".pylintrc",
        "pylintrc",
        ".golangci.yml",
        ".golangci.yaml",
        ".rubocop.yml",
        "phpcs.xml",
        "phpstan.neon",
    }
)

TYPECHECK_NAMES: frozenset[str] = frozenset(
    {
        "mypy.ini",
        ".mypy.ini",
        "pyrightconfig.json",
        "tsconfig.json",
        ".flowconfig",
    }
)

DEPLOYMENT_NAMES: frozenset[str] = frozenset(
    {
        "dockerfile",
        "containerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
        "procfile",
        "fly.toml",
        "render.yaml",
        "vercel.json",
        "netlify.toml",
        "chart.yaml",
        "kustomization.yaml",
        "kustomization.yml",
        "serverless.yml",
        "app.yaml",
    }
)

ENTRYPOINT_NAMES: frozenset[str] = frozenset(
    {
        "main.py",
        "app.py",
        "wsgi.py",
        "asgi.py",
        "manage.py",
        "run.py",
        "__main__.py",
        "index.js",
        "index.ts",
        "index.jsx",
        "index.tsx",
        "main.js",
        "main.ts",
        "main.tsx",
        "server.js",
        "server.ts",
        "main.go",
        "main.rs",
        "program.cs",
        "application.java",
    }
)

TEST_FRAMEWORK_TOKENS: dict[str, tuple[str, ...]] = {
    "pytest": ("pytest", "import pytest", "from pytest"),
    "unittest": ("unittest", "import unittest", "from unittest"),
    "jest": ("jest", "describe(", "it(", "test("),
    "vitest": ("vitest", "from 'vitest'", 'from "vitest"'),
    "mocha": ("mocha",),
    "playwright": ("playwright", "@playwright/test"),
    "cypress": ("cypress",),
    "go test": ("testing.T", "func Test"),
    "cargo test": ("#[test]", "#[cfg(test)]"),
    "junit": ("org.junit", "@Test"),
    "rspec": ("rspec", "RSpec"),
}

JS_TEST_DEPS: frozenset[str] = frozenset(
    {
        "jest",
        "vitest",
        "mocha",
        "ava",
        "tap",
        "jasmine",
        "cypress",
        "playwright",
        "@playwright/test",
        "@testing-library/react",
        "@testing-library/vue",
        "supertest",
        "uvu",
    }
)

CONFIG_FILE_RE = re.compile(
    r"(^|/)(?:tsconfig(?:\.[^/]+)?\.json|jsconfig\.json|\.babelrc(?:\.[^/]+)?|babel\.config\.[^/]+|"
    r"webpack\.config\.[^/]+|vite\.config\.[^/]+|next\.config\.[^/]+|nuxt\.config\.[^/]+|"
    r"tailwind\.config\.[^/]+|postcss\.config\.[^/]+|rollup\.config\.[^/]+|"
    r"eslint\.config\.[^/]+|ruff\.toml|\.ruff\.toml|\.flake8|mypy\.ini|\.mypy\.ini|"
    r"pyrightconfig\.json|pytest\.ini|tox\.ini|noxfile\.py|Makefile|Justfile)$",
    re.IGNORECASE,
)

CREDENTIAL_FILE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\.env(?:\..+)?$", re.IGNORECASE),
    re.compile(r"^\.netrc$", re.IGNORECASE),
    re.compile(r"^\.npmrc$", re.IGNORECASE),
    re.compile(r"^\.pypirc$", re.IGNORECASE),
    re.compile(r"^id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?$", re.IGNORECASE),
    re.compile(r"^(?:credentials|secrets)\.(?:json|ya?ml|toml)$", re.IGNORECASE),
    re.compile(r"\.(?:pem|key|p12|pfx|jks|keystore)$", re.IGNORECASE),
    re.compile(r"^service[-_]?account.*\.json$", re.IGNORECASE),
)

CREDENTIAL_EXEMPT_SUFFIXES: tuple[str, ...] = (
    ".example",
    ".sample",
    ".template",
    ".dist",
    ".defaults",
)

# Diagnostic confidence is high for provider-shaped secrets and lower for the
# generic "secret = '...'" shape. Values are never included in the evidence.
HIGH_CONFIDENCE_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe key", re.compile(r"\b(?:sk|pk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
)

SECRET_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(api[_-]?key|apikey|secret|client[_-]?secret|password|passwd|pwd|"
    r"access[_-]?key|access[_-]?token|auth[_-]?token|refresh[_-]?token|token)\b"
    r"\s*[:=]\s*(['\"])([^'\"\n]{12,})\2"
)

SECRET_PLACEHOLDER_HINTS: tuple[str, ...] = (
    "your_",
    "your-",
    "replace",
    "changeme",
    "change-me",
    "example",
    "sample",
    "placeholder",
    "dummy",
    "fake",
    "test",
    "todo",
    "none",
    "null",
    "xxxx",
    "****",
    "abc123",
    "password",
    "secret",
    "token",
)

URL_CREDENTIAL_RE = re.compile(r"(https?://)([^/\s:@]+):([^/\s@]+)@")

COMMENT_OR_IMPORT_RE = re.compile(
    r"^\s*(?:#|//|/\*|\*|<!--|--|import\b|from\b|include\b|require\b|package\b|using\b|use\b)"
)

SERVICES_LOADED_RE = re.compile(
    r"^(?:npm|pnpm|yarn|bun|pip3?|python3?|uv|poetry|docker(?:\s+compose)?|make|go|cargo|deno|pytest|"
    r"jest|vitest|flask|uvicorn|streamlit|rails|bundle|composer|gradle|mvn|dotnet)\b",
    re.IGNORECASE,
)


def _secret_placeholder(value: str) -> bool:
    lower = value.strip().lower()
    if not lower:
        return True
    if lower.startswith(("${", "$", "{{", "<", "%(", "process.env", "os.environ", "env.")):
        return True
    if set(lower) <= {"*", "x", ".", "-", "_"}:
        return True
    return any(hint in lower for hint in SECRET_PLACEHOLDER_HINTS)


def _mask_secret_assignments(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        value = match.group(3)
        if _secret_placeholder(value):
            return match.group(0)
        quote = match.group(2)
        key = match.group(1)
        return f'{key}={quote}[REDACTED: possible secret]{quote}'

    return SECRET_ASSIGNMENT_RE.sub(replace, text)


def redact_secrets(text: str) -> str:
    """Redact high-confidence and assignment-shaped secrets from free text."""
    redacted = text
    redacted = URL_CREDENTIAL_RE.sub(r"\1[REDACTED]@", redacted)
    for label, pattern in HIGH_CONFIDENCE_SECRET_PATTERNS:
        redacted = pattern.sub(f"[REDACTED: {label}]", redacted)
    return _mask_secret_assignments(redacted)


def find_secret_signals(text: str) -> list[tuple[str, int]]:
    """Return ``(kind, line)`` pairs without ever returning the matched value."""
    signals: list[tuple[str, int]] = []
    for label, pattern in HIGH_CONFIDENCE_SECRET_PATTERNS:
        for match in pattern.finditer(text):
            signals.append((label, text.count("\n", 0, match.start()) + 1))
            if len(signals) >= MAX_SECRET_SIGNALS:
                return signals
    for match in SECRET_ASSIGNMENT_RE.finditer(text):
        if _secret_placeholder(match.group(3)):
            continue
        signals.append(("possible hard-coded secret", text.count("\n", 0, match.start()) + 1))
        if len(signals) >= MAX_SECRET_SIGNALS:
            break
    # Remove duplicates at the same line/kind while preserving order.
    unique: list[tuple[str, int]] = []
    seen: set[tuple[str, int]] = set()
    high_confidence_lines = {line for kind, line in signals if kind != "possible hard-coded secret"}
    for signal in signals:
        if signal[0] == "possible hard-coded secret" and signal[1] in high_confidence_lines:
            continue
        if signal not in seen:
            seen.add(signal)
            unique.append(signal)
    return unique


def is_credential_file(relative_path: str) -> bool:
    name = Path(relative_path).name.lower()
    if name.startswith(".env") and name.endswith(CREDENTIAL_EXEMPT_SUFFIXES):
        return False
    if name in {"env", ".env"}:
        return True
    if any(name.endswith(suffix) for suffix in CREDENTIAL_EXEMPT_SUFFIXES):
        return False
    return any(pattern.search(name) for pattern in CREDENTIAL_FILE_PATTERNS)


def is_excluded_dir(name: str) -> bool:
    return name.casefold() in {item.casefold() for item in EXCLUDED_DIRS}


def normalize_relative_path(raw: str) -> str:
    """Normalize a browser-supplied relative path; rejects traversal and absolutes."""
    value = str(raw or "").replace("\\", "/").strip()
    while value.startswith("./"):
        value = value[2:]
    if not value or value.startswith("/") or re.match(r"^[A-Za-z]:", value):
        raise CodebaseSourceError("Every uploaded file needs a valid relative path.")
    parts: list[str] = []
    for part in value.split("/"):
        if part in {"", "."}:
            continue
        if part == ".." or "\x00" in part:
            raise CodebaseSourceError("The uploaded folder contains an unsafe path.")
        parts.append(part)
    if not parts:
        raise CodebaseSourceError("The uploaded folder contains an empty path.")
    return "/".join(parts)


def _language_for(name: str) -> str:
    lowered = name.lower()
    if lowered in LANGUAGE_BY_NAME:
        return LANGUAGE_BY_NAME[lowered]
    if lowered.startswith("dockerfile."):
        return "Dockerfile"
    suffix = Path(name).suffix.lower()
    return LANGUAGE_BY_EXT.get(suffix, "Other")


def _is_test_path(relative_path: str) -> bool:
    lowered = relative_path.lower()
    parts = lowered.split("/")
    if any(part in {"test", "tests", "__tests__", "spec", "specs", "e2e", "cypress", "playwright"} for part in parts[:-1]):
        return True
    name = parts[-1]
    return bool(
        name.startswith("test_")
        or name.endswith(("_test.py", "_test.go", "_test.rs", "_test.ts", "_test.js", "_test.tsx", "_test.jsx"))
        or ".test." in name
        or ".spec." in name
        or name.endswith(("tests.cs", "test.java", "tests.java", "spec.rb", "_spec.rb"))
    )


def _is_doc_path(relative_path: str) -> bool:
    lowered = relative_path.lower()
    name = lowered.rsplit("/", 1)[-1]
    if name.startswith(("readme", "license", "licence", "contributing", "changelog", "changes", "authors", "code_of_conduct")):
        return True
    if lowered.startswith(("docs/", "doc/", "documentation/", "wiki/")):
        return True
    return name.endswith((".md", ".mdx", ".rst"))


def _is_ci_path(relative_path: str) -> bool:
    lowered = relative_path.lower()
    name = lowered.rsplit("/", 1)[-1]
    return name in CI_NAMES or any(lowered.startswith(prefix) for prefix in CI_DIRS)


def _role_for(relative_path: str, language: str) -> str:
    name = relative_path.rsplit("/", 1)[-1].lower()
    if name.startswith("readme"):
        return "readme"
    if name in MANIFEST_NAMES or (name.startswith("requirements") and name.endswith(".txt")):
        return "manifest"
    if name in LOCKFILE_NAMES:
        return "lockfile"
    if _is_ci_path(relative_path):
        return "ci"
    if name in DEPLOYMENT_NAMES:
        return "deployment"
    if _is_test_path(relative_path):
        return "test"
    if _is_doc_path(relative_path):
        return "doc"
    if CONFIG_FILE_RE.search(relative_path) or name in (FORMATTER_NAMES | LINTER_NAMES | TYPECHECK_NAMES):
        return "config"
    if language in SOURCE_LANGUAGES:
        return "source"
    return "other"


def _naming_style(name: str) -> str:
    stem = Path(name).stem
    if not stem:
        return "other"
    if re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)+", stem) or re.fullmatch(r"[a-z0-9]+", stem):
        return "snake_case"
    if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", stem):
        return "kebab-case"
    if re.fullmatch(r"[a-z][A-Za-z0-9]*", stem) and any(char.isupper() for char in stem):
        return "camelCase"
    if re.fullmatch(r"[A-Z][A-Za-z0-9]*", stem) and any(char.islower() for char in stem):
        return "PascalCase"
    return "other"


def _safe_list(values: set[str], limit: int) -> list[str]:
    return sorted(values)[:limit]


def _extract_dependency_names(lines: list[str], limit: int = 80) -> list[str]:
    names: list[str] = []
    for line in lines:
        cleaned = line.strip()
        if not cleaned or cleaned.startswith(("#", "-", "//")):
            continue
        match = re.match(r"^([A-Za-z0-9_.\-/@]+)", cleaned)
        if not match:
            continue
        name = match.group(1).strip().strip('"').strip("'")
        if name and name not in names:
            names.append(name)
        if len(names) >= limit:
            break
    return names


def _json_lead(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "![", "[!", "<", "```", "---", "===", "|")):
            continue
        if stripped.startswith(("![", "[![", "<img", "<p", "<div", "<a ")):
            continue
        if stripped.startswith(("-", "*", ">")):
            continue
        return truncate(stripped, 500)
    return ""


@dataclass
class StaticAnalysis:
    metrics: dict[str, Any]
    excerpts: list[dict[str, Any]] = field(default_factory=list)
    scanner_findings: list[dict[str, Any]] = field(default_factory=list)
    limits: list[str] = field(default_factory=list)
    sampled_files: list[dict[str, Any]] = field(default_factory=list)


def _scan_secret_signals(relative_path: str, text: str, signals: list[dict[str, Any]]) -> None:
    for kind, line in find_secret_signals(text):
        if len(signals) >= MAX_SECRET_SIGNALS:
            return
        signals.append(
            {
                "path": relative_path,
                "line": line,
                "kind": kind,
                "confidence": 0.9 if kind != "possible hard-coded secret" else 0.6,
            }
        )


def _parse_package_manifest(text: str, state: dict[str, Any]) -> None:
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return
    if not isinstance(data, dict):
        return
    if not state["project_name"]:
        state["project_name"] = truncate(data.get("name"), 120)
    if not state["project_description"]:
        state["project_description"] = truncate(data.get("description"), 500)
    scripts = data.get("scripts")
    if isinstance(scripts, dict):
        for key, value in list(scripts.items())[:30]:
            state["scripts"][str(key)] = truncate(value, 200)
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        block = data.get(key)
        if not isinstance(block, dict):
            continue
        state["dependency_count"] += len(block)
        for name in list(block.keys())[:80]:
            if name not in state["dependency_names"] and len(state["dependency_names"]) < 100:
                state["dependency_names"].append(str(name))
        for name in block:
            if str(name).lower() in JS_TEST_DEPS:
                state["test_frameworks"].add(str(name))
    if isinstance(data.get("devDependencies"), dict):
        for name in data["devDependencies"]:
            if str(name) in {"prettier", "eslint", "typescript", "vitest", "jest", "cypress", "playwright"}:
                state["tooling_hints"].add(str(name))
    engines = data.get("engines")
    if isinstance(engines, dict):
        state["runtime_hints"].update({str(k): truncate(v, 80) for k, v in list(engines.items())[:5]})


def _parse_pyproject(text: str, state: dict[str, Any]) -> None:
    try:
        data = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, TypeError):
        return
    if not isinstance(data, dict):
        return
    project = data.get("project")
    if isinstance(project, dict):
        if not state["project_name"]:
            state["project_name"] = truncate(project.get("name"), 120)
        if not state["project_description"]:
            state["project_description"] = truncate(project.get("description"), 500)
        deps = project.get("dependencies")
        if isinstance(deps, list):
            state["dependency_count"] += len(deps)
            for name in _extract_dependency_names([str(item) for item in deps]):
                if name not in state["dependency_names"] and len(state["dependency_names"]) < 100:
                    state["dependency_names"].append(name)
        optional = project.get("optional-dependencies")
        if isinstance(optional, dict):
            for group in optional.values():
                if isinstance(group, list):
                    state["dependency_count"] += len(group)
        scripts = project.get("scripts")
        if isinstance(scripts, dict):
            for key, value in list(scripts.items())[:30]:
                state["scripts"][str(key)] = truncate(value, 200)
        if "pytest" in str(optional):
            state["test_frameworks"].add("pytest")
    tool = data.get("tool")
    if isinstance(tool, dict):
        if "pytest" in tool:
            state["test_frameworks"].add("pytest")
        if "black" in tool:
            state["tooling_hints"].add("black")
        if "ruff" in tool:
            state["tooling_hints"].add("ruff")
        if "mypy" in tool or "pyright" in tool:
            state["tooling_hints"].add("type-checking")
        poetry = tool.get("poetry")
        if isinstance(poetry, dict):
            if not state["project_name"]:
                state["project_name"] = truncate(poetry.get("name"), 120)
            if not state["project_description"]:
                state["project_description"] = truncate(poetry.get("description"), 500)
            deps = poetry.get("dependencies")
            if isinstance(deps, dict):
                state["dependency_count"] += max(0, len(deps) - 1)  # exclude python itself
                for name in list(deps.keys())[:80]:
                    if name != "python" and name not in state["dependency_names"]:
                        state["dependency_names"].append(str(name))
            state["scripts"].update(
                {str(k): truncate(v, 200) for k, v in list((poetry.get("scripts") or {}).items())[:30]}
            )
    if isinstance(data.get("build-system"), dict) and "requires" in data["build-system"]:
        state["tooling_hints"].add("build-backend")


def _parse_other_manifest(name: str, text: str, state: dict[str, Any]) -> None:
    lowered = name.lower()
    if lowered == "requirements.txt" or (lowered.startswith("requirements") and lowered.endswith(".txt")):
        lines = [line for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
        state["dependency_count"] += len(lines)
        for dep in _extract_dependency_names(lines):
            if dep not in state["dependency_names"] and len(state["dependency_names"]) < 100:
                state["dependency_names"].append(dep)
        return
    if lowered == "go.mod":
        for line in text.splitlines():
            match = re.match(r"^\s*require\s+(\S+)\s+", line)
            if match:
                state["dependency_count"] += 1
                if match.group(1) not in state["dependency_names"]:
                    state["dependency_names"].append(match.group(1))
        return
    if lowered == "gemfile":
        for line in text.splitlines():
            match = re.match(r"^\s*gem\s+['\"]([^'\"]+)['\"]", line)
            if match:
                state["dependency_count"] += 1
                if match.group(1) not in state["dependency_names"]:
                    state["dependency_names"].append(match.group(1))
        return
    if lowered == "composer.json":
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return
        if isinstance(data, dict):
            if not state["project_name"]:
                state["project_name"] = truncate(data.get("name"), 120)
            if not state["project_description"]:
                state["project_description"] = truncate(data.get("description"), 500)
            for key in ("require", "require-dev"):
                block = data.get(key)
                if isinstance(block, dict):
                    state["dependency_count"] += len(block)
                    for dep in block:
                        if dep not in state["dependency_names"]:
                            state["dependency_names"].append(str(dep))
        return
    if lowered == "pubspec.yaml":
        in_deps = False
        for line in text.splitlines():
            if re.match(r"^dependencies:\s*$", line):
                in_deps = True
                continue
            if in_deps and line and not line.startswith(" "):
                in_deps = False
            if in_deps and re.match(r"^  [A-Za-z0-9_]+:", line):
                state["dependency_count"] += 1


def _extract_run_hints(text: str, state: dict[str, Any]) -> None:
    for line in text.splitlines():
        cleaned = line.strip().strip("`").strip()
        if cleaned.startswith("$ "):
            cleaned = cleaned[2:].strip()
        if not cleaned or len(cleaned) > 200:
            continue
        if SERVICES_LOADED_RE.match(cleaned):
            hint = truncate(redact_secrets(cleaned), 180)
            if hint not in state["run_hints"]:
                state["run_hints"].append(hint)
        if len(state["run_hints"]) >= 12:
            return


def _format_excerpts(
    records: list[dict[str, Any]],
    budget: int = MAX_EXCERPT_CHARS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Select and format source excerpts, priority-first, within a character budget."""
    by_path = {record["path"]: record for record in records}

    def ranked(role: str, limit: int) -> list[dict[str, Any]]:
        candidates = [record for record in records if record["role"] == role and record["readable"]]
        candidates.sort(key=lambda item: (-item["lines"], item["path"]))
        return candidates[:limit]

    readme = ranked("readme", 1)
    manifests = ranked("manifest", 6)
    entrypoints = [record for record in ranked("source", 60) if record["entrypoint"]][:5]
    source_candidates = [record for record in ranked("source", 80) if not record["entrypoint"]]
    # Prefer the largest files but keep directory diversity.
    source: list[dict[str, Any]] = []
    seen_roots: dict[str, int] = {}
    for record in source_candidates:
        root = record["path"].split("/", 1)[0] if "/" in record["path"] else "."
        if seen_roots.get(root, 0) >= 4:
            continue
        source.append(record)
        seen_roots[root] = seen_roots.get(root, 0) + 1
        if len(source) >= 12:
            break
    tests = ranked("test", 6)
    configs = ranked("config", 5) + ranked("ci", 3) + ranked("deployment", 3)
    docs = ranked("doc", 4)

    groups: list[tuple[str, list[dict[str, Any]], int]] = [
        ("project overview", readme, 6_000),
        ("manifest", manifests, 4_000),
        ("entry point", entrypoints, 7_000),
        ("source sample", source, 14_000),
        ("test file", tests, 6_000),
        ("configuration", configs, 5_000),
        ("documentation", docs, 3_000),
    ]

    excerpts: list[dict[str, Any]] = []
    sampled: list[dict[str, Any]] = []
    used = 0
    for reason, group, quota in groups:
        group_used = 0
        for record in group:
            if used >= budget:
                break
            remaining = min(quota - group_used, budget - used)
            if remaining <= 200:
                break
            path = record["path"]
            try:
                raw = (record["_root"] / path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            text = redact_secrets(raw)
            lines = text.splitlines()
            header = f"### {path} ({reason}; {record['lines']} lines total)"
            header_cost = len(header) + 1
            if remaining <= header_cost + 40:
                break
            rendered_lines: list[str] = []
            body_cost = 0
            max_body = remaining - header_cost
            truncated = False
            for index, line in enumerate(lines, start=1):
                rendered = f"{index:>4} | {line}"
                cost = len(rendered) + 1
                if body_cost + cost > max_body:
                    truncated = True
                    break
                rendered_lines.append(rendered)
                body_cost += cost
            if not rendered_lines:
                continue
            content = header + "\n" + "\n".join(rendered_lines)
            excerpts.append(
                {
                    "path": path,
                    "reason": reason,
                    "content": content,
                    "lines_shown": len(rendered_lines),
                    "total_lines": record["lines"],
                    "truncated": truncated or record["path"] not in by_path,
                }
            )
            sampled.append(
                {
                    "path": path,
                    "reason": reason,
                    "lines": record["lines"],
                    "chars": len(content),
                    "truncated": truncated,
                }
            )
            used += len(content) + 1
            group_used += len(content) + 1
    return excerpts, sampled


def analyze_codebase(
    root: Path,
    *,
    project_hint: str = "",
    max_excerpt_chars: int = MAX_EXCERPT_CHARS,
) -> StaticAnalysis:
    """Scan a directory and return bounded evidence plus selected excerpts."""
    root = Path(root)
    if not root.is_dir():
        raise CodebaseSourceError("The codebase folder is not available.")

    limits: list[str] = []
    secret_signals: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    readme_text = ""
    readme_path = ""
    readme_files: list[str] = []
    test_files: list[str] = []
    doc_files: list[str] = []
    manifest_files: list[str] = []
    lockfiles: list[str] = []
    ci_files: list[str] = []
    credential_files: list[str] = []
    deployment_files: list[str] = []
    entrypoints: list[str] = []
    formatters: set[str] = set()
    linters: set[str] = set()
    typecheckers: set[str] = set()
    tooling_hints: set[str] = set()
    languages: dict[str, dict[str, int]] = {}
    directory_counts: dict[str, int] = {}
    name_styles: dict[str, int] = {}
    test_frameworks: set[str] = set()
    run_hints: list[str] = []
    state: dict[str, Any] = {
        "project_name": "",
        "project_description": "",
        "scripts": {},
        "dependency_count": 0,
        "dependency_names": [],
        "test_frameworks": test_frameworks,
        "tooling_hints": tooling_hints,
        "runtime_hints": {},
        "run_hints": run_hints,
    }

    examined = 0
    read_files = 0
    total_bytes = 0
    scanned_bytes = 0
    total_lines = 0
    non_empty_lines = 0
    long_lines = 0
    todo_count = 0
    binary_files = 0
    large_files = 0
    unreadable_files = 0
    code_files = 0
    code_lines = 0
    duplicate_seen: set[str] = set()
    duplicate_candidates = 0
    duplicate_hits = 0
    duplicate_truncated = False
    all_files: list[dict[str, Any]] = []
    scan_stopped_for_files = False
    scan_stopped_for_bytes = False

    try:
        for current, dirs, filenames in os.walk(root, topdown=True, followlinks=False):
            dirs[:] = sorted(
                name
                for name in dirs
                if not is_excluded_dir(name) and not (Path(current) / name).is_symlink()
            )
            current_path = Path(current)
            for filename in sorted(filenames):
                if examined >= MAX_EXAMINED_FILES:
                    scan_stopped_for_files = True
                    break
                path = current_path / filename
                try:
                    info = path.lstat()
                except OSError:
                    unreadable_files += 1
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                relative = path.relative_to(root).as_posix()
                examined += 1
                total_bytes += int(info.st_size)
                language = _language_for(filename)
                role = _role_for(relative, language)
                lowered = filename.lower()
                is_test = _is_test_path(relative)
                top = relative.split("/", 1)[0] if "/" in relative else "."
                if "/" in relative:
                    directory_counts[top] = directory_counts.get(top, 0) + 1
                if is_credential_file(relative):
                    credential_files.append(relative)
                    all_files.append(
                        {
                            "path": relative,
                            "language": language,
                            "role": role,
                            "lines": 0,
                            "bytes": int(info.st_size),
                            "readable": False,
                            "credential": True,
                            "entrypoint": False,
                        }
                    )
                    continue
                if info.st_size > MAX_FILE_BYTES:
                    large_files += 1
                    all_files.append(
                        {
                            "path": relative,
                            "language": language,
                            "role": role,
                            "lines": 0,
                            "bytes": int(info.st_size),
                            "readable": False,
                            "credential": False,
                            "entrypoint": False,
                        }
                    )
                    continue
                if scanned_bytes >= MAX_SCAN_BYTES:
                    scan_stopped_for_bytes = True
                    break
                try:
                    with path.open("rb") as handle:
                        data = handle.read(MAX_FILE_BYTES + 1)
                except OSError:
                    unreadable_files += 1
                    continue
                if len(data) > MAX_FILE_BYTES:
                    large_files += 1
                    continue
                if b"\x00" in data[:4096]:
                    binary_files += 1
                    continue
                scanned_bytes += len(data)
                text = data.decode("utf-8", errors="replace")
                if len(text) and text.count("\ufffd") / len(text) > 0.1:
                    binary_files += 1
                    continue
                read_files += 1
                lines = text.splitlines()
                line_count = len(lines)
                total_lines += line_count
                non_empty_lines += sum(1 for line in lines if line.strip())
                long_lines += sum(1 for line in lines if len(line) > 300)
                todo_count += len(re.findall(r"\b(?:TODO|FIXME|HACK|XXX)\b", text))
                if lowered.startswith("readme") and not readme_path:
                    readme_path = relative
                    readme_text = text
                if lowered.startswith("readme"):
                    readme_files.append(relative)
                if role == "manifest":
                    manifest_files.append(relative)
                    if lowered == "package.json":
                        _parse_package_manifest(text, state)
                    elif lowered == "pyproject.toml":
                        _parse_pyproject(text, state)
                    else:
                        _parse_other_manifest(lowered, text, state)
                if role == "lockfile":
                    lockfiles.append(relative)
                if role == "ci":
                    ci_files.append(relative)
                if role == "deployment":
                    deployment_files.append(relative)
                if role == "test":
                    test_files.append(relative)
                    for framework, tokens in TEST_FRAMEWORK_TOKENS.items():
                        if any(token in text for token in tokens):
                            test_frameworks.add(framework)
                if role in {"doc", "readme"}:
                    doc_files.append(relative)
                if lowered in FORMATTER_NAMES:
                    formatters.add(relative)
                if lowered in LINTER_NAMES:
                    linters.add(relative)
                if lowered in TYPECHECK_NAMES:
                    typecheckers.add(relative)
                if role == "config":
                    if lowered in FORMATTER_NAMES:
                        formatters.add(relative)
                    if lowered in LINTER_NAMES:
                        linters.add(relative)
                    if lowered in TYPECHECK_NAMES:
                        typecheckers.add(relative)
                if role == "readme":
                    _extract_run_hints(text, state)
                if lowered == "pyproject.toml":
                    if "[tool.black]" in text:
                        formatters.add(relative)
                    if "[tool.ruff" in text:
                        linters.add(relative)
                    if "[tool.mypy" in text or "[tool.pyright" in text:
                        typecheckers.add(relative)
                if lowered in {"package.json"}:
                    for hint in ("prettier", "eslint", "typescript"):
                        if f'"{hint}"' in text:
                            tooling_hints.add(hint)
                    for framework in JS_TEST_DEPS:
                        if f'"{framework}"' in text:
                            test_frameworks.add(framework)
                if role in {"source", "test"}:
                    code_files += 1
                    code_lines += line_count
                    if lowered not in {".", "index"}:
                        style = _naming_style(filename)
                        name_styles[style] = name_styles.get(style, 0) + 1
                    if not is_test:
                        for line in lines:
                            stripped = line.strip()
                            if len(stripped) < 20 or COMMENT_OR_IMPORT_RE.match(stripped):
                                continue
                            normalized = re.sub(r"\s+", " ", stripped).casefold()
                            if duplicate_candidates >= MAX_DUPLICATE_LINES:
                                duplicate_truncated = True
                                break
                            duplicate_candidates += 1
                            if normalized in duplicate_seen:
                                duplicate_hits += 1
                            else:
                                duplicate_seen.add(normalized)
                _scan_secret_signals(relative, text, secret_signals)

                entrypoint = (
                    filename.lower() in ENTRYPOINT_NAMES
                    and role in {"source", "other"}
                ) or filename.lower() in {"application.java", "program.cs"}
                if entrypoint and len(entrypoints) < 20:
                    entrypoints.append(relative)
                language_bucket = languages.setdefault(language, {"files": 0, "lines": 0})
                language_bucket["files"] += 1
                language_bucket["lines"] += line_count
                record = {
                    "path": relative,
                    "language": language,
                    "role": role,
                    "lines": line_count,
                    "bytes": int(info.st_size),
                    "readable": True,
                    "credential": False,
                    "entrypoint": entrypoint,
                    "_root": root,
                }
                records.append(record)
                all_files.append(
                    {key: value for key, value in record.items() if not key.startswith("_")}
                )
            if scan_stopped_for_files or scan_stopped_for_bytes:
                break
    except OSError as exc:  # pragma: no cover - filesystem failure
        raise CodebaseSourceError(f"The codebase folder could not be read ({type(exc).__name__}).") from exc

    if scan_stopped_for_files:
        limits.append(
            f"Scan stopped at {MAX_EXAMINED_FILES:,} files; files after that point were not examined."
        )
    if scan_stopped_for_bytes:
        limits.append(
            f"Scan stopped after {MAX_SCAN_BYTES // 1_000_000} MB of text; later files were not examined."
        )
    if read_files == 0:
        raise CodebaseSourceError("No readable text files were found in the supplied codebase.")

    if not state["project_name"]:
        state["project_name"] = project_hint or "this codebase"
    if not state["project_description"] and readme_text:
        state["project_description"] = _json_lead(readme_text)
    for path in state["scripts"].values():
        if len(entrypoints) < 20 and path:
            entrypoints.append(f"script: {truncate(path, 120)}")

    # Test framework hints from tooling declaration.
    if not test_frameworks:
        for framework in ("pytest", "jest", "vitest", "playwright", "cypress"):
            if framework in tooling_hints:
                test_frameworks.add(framework)

    code_languages: dict[str, dict[str, int]] = {}
    for record in records:
        if record["role"] not in {"source", "test"}:
            continue
        bucket = code_languages.setdefault(record["language"], {"files": 0, "lines": 0})
        bucket["files"] += 1
        bucket["lines"] += record["lines"]
    language_rows = [
        {"language": name, "files": values["files"], "lines": values["lines"]}
        for name, values in (code_languages or languages).items()
    ]
    language_rows.sort(key=lambda row: (-row["lines"], row["language"]))
    dominant = language_rows[0] if language_rows else {"language": "Unknown", "files": 0, "lines": 0}
    dominant_share = (
        round(dominant["files"] / max(1, sum(row["files"] for row in language_rows)), 3)
        if language_rows
        else 0.0
    )
    code_language_lines = sum(row["lines"] for row in language_rows)
    for row in language_rows:
        row["share"] = round(row["lines"] / max(1, code_language_lines), 3)

    duplicate_ratio = round(duplicate_hits / max(1, duplicate_candidates), 3)
    naming_total = sum(name_styles.values())
    naming_sorted = sorted(name_styles.items(), key=lambda item: (-item[1], item[0]))
    naming_share = round(naming_sorted[0][1] / max(1, naming_total), 3) if naming_sorted else 0.0
    largest = sorted(records, key=lambda item: (-item["lines"], item["path"]))[:12]
    file_index = sorted(all_files, key=lambda item: (-item["lines"], item["path"]))[:160]
    largest_files = [
        {"path": item["path"], "lines": item["lines"], "language": item["language"], "role": item["role"]}
        for item in largest
    ]
    test_ratio = round(len(test_files) / max(1, code_files), 3)
    docs_present = bool(readme_path)
    license_files = [
        path for path in doc_files if Path(path).name.lower().startswith(("license", "licence", "copying"))
    ]
    test_dirs = sorted({path.split("/", 1)[0] for path in test_files if "/" in path})[:12]
    project_name = truncate(state["project_name"], 140, "this codebase")
    project_description = truncate(redact_secrets(state["project_description"]), 600)

    metrics: dict[str, Any] = {
        "project": {
            "name": project_name,
            "description": project_description,
            "readme": readme_path,
            "readme_opening": truncate(redact_secrets(readme_text), 700),
        },
        "files": {
            "considered": examined,
            "scanned": read_files,
            "code": code_files,
            "test": len(test_files),
            "docs": len(doc_files),
            "binary_skipped": binary_files,
            "large_skipped": large_files,
            "unreadable": unreadable_files,
            "credential_skipped": len(credential_files),
        },
        "size": {
            "bytes_considered": total_bytes,
            "bytes_scanned": scanned_bytes,
            "lines_total": total_lines,
            "lines_non_empty": non_empty_lines,
            "lines_code": code_lines,
            "long_lines": long_lines,
            "max_file_lines": largest[0]["lines"] if largest else 0,
            "average_code_file_lines": round(code_lines / max(1, code_files), 1),
        },
        "languages": language_rows[:20],
        "language_count": len(language_rows),
        "dominant_language": dominant["language"],
        "dominant_language_share": dominant_share,
        "largest_files": largest_files,
        "file_index": file_index,
        "top_directories": [
            {"name": name, "files": count}
            for name, count in sorted(directory_counts.items(), key=lambda item: (-item[1], item[0]))[:15]
        ],
        "entrypoints": sorted(dict.fromkeys(entrypoints))[:20],
        "manifest_files": manifest_files[:20],
        "lockfiles": lockfiles[:20],
        "ci_files": ci_files[:20],
        "deployment_files": deployment_files[:20],
        "tooling": {
            "formatters": _safe_list(formatters, 20),
            "linters": _safe_list(linters, 20),
            "typecheckers": _safe_list(typecheckers, 20),
            "test_frameworks": sorted(test_frameworks)[:12],
            "signals": sorted(tooling_hints)[:20],
            "scripts": {key: truncate(value, 200) for key, value in list(state["scripts"].items())[:30]},
        },
        "tests": {
            "files": test_files[:40],
            "count": len(test_files),
            "file_ratio": test_ratio,
            "directories": test_dirs,
            "frameworks": sorted(test_frameworks)[:12],
            "ci_workflows": ci_files[:20],
        },
        "documentation": {
            "has_readme": docs_present,
            "files": doc_files[:30],
            "readme_files": readme_files[:10],
            "license_files": license_files[:10],
            "count": len(doc_files),
        },
        "dependencies": {
            "manifests": manifest_files[:20],
            "lockfiles": lockfiles[:20],
            "declared_count": int(state["dependency_count"]),
            "names": state["dependency_names"][:100],
            "has_lockfile": bool(lockfiles),
            "license_files": license_files[:10],
        },
        "operability": {
            "deployment_files": deployment_files[:20],
            "ci_files": ci_files[:20],
            "run_hints": run_hints[:12],
        },
        "homogeneity": {
            "dominant_language": dominant["language"],
            "dominant_language_share": dominant_share,
            "naming_styles": dict(naming_sorted[:8]),
            "dominant_naming_style": naming_sorted[0][0] if naming_sorted else "unknown",
            "dominant_naming_share": naming_share,
            "duplicate_line_ratio": duplicate_ratio,
            "duplicate_sample_limit_reached": duplicate_truncated,
            "formatter_configs": _safe_list(formatters, 20),
            "linter_configs": _safe_list(linters, 20),
            "typechecker_configs": _safe_list(typecheckers, 20),
        },
        "security": {
            "secret_signals": secret_signals[:MAX_SECRET_SIGNALS],
            "credential_files": credential_files[:30],
            "secret_signal_count": len(secret_signals),
        },
        "todo_count": todo_count,
    }

    limits.extend(
        [
            "No code was executed and no tests or dependency vulnerability scanners were run.",
            "Scores are model judgments based on the sampled evidence, not a certification.",
        ]
    )
    if binary_files:
        limits.append(f"{binary_files} binary file(s) were not read.")
    if large_files:
        limits.append(f"{large_files} file(s) larger than {MAX_FILE_BYTES // 1_000_000} MB were not read.")
    if unreadable_files:
        limits.append(f"{unreadable_files} file(s) could not be read.")
    if credential_files:
        limits.append(
            f"{len(credential_files)} credential-like file(s) were excluded from model prompts and reports."
        )
    if duplicate_truncated:
        limits.append(
            f"Duplicate-line sampling stopped after {MAX_DUPLICATE_LINES:,} code lines."
        )

    scanner_findings = _scanner_findings(metrics)
    excerpts, sampled = _format_excerpts(records, max_excerpt_chars)
    return StaticAnalysis(
        metrics=metrics,
        excerpts=excerpts,
        scanner_findings=scanner_findings,
        limits=limits,
        sampled_files=sampled,
    )


def _scanner_findings(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    def add(
        category: str,
        title: str,
        detail: str,
        severity: str,
        evidence: str,
        recommendation: str,
        confidence: float,
    ) -> None:
        findings.append(
            {
                "category": category,
                "title": title,
                "detail": detail,
                "severity": severity,
                "evidence": evidence,
                "recommendation": recommendation,
                "confidence": confidence,
                "source": "local_scanner",
            }
        )

    for signal in (metrics.get("security") or {}).get("secret_signals", [])[:12]:
        confidence = float(signal.get("confidence") or 0.6)
        add(
            "security",
            f"Possible inline credential: {signal.get('kind', 'secret pattern')}",
            "A pattern consistent with credential material was found. The matched value was withheld from "
            "this report and from every model prompt.",
            "high" if confidence >= 0.8 else "medium",
            f"{signal.get('path')}:{signal.get('line')}",
            "Confirm whether the value is real. If it is, revoke and rotate it, remove it from history, "
            "and load it from a secret manager or environment variable.",
            confidence,
        )
    for path in (metrics.get("security") or {}).get("credential_files", [])[:8]:
        add(
            "security",
            f"Credential-like file present: {Path(path).name}",
            "The file name is associated with credentials. Its contents were excluded from model prompts and "
            "from this report.",
            "high",
            path,
            "Confirm the file is ignored by version control, rotate any real values it contains, and add a safe "
            "example file if contributors need the shape.",
            0.8,
        )
    tests = metrics.get("tests") or {}
    if tests.get("count", 0) == 0:
        add(
            "testing",
            "No conventional tests were detected",
            "The scan found no test_*.py, *.test.ts, tests/, spec/, or similar conventions. Tests may exist "
            "elsewhere, but they were not visible to this audit.",
            "high",
            "repository-wide file scan",
            "Start with a small set of high-value tests for the main path, authentication boundaries, and the "
            "riskier code paths the council lists below.",
            0.7,
        )
    docs = metrics.get("documentation") or {}
    if not docs.get("has_readme"):
        add(
            "documentation",
            "No README was detected",
            "A new contributor or owner cannot see what the project is, how to run it, or what it depends on.",
            "medium",
            "repository-wide file scan",
            "Add a short README with purpose, prerequisites, install/run steps, configuration, and the first "
            "three commands a new owner should try.",
            0.8,
        )
    dependencies = metrics.get("dependencies") or {}
    if dependencies.get("manifests") and not dependencies.get("has_lockfile"):
        add(
            "dependencies",
            "Dependencies are declared without a lockfile",
            "A manifest was found, but no lockfile was detected. Builds may resolve different versions over time.",
            "medium",
            ", ".join(dependencies.get("manifests", [])[:4]),
            "Commit the package manager's lockfile and use the frozen/CI install mode in automation.",
            0.75,
        )
    operability = metrics.get("operability") or {}
    if not operability.get("ci_files"):
        add(
            "testing",
            "No CI workflow was detected",
            "Nothing in the repository suggests tests, linting, or builds run automatically on change.",
            "medium",
            "repository-wide file scan",
            "Add a small CI job that installs from the lockfile, runs the tests and linters, and builds the "
            "primary artifact.",
            0.7,
        )
    homogeneity = metrics.get("homogeneity") or {}
    if homogeneity.get("duplicate_line_ratio", 0) >= 0.18:
        add(
            "consistency",
            "Duplicated-line ratio is elevated",
            f"About {round(float(homogeneity['duplicate_line_ratio']) * 100)}% of sampled non-test code lines "
            "repeat an earlier line. This is a rough signal, not a clone detector.",
            "medium",
            "static line sampling",
            "Look for copy-pasted blocks and extract the shared behavior behind one clear interface.",
            0.55,
        )
    size = metrics.get("size") or {}
    if size.get("max_file_lines", 0) >= 1500:
        add(
            "quality",
            "A very large file dominates the codebase",
            f"The largest file has {size.get('max_file_lines'):,} lines. Large files concentrate unrelated "
            "responsibilities and make behavior harder to verify.",
            "medium",
            "largest-file scan",
            "Identify the seams inside the largest file and split by responsibility, with tests pinning the "
            "current behavior before you move code.",
            0.65,
        )
    if metrics.get("files", {}).get("code", 0) >= 5 and not homogeneity.get("formatter_configs") and not homogeneity.get("linter_configs"):
        add(
            "consistency",
            "No formatter or linter configuration was detected",
            "Without a shared formatting and linting contract, AI-generated and human edits drift in style and "
            "quality.",
            "low",
            "repository-wide file scan",
            "Choose one formatter and one linter, commit their configuration, and run them in CI.",
            0.6,
        )
    if metrics.get("todo_count", 0) > 20:
        add(
            "quality",
            "TODO/FIXME markers are numerous",
            f"{metrics.get('todo_count')} TODO, FIXME, HACK, or XXX markers were found. Markers are not "
            "defects by themselves, but a large backlog can hide unfinished behavior.",
            "low",
            "repository-wide text scan",
            "Group the markers by owner and theme, convert the ones that matter into tracked issues, and "
            "delete the ones that no longer apply.",
            0.55,
        )
    if dependencies.get("manifests") and not docs.get("license_files"):
        add(
            "dependencies",
            "No license file was detected",
            "The repository declares dependencies but not the terms under which its own code may be used.",
            "low",
            "repository-wide file scan",
            "Add the license you intend to use and confirm it is compatible with the dependencies you ship.",
            0.65,
        )

    severity_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    findings.sort(key=lambda item: (-severity_rank.get(item["severity"], 0), item["category"], item["title"]))
    return findings[:14]


def upload_metadata_path(data_dir: Path, upload_id: str) -> Path:
    return Path(data_dir) / "codebase_sources" / upload_id


def valid_upload_id(upload_id: str) -> bool:
    return bool(re.fullmatch(r"cbup_[a-f0-9]{12}", str(upload_id or "")))
