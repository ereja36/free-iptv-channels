#!/usr/bin/env python3
"""
Personal Flask web player for HLS streams.

Use this only with streams/endpoints you are authorized to access.
"""

from __future__ import annotations

import argparse
import json
import re
from typing import Any
from urllib.parse import urlencode, urljoin, urlparse

import requests
from flask import Flask, Response, jsonify, render_template_string, request


DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/145.0.0.0 Mobile Safari/537.36"
)
M3U8_CONTENT_TYPES = (
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
)
URI_TAG_PATTERN = re.compile(r'URI="([^"]+)"', re.IGNORECASE)
FORWARDABLE_REQUEST_HEADERS = ("Range", "If-None-Match", "If-Modified-Since")
PASSTHROUGH_RESPONSE_HEADERS = (
    "Content-Type",
    "Content-Length",
    "Content-Range",
    "Accept-Ranges",
    "ETag",
    "Last-Modified",
    "Cache-Control",
    "Expires",
)


INDEX_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{{ player_name }} - Live Web Player</title>
  <style>
    :root {
      --bg: #0c111b;
      --bg-2: #111827;
      --card: #151e2d;
      --text: #eaf2ff;
      --muted: #93a5bf;
      --accent: #38bdf8;
      --accent-2: #a78bfa;
      --danger: #ff7b7b;
      --ok: #34d399;
      --border: #22314b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: radial-gradient(circle at top right, #1b2942, var(--bg) 45%);
      color: var(--text);
      min-height: 100vh;
      padding: 16px;
    }
    .wrap { max-width: 1100px; margin: 0 auto; }
    .title {
      font-size: clamp(1.3rem, 3vw, 2rem);
      margin: 0 0 4px;
    }
    .subtitle {
      margin: 0 0 18px;
      color: var(--muted);
      font-size: 0.95rem;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 14px;
    }
    @media (min-width: 980px) {
      .grid {
        grid-template-columns: minmax(360px, 470px) minmax(420px, 1fr);
      }
    }
    .card {
      background: linear-gradient(180deg, #18243a 0%, var(--card) 100%);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px;
      box-shadow: 0 8px 30px rgba(5, 8, 14, 0.35);
    }
    label {
      display: block;
      margin: 10px 0 6px;
      color: #d7e2f6;
      font-size: 0.9rem;
      font-weight: 600;
    }
    input, textarea {
      width: 100%;
      background: var(--bg-2);
      border: 1px solid var(--border);
      border-radius: 10px;
      color: var(--text);
      padding: 10px 12px;
      font-size: 0.92rem;
      outline: none;
    }
    input:focus, textarea:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
    }
    textarea {
      min-height: 86px;
      resize: vertical;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .hint {
      margin-top: 4px;
      color: var(--muted);
      font-size: 0.78rem;
    }
    .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 14px;
    }
    button {
      border: 0;
      border-radius: 10px;
      padding: 10px 14px;
      font-weight: 700;
      color: #06111b;
      cursor: pointer;
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
    }
    button.secondary {
      color: var(--text);
      background: #22314b;
    }
    .status {
      margin-top: 10px;
      min-height: 20px;
      font-size: 0.9rem;
      color: var(--muted);
      word-break: break-word;
    }
    .status.ok { color: var(--ok); }
    .status.err { color: var(--danger); }
    video {
      width: 100%;
      border-radius: 12px;
      background: #000;
      min-height: 220px;
      border: 1px solid #243554;
    }
    .url-box {
      margin-top: 10px;
      padding: 10px;
      border-radius: 10px;
      border: 1px dashed #34527d;
      background: #0e1726;
      font-size: 0.8rem;
      word-break: break-all;
      color: #ccdaef;
    }
    .warning {
      margin-top: 12px;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid #5d4f18;
      background: #2b250f;
      color: #f5dfa3;
      font-size: 0.82rem;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <h1 class="title">{{ player_name }} • Live Player</h1>
    <p class="subtitle">Run locally on Pydroid 3 / Termux and play HLS (.m3u8) streams in browser.</p>

    <div class="grid">
      <section class="card">
        <form id="player-form">
          <label for="stream-url">Stream URL (m3u8 or media URL)</label>
          <input id="stream-url" name="stream-url" type="url" placeholder="https://example.com/live/stream.m3u8" required />

          <label for="referer">Referer (optional)</label>
          <input id="referer" name="referer" type="url" placeholder="https://source-site.example/" />

          <label for="origin">Origin (optional)</label>
          <input id="origin" name="origin" type="text" placeholder="https://source-site.example" />

          <label for="user-agent">User-Agent (optional)</label>
          <input id="user-agent" name="user-agent" type="text" value="{{ default_user_agent }}" />

          <label for="extra-headers">Extra headers JSON (optional)</label>
          <textarea id="extra-headers" name="extra-headers" placeholder='{"Sec-Fetch-Site":"cross-site"}'></textarea>
          <div class="hint">Only JSON object. Example: {"Authorization":"Bearer token"}</div>

          <div class="btn-row">
            <button type="submit">Play in Web</button>
            <button id="copy-url" class="secondary" type="button">Copy URL for VLC</button>
          </div>
        </form>

        <div id="status" class="status"></div>
        <div id="proxy-url" class="url-box"></div>
        <div class="warning">
          Use this app only with streams/endpoints you are authorized to access.
        </div>
      </section>

      <section class="card">
        <video id="video" controls autoplay playsinline></video>
      </section>
    </div>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/hls.js@latest"></script>
  <script>
    const statusBox = document.getElementById("status");
    const proxyBox = document.getElementById("proxy-url");
    const video = document.getElementById("video");
    const form = document.getElementById("player-form");
    let hls;

    function setStatus(message, type = "") {
      statusBox.textContent = message;
      statusBox.className = "status " + type;
    }

    function makeProxyUrl() {
      const streamUrl = document.getElementById("stream-url").value.trim();
      const referer = document.getElementById("referer").value.trim();
      const origin = document.getElementById("origin").value.trim();
      const userAgent = document.getElementById("user-agent").value.trim();
      const extraHeaders = document.getElementById("extra-headers").value.trim();

      if (!streamUrl) return "";

      const params = new URLSearchParams();
      params.set("target", streamUrl);
      if (referer) params.set("referer", referer);
      if (origin) params.set("origin", origin);
      if (userAgent) params.set("ua", userAgent);
      if (extraHeaders) params.set("headers", extraHeaders);

      return `${window.location.origin}/proxy?${params.toString()}`;
    }

    function play(url) {
      if (!url) {
        setStatus("Insert a stream URL first.", "err");
        return;
      }

      proxyBox.textContent = url;

      if (hls) {
        hls.destroy();
        hls = null;
      }

      if (window.Hls && Hls.isSupported()) {
        hls = new Hls({
          liveDurationInfinity: true
        });
        hls.loadSource(url);
        hls.attachMedia(video);
        hls.on(Hls.Events.MANIFEST_PARSED, function () {
          video.play().catch(() => {});
          setStatus("Stream loaded.", "ok");
        });
        hls.on(Hls.Events.ERROR, function (_event, data) {
          setStatus(`HLS error: ${data?.details || "unknown"}`, "err");
        });
        return;
      }

      video.src = url;
      video.play().then(() => {
        setStatus("Stream loaded (native player).", "ok");
      }).catch((err) => {
        setStatus("Cannot autoplay: " + err.message, "err");
      });
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      const url = makeProxyUrl();
      play(url);
    });

    document.getElementById("copy-url").addEventListener("click", async function () {
      const url = makeProxyUrl();
      if (!url) {
        setStatus("Insert a stream URL first.", "err");
        return;
      }
      try {
        await navigator.clipboard.writeText(url);
        proxyBox.textContent = url;
        setStatus("Copied. Paste this URL in VLC > Open Network Stream.", "ok");
      } catch (err) {
        setStatus("Copy failed: " + err.message, "err");
      }
    });
  </script>
