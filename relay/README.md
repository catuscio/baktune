> Archived research only. The current local-only build excludes this directory and rejects `--web`. These historical steps describe the [Preview 3 prototype](https://github.com/catuscio/baktune/tree/v0.1.0-preview.3/relay). They are not installation instructions for musicians.

# Web connector development

The release has **no public relay**. These steps are for an isolated integration
test with synthetic recordings. They require an HTTPS origin and a test OAuth
issuer. The Mac worker talks to a local BakTune stdio process and polls outbound.
It does not open a public listener on the Mac.

## Operator setup

1. Register separate OAuth clients for the local device grant and each web
   connector. Use authorization code with PKCE for agents and the OAuth device
   authorization grant for the Mac. Require user consent. Configure the issuer
   to assign the same stable account subject to both clients. Restrict the
   `device` scope to the device client and `agent` to registered connectors.
2. Export `ISSUER` (exact HTTPS issuer), `RESOURCE` (HTTPS URL ending in
   /mcp), `PUBLIC_KEY` (path to trusted RSA public PEM), `DEVICE_CLIENT`
   and `AGENT_CLIENTS` (comma-separated client IDs). Require RS256 access
   tokens with iss, sub, client_id, scope, iat, exp and aud matching RESOURCE.
   Access tokens expire within one hour. Keep credentials outside the source tree.
3. Run `uv run --locked --extra mcp uvicorn relay.server:app --factory --host 127.0.0.1 --port 8712 --workers 1 --no-access-log`.
   Put a test HTTPS gateway in front. Preserve Host, disable request and response
   logging, limit request sizes to 64 KiB, throttle by account and IP, and allow
   a 100 second response timeout. Verify OAuth protected resource metadata at
   `/.well-known/oauth-protected-resource/mcp`. No database or persistent queue.
4. In a clean Mac test account, from the installed app's Contents/Resources
   directory run `/bin/bash setup.sh --web /absolute/path/to/test-song`.
   A local installation must be disconnected first. Export only ISSUER,
   RESOURCE and DEVICE_CLIENT on the Mac. From the active runtime run
   `.venv/bin/python -Es -m relay.device`. Authorize only at the trusted
   identity provider. Confirm the device handle before working. Stop the
   foreground worker to disconnect. Reauthorize after expiry or restart.
5. For ChatGPT, run the following in the repository with registered HTTPS OAuth
   endpoints. The resulting development ZIP contains public metadata and a skill.

   ```sh
   uv run --locked --extra mcp python -m relay.package web.zip \
     "$RESOURCE" "$AUTHORIZATION_URL" "$TOKEN_URL" "$CHATGPT_CLIENT_ID"
   ```

   Register the provider callback, import in a permitted test workspace and
   complete OAuth. Secrets belong in provider configuration only. For Claude
   add RESOURCE as a custom remote connector using its own OAuth registration.
   See [OpenAI packaging](https://developers.openai.com/plugins/build/plugins)
   and [Claude connectors](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).
6. Call devices, then music with the matching handle and an inventory request.
   Verify that another subject cannot see it. Use the local player for listening
   and approval. Remove the test installation with `/bin/bash setup.sh --remove`.

## Boundaries

Only explicitly typed actions can run. A proposal needs the current shared song
token. File names, timing data, shared project metadata and choices pass through
the relay and provider in plaintext inside TLS. The relay is trusted. Audio,
shell commands, approval and export are outside this interface. A disconnected
request may have reached the Mac. Inspect state before retrying. The broker
does not redeliver a dispatched request. New calls have new IDs.

Run `uv run --locked --extra mcp python -m unittest relay.test_remote`.
The tests use ephemeral keys and in-process HTTP. Real issuer interoperability,
key rotation, immediate access-token revocation, provider review, recovery across
worker restarts, rate limits and music playback inside web chat remain unverified.
Do not expose the test service as a public endpoint.
