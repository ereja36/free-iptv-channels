#!/usr/bin/env python3
"""
Run chained HTTP requests from a JSON config file.

Use this only with endpoints you are authorized to access.
The script is designed for debugging/integration flows where each
request can reuse data from previous responses.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests


EXACT_PLACEHOLDER = re.compile(r"^\{\{\s*([^{}]+)\s*\}\}$")
INLINE_PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+)\s*\}\}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Execute a configurable HTTP request chain."
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to JSON config file containing steps.",
    )
    parser.add_argument(
        "--output",
        default="request_chain_output",
        help="Directory where response bodies/metadata are saved.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Default timeout in seconds per request.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Stop execution when a step returns HTTP >= 400.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Config file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in config file '{path}': {exc}") from exc


def try_case_insensitive_get(data: dict[str, Any], key: str) -> Any:
    if key in data:
        return data[key]

    key_lower = key.lower()
    for existing_key, value in data.items():
        if existing_key.lower() == key_lower:
            return value
    raise KeyError(key)


def resolve_expression(expression: str, context: dict[str, Any]) -> Any:
    parts = [part for part in expression.split(".") if part]
    if not parts:
        raise KeyError("Empty placeholder expression")

    node: Any = context
    for part in parts:
        if isinstance(node, dict):
            node = try_case_insensitive_get(node, part)
            continue
        if isinstance(node, list):
            if not part.isdigit():
                raise KeyError(f"List access requires index, got '{part}'")
            index = int(part)
            try:
                node = node[index]
            except IndexError as exc:
                raise KeyError(f"Index {index} out of range") from exc
            continue
        raise KeyError(f"Cannot navigate into non-container value at '{part}'")
    return node


def render_value(value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: render_value(item, context) for key, item in value.items()}

    if isinstance(value, list):
        return [render_value(item, context) for item in value]

    if not isinstance(value, str):
        return value

    exact_match = EXACT_PLACEHOLDER.match(value)
    if exact_match:
        return resolve_expression(exact_match.group(1), context)

    def replace(match: re.Match[str]) -> str:
        resolved = resolve_expression(match.group(1), context)
        return str(resolved)

    return INLINE_PLACEHOLDER.sub(replace, value)


def sanitize_filename(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("_") or "step"


def is_text_content(content_type: str) -> bool:
    lowered = content_type.lower()
    return (
        lowered.startswith("text/")
        or "json" in lowered
        or "xml" in lowered
        or "javascript" in lowered
        or "html" in lowered
    )


def normalize_string_mapping(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    normalized: dict[str, str] = {}
    for key, value in raw.items():
        if value is None:
            continue
        normalized[str(key)] = str(value)
    return normalized


def normalize_params(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None

    normalized: dict[str, Any] = {}
    for key, value in raw.items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            normalized[str(key)] = [str(item) for item in value]
        else:
            normalized[str(key)] = str(value)
    return normalized


def save_step_output(
    output_dir: Path,
    index: int,
    step_id: str,
    response: requests.Response,
    started_at: float,
) -> tuple[str, str]:
    step_name = f"{index:02d}_{sanitize_filename(step_id)}"
    content_type = response.headers.get("Content-Type", "")

    if is_text_content(content_type):
        body_file = output_dir / f"{step_name}.body.txt"
        body_file.write_text(response.text, encoding="utf-8")
    else:
        body_file = output_dir / f"{step_name}.body.bin"
        body_file.write_bytes(response.content)

    redirects = [
        {
            "status_code": item.status_code,
            "url": item.url,
            "location": item.headers.get("Location"),
        }
        for item in response.history
    ]

    meta_file = output_dir / f"{step_name}.meta.json"
    meta_payload = {
        "step_id": step_id,
        "started_utc": datetime.fromtimestamp(started_at, tz=timezone.utc).isoformat(),
        "finished_utc": datetime.now(tz=timezone.utc).isoformat(),
        "duration_ms": int((time.time() - started_at) * 1000),
        "request": {
            "method": response.request.method,
            "url": response.request.url,
            "headers": dict(response.request.headers),
        },
        "response": {
            "status_code": response.status_code,
            "reason": response.reason,
            "url": response.url,
            "headers": dict(response.headers),
            "encoding": response.encoding,
        },
        "redirects": redirects,
        "saved_body_file": body_file.name,
    }
    meta_file.write_text(
        json.dumps(meta_payload, ensure_ascii=True, indent=2), encoding="utf-8"
    )

    return body_file.name, meta_file.name


def parse_json_body(response: requests.Response) -> Any | None:
    try:
        return response.json()
    except ValueError:
        return None


def run_chain(config: dict[str, Any], output_dir: Path, default_timeout: float, strict: bool) -> int:
    steps = config.get("steps")
    if not isinstance(steps, list) or not steps:
        raise RuntimeError("Config must contain a non-empty 'steps' list.")

    session = requests.Session()
    default_headers = config.get("default_headers", {})
    default_cookies = config.get("default_cookies", {})
    if isinstance(default_headers, dict):
        session.headers.update({k: str(v) for k, v in default_headers.items()})
    if isinstance(default_cookies, dict):
        session.cookies.update({k: str(v) for k, v in default_cookies.items()})

    context: dict[str, Any] = {
        "vars": config.get("vars", {}),
        "runtime": {
            "unix": int(time.time()),
            "unix_ms": int(time.time() * 1000),
            "iso_utc": datetime.now(tz=timezone.utc).isoformat(),
        },
    }

    summary: list[dict[str, Any]] = []
    overall_success = True

    for index, raw_step in enumerate(steps, start=1):
        if not isinstance(raw_step, dict):
            raise RuntimeError(f"Step #{index} must be an object.")

        step = render_value(raw_step, context)
        step_id = str(step.get("id") or f"step_{index}")
        if step_id in context:
            raise RuntimeError(f"Duplicate step id detected: '{step_id}'")

        method = str(step.get("method", "GET")).upper()
        url = step.get("url")
        if not url:
            raise RuntimeError(f"Step '{step_id}' is missing required field: url")

        headers = step.get("headers") or {}
        cookies = step.get("cookies") or {}
        params = step.get("params")
        data = step.get("data")
        json_payload = step.get("json")
        allow_redirects = bool(step.get("allow_redirects", True))
        timeout = float(step.get("timeout", default_timeout))
        verify_tls = bool(step.get("verify_tls", True))

        started_at = time.time()
        response = session.request(
            method=method,
            url=url,
            headers=normalize_string_mapping(headers),
            cookies=normalize_string_mapping(cookies),
            params=normalize_params(params),
            data=data,
            json=json_payload,
            allow_redirects=allow_redirects,
            timeout=timeout,
            verify=verify_tls,
        )

        body_file, meta_file = save_step_output(
            output_dir=output_dir,
            index=index,
            step_id=step_id,
            response=response,
            started_at=started_at,
        )

        parsed_json = parse_json_body(response)
        response_headers = dict(response.headers)

        context[step_id] = {
            "status_code": response.status_code,
            "reason": response.reason,
            "url": response.url,
            "headers": response_headers,
            "location": response_headers.get("Location"),
            "text": response.text,
            "json": parsed_json,
            "cookies": requests.utils.dict_from_cookiejar(session.cookies),
        }
        context["last"] = context[step_id]

        preview = response.text[:120].replace("\n", " ").replace("\r", " ")
        print(
            f"[{index}/{len(steps)}] {step_id}: {response.status_code} "
            f"{response.reason} | body={body_file} meta={meta_file}"
        )
        print(f"          -> {response.url}")
        if preview:
            print(f"          preview: {preview}")

        failed = response.status_code >= 400
        if failed:
            overall_success = False
        summary.append(
            {
                "index": index,
                "step_id": step_id,
                "status_code": response.status_code,
                "url": response.url,
                "body_file": body_file,
                "meta_file": meta_file,
                "ok": not failed,
            }
        )

        if strict and failed:
            print(f"Stopping because --strict is enabled and '{step_id}' failed.")
            break

    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"\nSaved summary: {summary_path}")
    return 0 if overall_success else 1


def main() -> int:
    args = parse_args()
    config_path = Path(args.config).expanduser().resolve()
    output_dir = Path(args.output).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        config = load_json(config_path)
        return run_chain(
            config=config,
            output_dir=output_dir,
            default_timeout=args.timeout,
            strict=args.strict,
        )
    except requests.RequestException as exc:
        print(f"HTTP error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