</body>
</html>
"""


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index() -> str:
        player_name = request.args.get("name", "").strip() or "Player-i-Yt"
        return render_template_string(
            INDEX_HTML,
            player_name=player_name,
            default_user_agent=DEFAULT_USER_AGENT,
        )

    @app.get("/health")
    def health() -> Response:
        return jsonify({"status": "ok"})

    @app.get("/proxy")
    def proxy() -> Response:
        target = (request.args.get("target") or "").strip()
        if not is_http_url(target):
            return jsonify({"error": "Invalid 'target'. Use a full http/https URL."}), 400

        try:
            profile = parse_profile_from_query(request.args)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        upstream_headers = build_upstream_headers(profile)
        inherited_query = build_inherited_query(request.args)

        try:
            upstream = requests.get(
                target,
                headers=upstream_headers,
                stream=True,
                timeout=(10, 60),
                allow_redirects=True,
            )
        except requests.RequestException as exc:
            return jsonify({"error": f"Upstream request failed: {exc}"}), 502

        content_type = upstream.headers.get("Content-Type", "")
        if is_m3u8(upstream.url, content_type):
            text_payload = upstream.text
            upstream.close()
            rewritten = rewrite_m3u8_playlist(text_payload, upstream.url, inherited_query)
            response = Response(rewritten, status=upstream.status_code)
            response.headers["Content-Type"] = "application/vnd.apple.mpegurl"
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Cache-Control"] = "no-store"
            return response

        def stream_binary() -> Any:
            try:
                for chunk in upstream.iter_content(chunk_size=64 * 1024):
                    if chunk:
                        yield chunk
            finally:
                upstream.close()

        response = Response(stream_binary(), status=upstream.status_code)
        for key in PASSTHROUGH_RESPONSE_HEADERS:
            value = upstream.headers.get(key)
            if value:
                response.headers[key] = value
        if "Content-Type" not in response.headers and content_type:
            response.headers["Content-Type"] = content_type
        response.headers["Access-Control-Allow-Origin"] = "*"
        return response

    return app


def is_http_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except ValueError:
        return False


def parse_profile_from_query(args: Any) -> dict[str, Any]:
    profile: dict[str, Any] = {
        "referer": (args.get("referer") or "").strip(),
        "origin": (args.get("origin") or "").strip(),
        "user_agent": (args.get("ua") or "").strip() or DEFAULT_USER_AGENT,
        "extra_headers": {},
    }

    raw_headers = (args.get("headers") or "").strip()
    if not raw_headers:
        return profile

    try:
        parsed_headers = json.loads(raw_headers)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in 'headers': {exc}") from exc

    if not isinstance(parsed_headers, dict):
        raise ValueError("'headers' must be a JSON object.")

    safe_headers: dict[str, str] = {}
    for key, value in parsed_headers.items():
        key_str = str(key).strip()
        if not key_str:
            continue
        lower = key_str.lower()
        if lower in {"host", "content-length", "accept-encoding"}:
            continue
        safe_headers[key_str] = str(value)
    profile["extra_headers"] = safe_headers
    return profile


def build_upstream_headers(profile: dict[str, Any]) -> dict[str, str]:
    headers: dict[str, str] = {
        "User-Agent": str(profile["user_agent"]),
        "Accept": "*/*",
    }
    referer = str(profile.get("referer", "")).strip()
    origin = str(profile.get("origin", "")).strip()

    if referer:
        headers["Referer"] = referer
    if origin:
        headers["Origin"] = origin

    extra = profile.get("extra_headers")
    if isinstance(extra, dict):
        for key, value in extra.items():
            headers[str(key)] = str(value)

    for header_name in FORWARDABLE_REQUEST_HEADERS:
        value = request.headers.get(header_name)
        if value:
            headers[header_name] = value
    return headers


def build_inherited_query(args: Any) -> dict[str, str]:
    inherited: dict[str, str] = {}
    for key in ("referer", "origin", "ua", "headers"):
        value = args.get(key)
        if value:
            inherited[key] = value
    return inherited


def proxied_url(target: str, inherited_query: dict[str, str]) -> str:
    params = dict(inherited_query)
    params["target"] = target
    return "/proxy?" + urlencode(params)


def rewrite_m3u8_playlist(
    payload: str,
    base_url: str,
    inherited_query: dict[str, str],
) -> str:
    lines = payload.splitlines()
    rewritten_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            rewritten_lines.append(line)
            continue

        if stripped.startswith("#"):
            rewritten_lines.append(
                URI_TAG_PATTERN.sub(
                    lambda m: f'URI="{proxied_url(urljoin(base_url, m.group(1)), inherited_query)}"',
                    line,
                )
            )
            continue

        absolute_url = urljoin(base_url, stripped)
        rewritten_lines.append(proxied_url(absolute_url, inherited_query))

    rewritten = "\n".join(rewritten_lines)
    if payload.endswith("\n"):
        rewritten += "\n"
    return rewritten


def is_m3u8(target_url: str, content_type: str) -> bool:
    path = urlparse(target_url).path.lower()
    lowered_type = content_type.lower()
    if path.endswith(".m3u8"):
        return True
    return any(media_type in lowered_type for media_type in M3U8_CONTENT_TYPES)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local Flask live web player")
    parser.add_argument("--host", default="0.0.0.0", help="Host bind, default 0.0.0.0")
    parser.add_argument("--port", default=8080, type=int, help="Port bind, default 8080")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable Flask debug mode",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    app = create_app()
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
