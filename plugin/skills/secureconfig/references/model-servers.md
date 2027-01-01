# Model servers: llama.cpp, vLLM, TGI, SGLang, Triton, and LM Studio

llama.cpp, vLLM, TGI, SGLang, Triton, LM Studio and text-generation-webui run AI models and answer prompts over a network API. This guide helps your AI assistant configure each securely, including a private bind, a per-client API key checked natively or by a proxy, TLS in front, and public share flags off.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/model-servers.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against llama.cpp (pinned to a commit), vLLM v0.36.0, TGI launcher/image v3.3.7, SGLang v1.0.1, SGLang earlier release v0.5.20 and v0.5.23, Gradio server source 6.34.0, PyTorch v2.15.0, and curl minimum write-out version 7.75.0; 6 further sources are pinned to a commit and 6 carry no recorded version. Metadata reviewed 2026-12-26; documentation checked September 2026. The guide records 95 claims: 3 demonstrated by a check that ran; 92 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Self-hosted model servers follow the [ollama.md](ollama.md) pattern: exposing one means someone else's prompts run on your GPU. Most default to local use, but vLLM, TGI, and Triton bind to `0.0.0.0` out of the box, and Triton enables no authentication by default (its native controls, gRPC mutual TLS and shared-secret restricted APIs, do not replace the gateway). Keep every server on loopback or a private network, require an API key where the server supports one, and terminate TLS in front. LocalAI is an OpenAI-compatible model server too, but its bind and authentication controls are documented in [ai-infra-services.md](ai-infra-services.md) rather than here, so the facts live in one place.

## llama.cpp (llama-server)

`llama-server` listens on `127.0.0.1:8080` by default; keep that bind. Require a key, and hand it to the server in a file rather than on the command line: a key expanded into `--api-key` sits in argv, where `ps` and `/proc/<pid>/cmdline` show it to other local accounts for the server's whole lifetime, and quoting does not change that. At the pinned llama.cpp commit, `--api-key-file` reads the keys from a file, one per line, and the pinned README documents no stdin input for them. Create the file once, as the account that runs `llama-server`:

```bash
(
  set -eC
  umask 077
  mkdir -p -- "$HOME/.config/llama-server"
  chmod 700 -- "$HOME/.config/llama-server"
  if [ -e "$HOME/.config/llama-server/api-keys" ] || [ -L "$HOME/.config/llama-server/api-keys" ]; then
    echo 'api-keys already exists in ~/.config/llama-server; nothing written'; exit 2
  fi
  command -v ls >/dev/null || { echo 'ls not found, so the mode of api-keys cannot be checked after the write; nothing written'; exit 2; }
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on ~/.config/llama-server cannot be ruled out; install the acl package; nothing written'; exit 2; }
  case "$(getfacl -d -c -p -- "$HOME/.config/llama-server"; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'the directory ~/.config/llama-server has a default ACL, which a new file inherits in place of umask 077; nothing written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of ~/.config/llama-server; nothing written'; exit 3 ;;
  esac
  openssl rand -hex 32 > "$HOME/.config/llama-server/api-keys"
  case "$(ls -ln -- "$HOME/.config/llama-server/api-keys")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'api-keys is not mode 0600, so other accounts may read it; delete ~/.config/llama-server/api-keys and do not use the key in it'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `getfacl` or `ls` is not found, and with 3 when `getfacl` fails or the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `chmod` or the `openssl` that writes the key, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

`umask 077` applies before anything is written, so the directory is created mode `0700` and the file mode `0600`, unless the directory carries a default ACL, as it does when `~/.config` has one for `mkdir` to copy: a new file then takes its permissions from that ACL in place of the umask, so the key can be readable by the group or by other accounts, and `chmod 700` does not remove a default ACL. So before it writes, the block runs `getfacl -d -c -p` on the directory, which prints the directory's default ACL and nothing else, and refuses when that prints anything or when `getfacl` is not installed, and stops with status 3 when `getfacl` fails; remove a default ACL you do not need with `setfacl -k ~/.config/llama-server` and run the block again. A missing `getfacl` fails closed because the block then cannot tell, before the key exists, whether the file would be private, and a key written to a readable file has to be thrown away; `getfacl` comes from the `acl` package, and where it is not installed the block refuses to run. After the write the block reads the file's permission field from `ls -ln` and fails unless it is exactly `-rw-------` followed by a space or a `.`; any other field fails the check, including the `+`-marked field a named ACL entry produced in the recorded runs. If the check fails, delete the file and do not use the key in it. The other writers in this guide, and those in [chat-uis.md](chat-uis.md) and [image-gen-uis.md](image-gen-uis.md), make the same two checks. Without these checks, each of this guide's five writer blocks wrote its file mode `0644` when `~/.config` carried a default ACL (run in a scratch home directory with bash 5.3.9, acl 2.3.2 and `openssl` stubbed). Those runs covered earlier forms of the five blocks, and their current forms were not re-run. The block makes the directory mode `0700` first and then refuses when `api-keys` already exists in any form (a regular file, a FIFO, or a symlink, dangling or not), so running the block again cannot replace a key your clients already hold; `set -C` also refuses an existing regular file, and the explicit check handles the other forms. As with the other writers in this guide, these checks hold only in owner-only directories no other account can replace. If `openssl` fails, the block leaves an empty file behind: delete it before running the block again, and the launch block below refuses to start on it. The key goes from `openssl` straight into the file, so it never passes through a shell variable or a command line. Add one line per further client key; at the pinned commit a line that begins with `#` is a comment. Clients running as that account on this host can read the same file; give remote clients their copy through your secret store ([secrets.md](secrets.md)). The file holds the key in plaintext at rest, readable by that account, by root, and by any backup that copies it, so keep it and its backups out of source control.

Start the server from the file:

```bash
(
  { unset -n LLAMA_API_KEY LLAMA_ARG_API_KEY_FILE && unset -v LLAMA_API_KEY LLAMA_ARG_API_KEY_FILE; } 2>/dev/null ||
    { echo 'cannot clear LLAMA_API_KEY or LLAMA_ARG_API_KEY_FILE in this shell; not starting'; exit 2; }
  set -- "${!LLAMA_ARG_@}"
  [ "$#" -eq 0 ] || { printf 'LLAMA_ARG_* variables set in this shell:'; printf ' %s' "$@"; printf '; unset them first; not starting\n'; exit 2; }
  grep -q '^[^#[:space:]]' "$HOME/.config/llama-server/api-keys" ||
    { echo 'no key line in ~/.config/llama-server/api-keys; not starting'; exit 2; }
  llama-server -m model.gguf --api-key-file "$HOME/.config/llama-server/api-keys"
)
```

The pinned README also lists `LLAMA_API_KEY` as an environment input for `--api-key` and `LLAMA_ARG_API_KEY_FILE` for `--api-key-file`. The block clears both names first and refuses to start when it cannot (a readonly name in your shell), so an inherited value can neither become a key nor point the server at a different file. It then refuses to start while any other `LLAMA_ARG_*` variable is set in the calling shell, naming each: the pinned README gives most llama-server options an `LLAMA_ARG_*` environment input, `LLAMA_ARG_HOST` for `--host` among them, so an inherited one would start the server differently from what the block shows, on another interface included. Unset them, or start from a clean shell. A key passed through `LLAMA_API_KEY` would stay out of argv but remain readable through `/proc/<pid>/environ` by the same account and by root for the server's whole lifetime; the file avoids that channel.

The block refuses a file with no line that starts with a key character, so a file of blank lines and `#` comments alone is refused, but it cannot tell a real key from other text, and what llama-server does with a file that holds no key line was not checked at the pinned commit. Confirm the key is enforced by probing the llama.cpp backend DIRECTLY on its own host and port from the trusted network (not through the proxy, which returns its own 401/200 regardless): a no-key request must be refused there and a keyed request accepted.

Native TLS exists when the binary is built with OpenSSL (`-DLLAMA_OPENSSL=ON`): `--ssl-key-file` and `--ssl-cert-file` take PEM files ([self-signed.md](self-signed.md) or [free-certificates.md](free-certificates.md)). A reverse proxy per [nginx.md](nginx.md)/[caddy.md](caddy.md) is the alternative when your build lacks SSL support.

## vLLM (OpenAI-compatible server)

vLLM's server requires an API key when one is set: at v0.36.0 `--api-key` sets it, and when that flag is unset the server falls back to the `VLLM_API_KEY` environment variable. Flags move between vLLM releases, so confirm `--api-key` and `--config` in `vllm serve --help` on your installed version. Do not put the key on the command line, where `ps` and `/proc/<pid>/cmdline` show it to other local accounts for the server's whole lifetime. At v0.36.0 `--config` reads the server options from a YAML file inside the process, so put the key in a file only the account running vLLM can read. Create it once, as that account:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -eC
  umask 077
  mkdir -p -- "$HOME/.config/vllm"
  chmod 700 -- "$HOME/.config/vllm"
  if [ -e "$HOME/.config/vllm/server.yaml" ] || [ -L "$HOME/.config/vllm/server.yaml" ]; then
    echo 'server.yaml already exists in ~/.config/vllm; nothing written'; exit 2
  fi
  command -v openssl >/dev/null || { echo 'openssl not found, so the key cannot be generated; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of server.yaml cannot be checked after the write; nothing written'; exit 2; }
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on ~/.config/vllm cannot be ruled out; install the acl package; nothing written'; exit 2; }
  case "$(getfacl -d -c -p -- "$HOME/.config/vllm"; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'the directory ~/.config/vllm has a default ACL, which a new file inherits in place of umask 077; nothing written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of ~/.config/vllm; nothing written'; exit 3 ;;
  esac
  set -- "$(openssl rand -hex 32)"
  [ "${#1}" -eq 64 ] || { echo 'key generation failed; nothing written'; exit 3; }
  case "$1" in *[!0123456789abcdef]*) echo 'key generation failed; nothing written'; exit 3 ;; esac
  printf 'api-key: "%s"\n' "$1" > "$HOME/.config/vllm/server.yaml"
  case "$(ls -ln -- "$HOME/.config/vllm/server.yaml")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'server.yaml is not mode 0600, so other accounts may read it; delete ~/.config/vllm/server.yaml and do not use the key in it'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `getfacl`, `openssl` or `ls` is not found, and with 3 when `getfacl` or key generation fails or the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `chmod` or the write itself, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

The block makes the directory mode `0700` first, then refuses, before it generates a key, when `server.yaml` already exists in any form (a regular file, a FIFO, or a symlink, dangling or not), so a rerun cannot replace a key your clients already hold. It writes nothing unless the generated key is 64 hex characters. `umask 077` creates the directory mode `0700` and the file mode `0600`, and `set -C` still refuses to overwrite an existing regular file. As in the llama.cpp block, it also refuses, before it generates a key, a directory with a default ACL or a missing `getfacl`, and stops with status 3 when `getfacl` fails; after the write it fails unless `ls -ln` shows the file as `-rw-------`; delete a file that fails that check and do not use its key. These checks run before the write, not atomically with it, so they hold only while no other account can replace the directory or any directory above it: run the block in owner-only directories you control, such as your own home directory, never under a path another account can write to. The key passes only through the subshell's positional parameters and the builtin `printf`, never a command line; the block clears inherited traps first because a DEBUG, RETURN or ERR trap from your shell could otherwise read it, and it assumes a clean shell. Start the server with only non-secret values on its command line, substituting your model inside the quotes, and do not add `--api-key` there, which would put the value back in argv:

```bash
(
  { unset -n VLLM_API_KEY VLLM_USE_RUST_FRONTEND && unset -v VLLM_API_KEY VLLM_USE_RUST_FRONTEND; } 2>/dev/null ||
    { echo 'cannot clear VLLM_API_KEY or VLLM_USE_RUST_FRONTEND in this shell; not starting'; exit 2; }
  grep -Eq '^api-key: "[0123456789abcdef]{64}"$' "$HOME/.config/vllm/server.yaml" ||
    { echo 'no generated api-key line in ~/.config/vllm/server.yaml; not starting'; exit 2; }
  vllm serve 'REPLACE_WITH_MODEL' --host 127.0.0.1 --config "$HOME/.config/vllm/server.yaml"
)
```

The launch block clears `VLLM_API_KEY` first and refuses to start when it cannot (a readonly name in your shell), so an inherited value cannot stand in for the key, and it refuses a file with no generated `api-key` line. It clears `VLLM_USE_RUST_FRONTEND` the same way, because with `1` set the v0.36.0 server starts a Rust frontend process and hands it the non-default arguments, `api_key` included, as a JSON `--args-json` value on that process's command line. That release also accepts `auto`, which can first run that binary as a short dry run with the same `--args-json` value, so the key can reach a command line even when the Python frontend then serves. Keep `--config` and the path as two words: the v0.36.0 parser expands the file only when `--config` is an argument of its own, and it accepts `--config=FILE` without reading the file, so that server would start with no key. `--host 127.0.0.1` stays on the command line because it is not secret. vLLM merges the file's values into its argument list inside the Python process, and API server processes it starts receive their arguments through Python's `spawn` pipe rather than a command line, so the key stays out of `/proc/<pid>/cmdline` and `ps`. The HTTP server's startup log prints the non-default arguments with `api_key` redacted, but `vllm serve --grpc` logs its whole argument set unredacted, the key included, so protect that log if you use `--grpc`. The key remains in process memory and in the file (plaintext at rest, readable by that account and by root, so keep it and its backups out of source control). Clients read the key from the file's `api-key` line; give remote clients their copy through your secret store ([secrets.md](secrets.md)). A key passed through `VLLM_API_KEY` would stay out of argv but remain readable through `/proc/<pid>/environ` by the same account and by root for the server's whole lifetime, and in any process that inherits it; the file avoids that channel. This was read in the v0.36.0 source (cited in Sources). The pinned parser class was also run on its own, outside vLLM, with vLLM's logger stubbed and a minimal `serve` parser in place of vLLM's own: with `--config FILE` it turned the generated file's `api-key` line into a one-element key list, and with `--config=FILE` it left the key unset. That run used the parser at commit `dee37d89115db4c94a820a79a78a7828e141c910`, not at v0.36.0. No vLLM server was run.

The key does not cover the whole server. vLLM's own security page states that at v0.36.0 it authenticates only the `/v1`, `/v2`, `/inference`, and `/cohere` path prefixes, and lists `/invocations`, the SageMaker-compatible route, as requiring no key while reaching the same inference capability as the protected `/v1` routes. The same security page lists the profiler routes `/start_profile` and `/stop_profile`, available when profiling is enabled via `--profiler-config`, as likewise unauthenticated at v0.36.0, and a plugin route outside those prefixes as unauthenticated unless the plugin enforces its own check. That page also lists other keyless routes, among them `/generative_scoring`, `/pooling`, `/classify`, `/score`, `/checkpoint/*` (with `--enable-sleep-mode`), `/fault_tolerance/apply` and `/fault_tolerance/status` (with fault tolerance enabled), `/metrics` and `/kv_event_sources`. It says only of `/kv_event_sources` that it may reveal internal transport endpoints (when KV events are configured). At v0.36.0 the RL routes, from `/pause` and `/update_weights` to `/weight_checker` (#51350), and the sleep-mode route `POST /release_kv_cache_memory` (#44890) exist only with `VLLM_SERVER_DEV_MODE=1`. The key covers none of them, so leave that variable unset in production. The v0.35.0 security page instead lists `/pause`, `/resume`, `/update_weights` and `/init_weight_transfer_engine` as keyless on any server that supports the generate task, although the v0.35.0 code already gates them on the same variable. On v0.35.0, refuse those routes at the proxy, or run v0.36.0. vLLM says plainly not to rely on the key alone. The v0.35.0 release notes record a fix for a `--root-path` prefix-matching authentication bypass in `AuthenticationMiddleware` (#52794, notes lines 15 and 101), and at v0.36.0 the key check strips the root path with Starlette's `get_route_path` instead of a plain prefix removal, so if you pass `--root-path`, run v0.35.0 or later. Allowlist only the routes your application needs at the proxy and refuse everything else there, `/invocations` included, rather than assuming the key covers the surface. The vLLM server binds every interface by default: `vllm serve` leaves `--host` unset, which listens on `0.0.0.0` (the startup log shows `http://0.0.0.0:8000`), so pass `--host 127.0.0.1` to keep it on loopback. The vLLM server can terminate TLS natively (`--ssl-keyfile`, `--ssl-certfile`, and `--ssl-ca-certs`, passed through to uvicorn), but fronting it with a TLS proxy or tunnel is the recommended pattern; either way keep the server itself on loopback or a private network. At v0.30.0 the frontend's CORS default was `allowed_origins` `["*"]`, which lets a page from any origin read responses in the browser, and the v0.32.0 release notes say that default changed from `*` to none (#61009), so on a release before v0.32.0 pass `--allowed-origins '[]'` unless browser clients need access. At v0.36.0 `allowed_origins` defaults to an empty list, so browsers get no cross-origin access until you list exact origins, for example `--allowed-origins '["https://app.example.com"]'` (a JSON list), and never `*` with `--allow-credentials`. At v0.36.0 `--trust-request-chat-template` is a common frontend argument (`trust_request_chat_template`, default false, in `entrypoints/common/cli_args.py`), so without it the HTTP frontend uses only the `--chat-template` or tokenizer template. The v0.33.0rc3 release notes say the Rust frontend also needs that flag to accept a request-supplied chat template (#62673, notes lines 97 and 115). The v0.34.0 release notes say `/v1/systemone` honors the flag and rejects request-supplied templates without it (#64503, notes lines 354 and 391), so leave the flag off on either frontend unless every client is trusted. The v0.32.0 release notes fix chat template resource exhaustion (#50300, notes line 94) and name it GHSA-4hhp-h66f-j5j7. The advisory published under that id is another flaw, file reads and server-side requests by one multimodal processor, fixed in v0.26.0. With the v0.32.0 fix, templates are validated statically and rendered under a timeout, a `chat_template` sent in Responses `chat_template_kwargs` is rejected, and the Rust frontend caps template execution. The v0.33.0rc3 release notes narrow that Rust frontend cap, the MiniJinja fuel limit, to request-supplied templates (#62374, notes line 97). At v0.36.0 `envs.py` says the same of `VLLM_CHAT_TEMPLATE_FUEL` (default 500000, 0 disables it): the server's own template has no limit. Run v0.32.0 or later on either frontend if clients can reach a chat or Responses endpoint.

### Multi-node and data-parallel deployments

At v0.36.0, `--host` controls the frontend listener, not all the engine's network traffic. Multi-node deployments must run on an isolated network with firewall rules that admit internal traffic only from trusted cluster members. The HTTP API key and frontend TLS do not authenticate or encrypt the internal TCPStore, ZMQ or collective-communication channels. A private IP alone does not establish that isolation. When Ray is the backend, apply [ray.md](ray.md) as well; vLLM treats the Ray cluster as one trust domain.

The listeners depend on the backend and topology:

- vLLM's security page warns that PyTorch TCP initialization creates a TCPStore listening on all interfaces by default; do not infer its bind from the advertised master address. `StatelessProcessGroup.create()` explicitly binds the supplied address on rank zero when no listening socket is supplied; other stateless initialization paths can delegate to ordinary rendezvous. Multi-node multiprocessing uses `--master-addr` and `--master-port` (default port 29501). Data-parallel group initialization can allocate additional ports, and Ray V2 creates a store on port zero. At v0.36.0, when the DP size is above one, online DP rank 0 with local engines and without elastic expert parallelism also holds a coordination TCPStore created with the DP master address and a kernel-assigned port. On a single node with that store, the DP world-group TCPStore binds port zero; on more than one node it uses the master address and master port. vLLM creates Gloo and device-backend groups; their transport sockets depend on PyTorch and the selected backend and must be inventoried at runtime.
- Engine clients use unauthenticated ZMQ sockets. The multiprocessing DP launch path uses a startup-scoped TCP handshake on `--data-parallel-address` and `--data-parallel-rpc-port` (default port 29550) when engines are remote or elastic expert parallelism is enabled; otherwise the handshake uses IPC. The Ray DP launch path bypasses that handshake constructor. Request/result channels use dynamic TCP ports when clients need remote engines; co-located channels normally use IPC, with an elastic expert-parallelism exception. When online DP needs a coordinator, its frontend and engine channels use IPC or dynamic TCP ports according to locality. The DP address defaults to loopback for the multiprocessing backend unless a master address is supplied; Ray uses the detected node IP. Worker message queues add a dynamic TCP listener only when remote readers exist, using vLLM's detected node IP for multiprocessing and Ray's node IP for Ray V2. `--headless` removes the HTTP frontend, not the internal channels required by that topology.
- KV-transfer listeners are connector-specific and opt-in. The NIXL handshake defaults to `localhost`, port 5600 plus the data-parallel index, and starts when handshake metadata is supplied. Mooncake's producer functionality, including `kv_both`, starts a bootstrap server on `0.0.0.0`, port 8998, at the designated TP/PP/DP rank, and producer worker side channels use the detected node IP and dynamic ports. Consumer-only workers do not start those producer listeners. These vLLM control paths add no peer authentication; this is not an audit of the native transfer libraries. Audit the selected connector and its transfer library; there is no universal KV-transfer bind switch. vLLM's security page says the P2P secondary KV-offload tier (`OffloadingConnector` with `TieringOffloadingSpec` and a `p2p` secondary tier) accepts peer addresses from `kv_transfer_params` in API requests and opens ZeroMQ peer sessions, bounded by `VLLM_P2P_MAX_PEERS` (default 128) and timeouts. At v0.36.0 `envs.py` gives the tier's control socket its own bind settings: `VLLM_P2P_SIDE_CHANNEL_HOST`, default `localhost` (loopback only), which it says must be set to the node IP for cross-host P2P, and `VLLM_P2P_SIDE_CHANNEL_PORT`, default 5710. At v0.36.0 the tier binds one ZeroMQ socket to that host for each data-parallel replica, at the base port plus the data-parallel index. For cross-host P2P set that host to the node's isolated-network IP, admit port 5710 and each replica's port only from trusted peers, and confirm the bind on a running node. From v0.25.0 until the v0.36.0 fix, a late message on a reused request ID could complete another load with invalid KV state (GHSA-h27m-wg45-v2gf). The advisory names v0.36.0 as the fix and says to restrict P2P peer communications to the intended trusted deployment network. The v0.32.0 release notes record the peer limit and timeouts as the fix for GHSA-frvg-qw88-hww9 (#51504, notes line 96) and name the timeouts: `VLLM_P2P_HANDSHAKE_TIMEOUT_S` (default 30 seconds) and `VLLM_P2P_IDLE_TIMEOUT_S` (default 300 seconds), beside `VLLM_P2P_MAX_PEERS` (default 128). At v0.36.0 the security page lists a fourth bound, `VLLM_P2P_TRANSFER_STALL_TIMEOUT_S` (default 20 seconds, 0 disables it), after which a peer with a stalled WRITE is treated as faulted and its session torn down. The page also says idle eviction runs only when remaining peer slots are within 8 of `VLLM_P2P_MAX_PEERS`, and that 0 disables it. For sensitive deployments the page suggests a reverse proxy that strips or validates `kv_transfer_params`; for public-facing ones it suggests lowering `VLLM_P2P_MAX_PEERS` to the expected peer count.
- Optional `--grpc` replaces HTTP with an unauthenticated, unencrypted gRPC server on `--host`/`--port`, default `0.0.0.0:8000`. The v0.35.0 release notes deprecate the legacy `grpc_server` for removal in v0.37.0 (#66688). Separately, `--grpc-port` (Rust frontend only, it needs `VLLM_USE_RUST_FRONTEND` set to `1`, or to `auto` at v0.36.0, and cannot be combined with `--grpc`) adds a gRPC listener on `--host`, every interface when `--host` is unset, or 127.0.0.1 with `--uds`. The v0.32.0 release notes list `--grpc-port` among the Rust frontend's additions (#59659, notes line 91). The v0.35.0 release notes say the Rust frontend refuses unimplemented env-only settings at launch (#70332, notes line 129), so a setting it does not implement stops startup rather than being ignored. vLLM's security page says that gRPC interface "does not implement authentication, authorization, or encryption" and should not be exposed to untrusted clients. At v0.36.0 it serves `Inference`, `Control` and `KvEvents`, and the page says a client that reaches the port can run inference and pause generation without credentials. With KV cache events enabled, that client can also read other users' prompt and output tokens through `KvEvents.SubscribeKvEvents`. With both enabled, engines on other nodes also publish those events on a TCP port on their node IP, so restrict those ports like the gRPC port. `--data-parallel-multi-port-external-lb` also adds a health supervisor after the child servers become ready, without an API-key check, on `--host`, default port 9256 (`--data-parallel-supervisor-port`), alongside one API port per local rank. The supervisor also accepts the frontend TLS options.

Set `VLLM_HOST_IP` to each node's own isolated-network IP; automatic detection can select a public-facing interface and falls back to `0.0.0.0`. Set `--data-parallel-address` to the head node's isolated-network IP and use the same `--data-parallel-rpc-port` on participating nodes. For multi-node multiprocessing, set `--master-addr` to the intended master IP too. `VLLM_PORT` is a starting point for the open-port allocator, not a firewall port range: sockets that bind port zero still receive dynamic ports. `VLLM_DP_MASTER_IP` and `VLLM_DP_MASTER_PORT` populate the environment-driven DP fallback, for example offline SPMD; they are not substitutes for the serving flags. Setting `VLLM_DP_MASTER_PORT` also reserves ten ports starting at that value in the common open-port allocator, so its effects are not confined to offline DP. NIXL has separate `VLLM_NIXL_SIDE_CHANNEL_HOST` and `VLLM_NIXL_SIDE_CHANNEL_PORT` settings; `VLLM_MOONCAKE_BOOTSTRAP_PORT` changes Mooncake's bootstrap port, not its wildcard bind.

Single-GPU serving normally uses a file store and local engine IPC at v0.36.0. The TCP-store exception that v0.35.0 made for ROCm AITER custom all-reduce is gone. This is not a guarantee that no other socket listens: vLLM still creates Gloo groups. Inventory the running processes and test the firewall on single-host deployments too.

## Hugging Face Text Generation Inference (TGI)

`text-generation-launcher` listens on `0.0.0.0:3000` by default (as of v3.3.7; `--hostname`, env `HOSTNAME`; `--port`, env `PORT`). The image built from the repository's main `Dockerfile` sets `PORT=80`, so a bare container listens on port 80 instead, and on every interface: Docker sets `HOSTNAME` to the container's hostname (by default its short ID), which is not an IP address, and the router then falls back to `0.0.0.0`. Bind it to loopback (substitute your model ID inside the quotes in the block below), or publish nothing from the container network except the proxy:

Lifecycle note, as of September 2026: the TGI repository is in maintenance mode and was archived on 2026-03-21 (read-only). Hugging Face recommends vLLM, SGLang, or local engines such as llama.cpp going forward. A server that no longer receives fixes belongs behind the same controls as any other, and on a migration list.

```bash
text-generation-launcher --model-id 'REPLACE_WITH_MODEL_ID' --hostname 127.0.0.1 --port 3000
```

The launcher reference lists `--api-key` (env `API_KEY`) without describing it. At v3.3.7 the launcher takes that value from the flag or from `API_KEY` and then starts the router with it as a `--api-key` argument, so however you supply it, the key is readable through the router process's `ps` and `/proc/<pid>/cmdline` by other local accounts while TGI runs; no launcher input avoids that, and passing it through the environment does not help. TGI's native key is a control for network clients, not for other users of the host: run it where no account you do not trust can list its processes, and enforce the bearer check at the proxy. The router source shows what it does: when set, requests to the standard inference `base_routes` must carry a matching `Authorization: Bearer <key>` header or receive 401, while the health, info, and metrics routes stay unauthenticated. Builds that enable the KServe (`/v2/...`) endpoints register them outside that key middleware, `/v1/models` sits outside it too, and the Vertex feature route configured through `AIP_PREDICT_ROUTE` is registered after the auth layer as well, so those paths are unauthenticated; allowlist the routes you use and enforce the bearer check at the proxy. Treat it as a second layer and enforce the bearer check at the proxy too (pattern in [ollama.md](ollama.md)). The launcher has no TLS option, so front TGI per [nginx.md](nginx.md)/[caddy.md](caddy.md). The Prometheus listener (`--prometheus-port`, default 9000) is unauthenticated as well; keep it private.

## SGLang

`python -m sglang.launch_server` listens on `127.0.0.1:30000` by default (`--host`, `--port`; values as of v1.0.1); keep that bind unless rule 3 or 4 below applies. `--api-key` sets the key the OpenAI-compatible endpoints require, and `--admin-api-key` separately protects administrative endpoints, which then require `Authorization: Bearer <admin key>`. The v1.0.0 release notes say that weight updates, LoRA loading, profiling and similar endpoints return 403 unless an admin key is set, and accept only that key (#49896). At v1.0.1, as at v0.5.20 and v0.5.23 with one tokenizer worker, `/flush_cache` and `/abort_request` take the admin key when one is set, else the API key, and no key when neither is set. Before v1.0.0, so also at v0.5.23, the last v0.5 release, a server with no admin key let the API key alone unlock the weight-update endpoints, and a server with no keys left them open. Before v1.0.0, a server with `--tokenizer-worker-num` above 1 refuses an API key and ignores the admin key (#49894): use one worker, or upgrade. Do not put either value on the command line: there it is readable through `ps` and `/proc/<pid>/cmdline` by other local accounts for the server's whole lifetime. At v1.0.1, `--config` reads the server options from a YAML file instead. A YAML file that still sets a flag removed at v1.0.0 stops startup with a message; the two key names used here are not removed. From v1.0.0, `SGLANG_ADMIN_API_KEY` can supply the admin key when the flag is unset, but `/proc/<pid>/environ` then shows it to the same account and root. The v0.5.20 environment registry does not list that variable, so do not rely on it on an older release. Neither that registry nor the v1.0.1 one has an entry for the API key, so put both keys in a file that only the account running SGLang can read. Create it once, as that account:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -eC
  umask 077
  mkdir -p -- "$HOME/.config/sglang"
  chmod 700 -- "$HOME/.config/sglang"
  if [ -e "$HOME/.config/sglang/server.yaml" ] || [ -L "$HOME/.config/sglang/server.yaml" ]; then
    echo 'server.yaml already exists in ~/.config/sglang; nothing written'; exit 2
  fi
  command -v openssl >/dev/null || { echo 'openssl not found, so the keys cannot be generated; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of server.yaml cannot be checked after the write; nothing written'; exit 2; }
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on ~/.config/sglang cannot be ruled out; install the acl package; nothing written'; exit 2; }
  case "$(getfacl -d -c -p -- "$HOME/.config/sglang"; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'the directory ~/.config/sglang has a default ACL, which a new file inherits in place of umask 077; nothing written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of ~/.config/sglang; nothing written'; exit 3 ;;
  esac
  set -- "$(openssl rand -hex 32)" "$(openssl rand -hex 32)"
  [ "${#1}" -eq 64 ] || { echo 'key generation failed; nothing written'; exit 3; }
  [ "${#2}" -eq 64 ] || { echo 'key generation failed; nothing written'; exit 3; }
  case "$1$2" in *[!0123456789abcdef]*) echo 'key generation failed; nothing written'; exit 3 ;; esac
  printf 'api-key: "%s"\nadmin-api-key: "%s"\n' "$1" "$2" > "$HOME/.config/sglang/server.yaml"
  case "$(ls -ln -- "$HOME/.config/sglang/server.yaml")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'server.yaml is not mode 0600, so other accounts may read it; delete ~/.config/sglang/server.yaml and do not use the keys in it'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `getfacl`, `openssl` or `ls` is not found, and with 3 when `getfacl` or key generation fails or the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `chmod` or the write itself, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

The block writes nothing unless both generated keys are 64 hex characters, because SGLang serves ordinary requests whenever the API key is empty, even when `--admin-api-key` is set, so an empty value would leave the OpenAI-compatible endpoints open. `umask 077` creates the directory mode `0700` and the file mode `0600`. The block makes the directory mode `0700` first and then refuses, before it generates a key, when `server.yaml` already exists in any form (a regular file, a FIFO, or a symlink, dangling or not), so a rerun cannot replace keys your clients already hold; `set -C` also refuses an existing regular file, and the explicit check handles the other forms. These checks hold only in owner-only directories no other account can replace. As in the llama.cpp block, it also refuses, before it generates the keys, a directory with a default ACL or a missing `getfacl`, and stops with status 3 when `getfacl` fails; after the write it fails unless `ls -ln` shows the file as `-rw-------`; delete a file that fails that check and do not use its keys. The keys pass only through the subshell's positional parameters and the builtin `printf`, never a command line; the block clears inherited traps first because a DEBUG, RETURN or ERR trap from your shell could otherwise read them, and it assumes a clean shell. Start the server with only non-secret values on its command line, substituting your model path inside the quotes, and do not add `--api-key` or `--admin-api-key` there, which would put the values back in argv:

```bash
python -m sglang.launch_server --model-path 'REPLACE_WITH_MODEL_PATH' --config "$HOME/.config/sglang/server.yaml"
```

**Firewall rule for every SGLang host.** The two keys protect the HTTP port only, so block the other ports.
1. **Every host:** allow only the inbound ports you serve on purpose, such as SSH and the reverse proxy's. Block every other inbound port, over IPv4 and IPv6, at the host firewall ([host.md](host.md)) or the cloud's ([cloud-firewalls.md](cloud-firewalls.md)). A loopback `--host` is not enough: the start command above also opens a port for PyTorch's rendezvous store, which listens on every interface whatever `--host` says and checks no key.
2. **No proxy, or a proxy on this host:** keep `--host` on loopback.
3. **Proxy on another host:** set `--host` to this server's private address and open `--port` to the proxy's address only. Some ports of the table then listen on that address too, on a diffusion server the scheduler port: keep them blocked, from the proxy too. At v1.0.1 the one exception is a further listener of the HTTP API (the `SGLANG_RUST_SERVER` row): with both keys set as above, you may open it to the proxy as you open `--port`.
4. **Several hosts:** put them on a private network. On each host, also admit all TCP ports from the private addresses of the deployment's other hosts, and from no other address but a proxy's as in 3. A proxy on one of these hosts counts as a deployment host: for its address rule 4 applies, not the block in rule 3. This includes SSH between them; if you do not want that, leave port 22 out. An option whose port is on the `--host` address needs the private address there, not loopback.

After a start, `ss -tlnp` lists the listening TCP ports of the host and changes nothing. The store was read in the source of SGLang v1.0.1 and of the PyTorch 2.15.0 it pins, not run.

Clients read the API key from the file's `api-key` line; give the admin key only to the operators who use the administrative endpoints. SGLang turns the file's values into an internal argument list before parsing them; that list lives inside the Python process, not in the kernel's `/proc/<pid>/cmdline`, so the keys stay out of `ps`. They remain in process memory and in the file (plaintext at rest, readable by that account and by root, so keep it and its backups out of source control), and at v1.0.1 SGLang no longer hands them out. There the INFO `server_args=` startup log, `/server_info` and its deprecated alias `/get_server_info` show `<redacted>` for both keys, and so does the `launch_command` field. This was read in the pinned source (cited in Sources), not run.

Before v1.0.0 a holder of the API key can read the admin key. From v0.5.8 through v0.5.23, `/server_info` and `/get_server_info` return both keys, and the TLS key-file password when one is set. The advisory names v1.0.0 as the first release that redacts them (GHSA-r8xv-p3w3-58q4, CVE-2026-15977). At v0.5.20 and v0.5.23 the startup log holds both keys too; the v1.0.0 release notes add the log redaction (#48518). Run v1.0.0 or later, or v1.0.1 or later for a diffusion server, and rotate keys and passwords that an older server may have exposed. Until then, block both routes at the reverse proxy and protect the startup log.

On every release, admit only trusted clients to the native gRPC port (`--grpc-port` or `SGLANG_GRPC_PORT`) if you enable it. Before v1.0.0, blocking the HTTP routes does not cover its `GetServerInfo`. From v0.5.20 the server refuses to start with the port when either key is set, because that listener bypasses the HTTP key check. Before v1.0.0, the legacy `--smg-grpc-mode` and `--grpc-mode` listen on `--port` plus 10000 by default and skip that refusal. The file above therefore rules native gRPC out, and a server started without keys to allow it leaves that port and the ordinary HTTP routes open. At v1.0.1 `--grpc-mode` works only with `--encoder-only`.

The table names the other ports that SGLang v1.0.1 opens, read in its source and not run. It leaves out what that source does not settle: the KVCR storage backend, and ports that libraries such as Mooncake, NIXL or Ray open. The diffusion web UI (`--webui-port`, default 12312) is given no login and no address, so Gradio decides: 127.0.0.1 unless `GRADIO_SERVER_NAME` sets another address (read at Gradio 6.34.0, a version SGLang does not pin). Leave `GRADIO_SHARE` unset and do not start the web UI in a hosted notebook, because Gradio then opens a public link. The list may not be complete, so block by the rule above, not by this table. For a language model server that uses none of the options in the first column, only the first row applies. A diffusion server without `--disagg-role` has the row 'Any other diffusion server', and on several GPUs the first row too.

| Option | Port | What answers there without a key |
|---|---|---|
| Every start of a language model or encoder server, and diffusion on several GPUs | Language model and encoder: the port of `--dist-init-addr`, else `--nccl-port`, else a free port, normally from 22000 to 29999. Diffusion: `--master-port` (default 30005) or a free port if that one is taken, and on several hosts the port of `--dist-init-addr`. `--moe-a2a-backend nixl` and `--elastic-ep-backend mooncake` add `SGLANG_TCP_STORE_PORT` (default 29600) | The rendezvous store of the rule above; the last two options open a second one |
| `--attn-dp-size` above 1 | With `--dist-init-addr`, the port of that address plus 1, 2, 5, 6 and 13, and a free port for each data-parallel rank; with `SGLANG_RUST_SERVER`, plus 7 and up in place of the free ports. Without `--dist-init-addr`, the port exchange alone listens beyond loopback, on the `--host` address at `--port` plus 13, and `--elastic-ep-backend` keeps it open | The server's internal sockets for requests, results, load reports and the port exchange at startup |
| `--disaggregation-mode prefill`, or either mode with `--enable-pd-role-switch` | `--disaggregation-bootstrap-port` (default 8998) on the `--host` address; with `SGLANG_RUST_SERVER`, normally `--port` itself | The registry of the prefill workers: `/route`, `/register_dp_rank` and `/query_dp_ranks`. On `--port` and on any further HTTP listener, keep these routes off the proxy's allowlist |
| `--disaggregation-mode prefill` or `decode` | A free port for each rank on the host's network address, and one more with pipeline parallelism | The messages that prefill and decode ranks exchange about KV cache transfers |
| `--kv-events-config` with the `zmq` publisher | 5557 plus the data-parallel rank, on every interface by default, and the `replay_endpoint` port, offset the same way, if you set one | A feed of KV cache events that hold prompt token ids; the replay port sends recent ones again. For a consumer on the same host, give both endpoints a loopback address and set `"bind": true` |
| `DUMPER_SERVER_PORT` (a debugging aid) | That port and a free port for each rank, on every interface; the value `reuse` drops only the first | The debug dumper's control routes, and the sockets that pass them on to each rank |
| `--enable-elastic-expert-backup` with `--elastic-ep-backend` | `SGLANG_BACKUP_PORT_BASE` (default 10000) plus twice the node rank, and the port after it, on the host's network address | The start and announcement messages of the expert weight backup |
| The mini 3FS metadata server, which you start on its own for the `hf3fs` storage backend | 18000 on every interface, unless its own `--host` and `--port` say otherwise | HTTP routes that look up, allocate, delete and clear the records of cached pages |
| `--remote-instance-weight-loader-start-seed-via-transfer-engine` | `--engine-info-bootstrap-port` (default 6789) on the `--host` address of the first node | HTTP routes that read and register each rank's weight transfer details |
| `--encoder-only` with `--grpc-mode` | `--port` | The encoder over plaintext gRPC in place of HTTP; it checks neither key |
| `--grpc-port` or `SGLANG_GRPC_PORT`, which need `SGLANG_RUST_SERVER` | That port, and the ports after it when one node runs several listeners, one for each data-parallel rank after the first on that node | The native gRPC service described above |
| `SGLANG_RUST_SERVER` with data parallelism | The ports after `--port`, one for each data-parallel group after the first on that node | Further listeners of the HTTP API, with the same key check as `--port`; open them only as you open `--port`, with both keys set |
| `--language-only` | `--encoder-bootstrap-port` (default 8997) on the `--host` address, and free embedding ports on the language workers | The registry of encoder servers, and the sockets that take embeddings. Rule 4 admits the deployment's hosts to both. To narrow that, admit only the encoder hosts and the deployment's language workers to the first, and only the encoder hosts to the second |
| `--disagg-role server` (diffusion) | `--scheduler-port` (default 5555, which SGLang moves to a random port from 5555 to 5655, or further if that one is busy, unless `--strict-ports` is set; pass your own port and `--strict-ports`) and the three ports after it on the `--host` address; `--prompt-encoder-urls` and `--image-encoder-urls` use the two ports after those | The request socket, and the sockets that take the roles' results |
| Any other `--disagg-role` (diffusion) | `--scheduler-port`, moved as in the row above, on every interface, whatever `--host` says, and the first free port from `--scheduler-port` plus 100, which follows the next row | The role's work socket and its own scheduler socket |
| Any other diffusion server, one GPU included, `--stage-deployment` too, when `--host` is a specific IPv4 address or hostname that is not loopback | `--scheduler-port`, moved as described above, and one port more for each further replica | The scheduler socket |
| `--stage-role` (diffusion) | The address in `--stage-endpoint` | The stage worker's request socket |
| `--gated-launch-port` | That port on the `--host` address of the first rank's node | `/gate/activate`, which lets a waiting start go on, and `/health` |
| The `supernode` storage backend with `ready_event_endpoint` | The address you set; its separate TCP control port asks for mutual TLS | A publisher of ready events |
| Rarer cases: `--load-publish-endpoint`; `--enable-metrics` on a diffusion role; `SGLANG_OPT_SCHEDULER_SHM_SYNC_LEADER_TCP` | In that order: the port you set, or with `auto` the ports after the KV event range, plus the data-parallel rank, on every interface; `--port`; a free port that closes after one connection | In that order: load figures; metrics; a link between two hosts |

**Only with several hosts:**

| Option | Port | What answers there without a key |
|---|---|---|
| One tensor-parallel group over several nodes | A free port on the network address of the sending node | The broadcast of requests and other objects from that node to the others |
| `--node-rank` above 0 | `--port` | Health and metrics routes |

`SGLANG_ZMQ_ALLOWED_PEERS` takes a comma-separated list of peer IP addresses, and while it is empty, the default, every peer is admitted. It covers only the sockets in the `--attn-dp-size` row. It does not cover the rendezvous stores, the HTTP and gRPC listeners or the sockets in any other row, so it does not replace the firewall rule. [CVE-2026-93034](https://www.cve.org/CVERecord?id=CVE-2026-93034) describes arbitrary code execution through SGLang's ZMQ message decoder, remotely exploitable when data-parallel attention runs with a non-loopback `--dist-init-addr`; its record lists versions up to v0.5.20. The record names no fixed release, so keep the firewall on later versions too.

On every release, have the reverse proxy allow only the routes your clients need and refuse every other route, the same allowlist the vLLM section prescribes. At v1.0.1 the API key is enough for `/server_info` and `/get_server_info`, and with no API key set they need none, even if an admin key is set, so keep both off that allowlist. `/health`, `/liveness`, `/ready` and `/metrics` paths answer without a key at v1.0.1. Before v1.0.0 the key check skips WebSocket requests, so `/v1/realtime` answers without a key even when one is set (#49894): refuse that route at the proxy, or upgrade.

Two SGLang servers do not enforce both keys:

- The diffusion server has no key check before v1.0.1, v1.0.0 included. Run v1.0.1 or later for it, or admit only trusted clients to its port.
- The encoder server (`--encoder-only`) ignores `--api-key`. At v1.0.1 `/encode`, `/send`, `/scheduler_receive_meta_data` and `/scheduler_receive_url` answer without a key, and at v0.5.23 every route does. Use a firewall that admits only the other hosts of that deployment to its port.

The advisories below bear on keys and listeners, and each names its fixed release:

- v1.0.0: the weight-transfer endpoints need the admin key; before it, a server without keys let any client that reached the port read or replace model weights (GHSA-cpqq-22v3-2wfm).
- v0.5.23: SGLang rejects legacy `.tar` checkpoints; before it, a crafted one ran code when loaded as the startup model, as a LoRA adapter or through `/update_weights_from_disk`, so load only checkpoints you trust (GHSA-f4vj-wx52-xw47).
- v0.5.23: a diffusion server with a video model no longer runs code from a checkpoint the client names in `frame_interpolation_model_path`; before it, strip that field at the proxy, from WebSocket messages too, or admit only trusted clients (GHSA-6c2x-4694-jcfw).
- v0.5.22: `/load_lora_adapter_from_tensors` and `/set_trace_level` honor a configured admin key; before it, the API key was enough for both, and with only an admin key set neither needed a key (GHSA-g9rw-rvrw-h747, GHSA-q2qw-8xmh-cvvp).
- v0.5.21: crafted tensor data sent to `/update_weights_from_tensor` or, with LoRA enabled, `/load_lora_adapter_from_tensors` no longer runs code in the server (GHSA-fpcf-r8v9-57v9).
- Internal sockets without authentication could also run code: the encoder receiver before v0.5.21 (GHSA-xmq5-469h-5mwf) and the diffusion disaggregation server before v1.0.0 (GHSA-fm7p-7wpc-xq28). Both advisories ask you, in every version, to admit only trusted hosts to these ports, which the table above names.
- The diffusion scheduler socket was exposed by a wildcard `--host` before v0.5.22 (GHSA-f86f-x7qc-88rq). The exposure through a specific address, given in the table above, remains in every version, so block every scheduler port at the firewall, except from the deployment's hosts under rule 4.

Requests can carry image, video and audio URLs that the server fetches. At v1.0.1 a URL that points to a private, loopback, link-local or cloud metadata address gets a 400 by default (#51738). A host named in `--allowed-media-domains` is exempt from that block, and setting the flag refuses every other host, so list only hosts whose DNS you trust. Leave `--allow-private-media-hosts` off, since it lifts the block for every host. `--allow-private-media-hosts` lifts the block for the diffusion server too. The notes list the block as a v1.0.1 change, so on an older release restrict the server's egress as [egress-metadata.md](egress-metadata.md) describes.

Native TLS exists: `--ssl-keyfile` and `--ssl-certfile` take PEM files ([self-signed.md](self-signed.md) or [free-certificates.md](free-certificates.md)), `--ssl-ca-certs` names a CA bundle, and `--enable-ssl-refresh` hot-reloads renewed certificates (flags read at v1.0.1). A reverse proxy remains the simpler choice when you already run one.

## NVIDIA Triton Inference Server

`tritonserver` starts three listeners on `0.0.0.0`: HTTP on 8000, gRPC on 8001, and Prometheus metrics on 8002. No authentication is enabled by default: its optional gRPC mutual TLS and restricted-API shared secrets can cover inference as well as model control, but do not replace the gateway. NVIDIA's secure deployment guidance is that Triton is a microservice that is "not exposed directly to an untrusted network": a dedicated gateway or proxy (NGINX, Envoy, Istio, Kong are the examples given) handles authorization, access control, and encryption, and Triton "handles only trusted, validated requests". Bind each listener privately and disable the protocols you do not use:

```bash
tritonserver --model-repository=/models --http-address=127.0.0.1 --grpc-address=127.0.0.1 --metrics-address=127.0.0.1
```

`--allow-http` and `--allow-grpc` default to true; NVIDIA recommends setting either to false when not required, and `--allow-metrics` switches off the metrics listener. For gRPC, `--grpc-use-ssl` with `--grpc-server-cert` and `--grpc-server-key` enables a TLS channel, and `--grpc-use-ssl-mutual` requires client certificates. HTTP has no TLS option; the proxy provides it. `--http-restricted-api` and `--grpc-restricted-protocol` fence the API groups you name (model-repository control, and inference too if you list it) behind a shared-secret header, a useful second layer against network clients but not a substitute for the gateway. The secret is part of the flag's value (`--http-restricted-api=<API_1>,<API_2>:<restricted-key>=<restricted-value>`), and the pinned parser shows how these flags consume it: `getopt_long` reads argv, both handlers pass `optarg` to `ParseRestrictedFeatureOption`, and `ParseGenericConfigOption` extracts the value after `=` as a literal string. That path does not interpret the value as a file name or an environment-variable name. Passing a secret in these flags puts it in argv, where local command-line readers may see it through `ps` or `/proc/<pid>/cmdline`; quoting does not remove it. Command-line auditing on the host (auditd `EXECVE` records, for example) can also record the value and keep it after the process exits. Under an orchestrator the same value also sits in the workload definition (a Kubernetes pod spec's `args`, for example) for everyone who can read it. A server's shared secret is neither throwaway nor short-lived, so it is no secret from other accounts on the host: do not rely on it as a control against them. Enforce authorization at the reverse proxy or gateway in front of Triton, which is the control, and treat the restricted-API value only as a check against network clients that reach Triton past it; rotate the value whenever an account you do not trust could have read it, or a command-line audit record holding it could have reached one. If you do not load and unload models at run time, leave `--model-control-mode` at its default, `none`, under which the model-control API returns an error for load and unload requests, whatever the secret. Builds with cloud endpoints add conditional listeners beyond these three: `AIP_MODE=PREDICTION` enables a Vertex AI endpoint (its port is `AIP_HTTP_PORT`, otherwise 8080), and a SageMaker endpoint may also be present, so disable the ones you do not use or add them to the bind inventory and the checks below.

At the pinned commit (first shipped in v2.69.0), every restricted category defaults to unrestricted: `health`, `metadata`, `inference`, `shared-memory`, `model-config`, `model-repository`, `statistics`, `trace`, and `logging`. Model control is only one part of that surface. These defaults apply when the corresponding feature is compiled in:

| Category | Exposure without a restriction |
| --- | --- |
| `health`, `metadata`, `inference` | Server/model health and metadata, inference, and HTTP `generate`/`generate_stream` requests need no key. |
| `logging` | Read the log settings and file path; change info/warning/error logging, verbosity, and format. A request cannot change `log_file`. |
| `trace` | Read global or per-model settings, including, in the default `triton` mode, the trace file path; change level, rate, count, and log frequency. A request cannot change `trace_file`. Tracing starts OFF with no file path in the default `triton` mode, so enabling it through the API fails until startup supplies a path, for example `--trace-config triton,file=/var/log/triton/trace.json`. That flag leaves the level OFF; `--trace-config level=TIMESTAMPS` enables it at startup, and an unrestricted client can enable or change it later once the configuration is valid. The settings API itself is not disabled by OFF. |
| `shared-memory` | Read system/CUDA region status. Registration, unregistration, and inference use are disabled by default (`--allow-client-shm=false`); `--allow-client-shm=true` enables them. Clients can then register system shared-memory objects or CUDA IPC handles for tensor input/output and unregister regions. CUDA also requires GPU support; the protocol documentation lists no shared memory on Windows and no CUDA shared memory on Jetson. |
| `model-repository` | List repository models, including unloaded models. Load/reload and unload require `--model-control-mode=explicit`; `none` (default) and `poll` do not enable those API operations. Load accepts a JSON-string `config` override and inline `file:VERSION/FILE` contents (base64 over HTTP, bytes over gRPC, with `config` required); unload can include `unload_dependents=true`. |
| `statistics`, `model-config` | Read per-model/version inference statistics and model configuration. Model control mode does not protect these reads or the repository index. Statistics require a build with statistics support. |

Restrictions are per category and per protocol, not a single admin switch. Repeat a flag for disjoint groups with different keys; a category cannot appear in two groups for the same protocol. This syntax example covers all nine categories with a value held by the gateway, which must not give that administrative value to ordinary inference clients:

```text
--http-restricted-api=health,metadata,inference,shared-memory,model-config,model-repository,statistics,trace,logging:gateway-key=REPLACE_WITH_GATEWAY_VALUE
--grpc-restricted-protocol=health,metadata,inference,shared-memory,model-config,model-repository,statistics,trace,logging:gateway-key=REPLACE_WITH_GATEWAY_VALUE
```

Replace the placeholder through your deployment's secret handling, subject to the argv exposure above. HTTP expects `gateway-key: VALUE`; gRPC expects metadata `triton-grpc-protocol-gateway-key: VALUE`, because Triton prefixes the configured key. Missing or wrong values receive HTTP 403 or gRPC `UNAVAILABLE` with a restriction message. Restricting `health` also requires the header on health probes. These rejections apply to the standard HTTP and gRPC handlers; two cloud endpoints at the pinned commit fall outside them. With the SageMaker listener enabled, a multi-model endpoint's `POST /models/{model}/invoke` runs inference with no restriction check, so gateway authorization and network isolation must cover it, or disable the SageMaker listener. The Vertex AI prediction route dispatches to other handlers named in the `X-Vertex-Ai-Triton-Redirect` request header, `metrics` among them with no restriction check, so a gateway that attaches the administrative value to Vertex prediction requests must strip or reject that header from ordinary clients.

The metrics listener is separate: `GET /metrics` (also `/metrics/`) on 8002 returns Prometheus text with no authentication, and neither restricted flag covers it. Keep it private or use `--allow-metrics=false`. Keep the gateway's route allowlist narrow even when every category is restricted.

## LM Studio (local server)

LM Studio's developer server is a desktop feature. The documentation addresses it at `http://localhost:1234` throughout (the port is a field in Developers Page > Server Settings), and "By default, LM Studio does not require authentication for API requests." The "Serve on Local Network" switch (or `lms server start --bind 0.0.0.0`) rebinds it to every interface; LM Studio's own note reads: "Any bind other than 127.0.0.1 exposes the server beyond localhost; we recommend enabling authentication." Leave that switch off. If another machine must reach it, first enable "Require Authentication" (LM Studio 0.4.0 or newer) and create a token under "Manage Tokens"; clients then send `Authorization: Bearer <token>`. The server settings list no TLS option, so anything beyond the local machine goes through a tailnet ([tailscale.md](tailscale.md)) or an authenticated TLS proxy, never a port-forward.

## text-generation-webui

One process, two surfaces: the Gradio UI (default `127.0.0.1:7860`) and, when started with `--api`, an OpenAI-compatible API (default `127.0.0.1:5000`, endpoints under `/v1`). Both default to loopback, and both start with no authentication.

`--listen` rebinds to `0.0.0.0`, and it widens both surfaces at once: opening the UI to your LAN also opens the API port whenever `--api` is set. `--listen-port` moves the UI port, `--api-port` moves the API port, and `--listen-host` picks a specific bind address instead of `0.0.0.0`; like the wider binding itself it takes effect only with `--listen`, and on its own it does nothing. Never start an internet-adjacent instance with `--share`: it publishes the UI through a public `*.gradio.live` tunnel, reachable by anyone who has the URL. `--public-api` does the same for the API through a Cloudflare tunnel. Treat both flags as publishing, not as remote access.

Auth is per surface, and neither control covers the other:

- UI: `--gradio-auth-path FILE` turns on a Gradio login form from the `user:password` entries in the file; `--gradio-auth user:password` takes the same entries on the command line, where they do not belong (below). Neither does anything for the API.
- API: `--api-key KEY` requires `Authorization: Bearer KEY` on the OpenAI-compatible routes such as `/v1/models` and `/v1/chat/completions`; the Anthropic-compatible `/v1/messages` route reads the same key from an `x-api-key` header instead. `--admin-key` guards the admin endpoints (model load and unload) and falls back to the `--api-key` value when unset; an admin key alone does not protect the ordinary routes. Without `--api-key`, the API answers anyone who can reach the port, even when the UI has a Gradio login in front of it. At the pinned commits, starting the API logs the configured `--api-key` (and any distinct `--admin-key`) in plaintext at INFO level to stdout and the service log, so protect that output as you protect the key file below (owner-only, out of source control and out of shared log collection) and rotate the key after any disclosure.

All three are secrets, and none belongs on the command line, where `ps` and `/proc/<pid>/cmdline` show it to other local accounts for the server's whole lifetime; quoting does not change that. Put the login in the `--gradio-auth-path` file. At the pinned `server.py` the loader reads `user:password` entries separated by commas or line breaks, strips the whitespace around each, and splits each entry at every `:`, so neither the user name nor the password may contain `:` or `,`. The block below allows only letters, digits, dot, underscore and hyphen in the user name and generates a hex password. Create the file once, as the account that runs text-generation-webui, substituting the user name inside the quotes on the `set --` line:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -eC
  umask 077
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_UI_USER'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; nothing written'; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo 'the set -- line needs exactly 1 value, inside the quotes; nothing written'; exit 2; }
  case "$1" in ""|*REPLACE_WITH_*) echo 'substitute a user name inside the quotes on the set -- line above; nothing written'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) echo 'use only letters, digits, dot, underscore or hyphen in the user name; nothing written'; exit 2 ;; esac
  mkdir -p -- "$HOME/.config/text-generation-webui"
  chmod 700 -- "$HOME/.config/text-generation-webui"
  if [ -e "$HOME/.config/text-generation-webui/gradio-auth" ] || [ -L "$HOME/.config/text-generation-webui/gradio-auth" ]; then
    echo 'gradio-auth already exists in ~/.config/text-generation-webui; nothing written'; exit 2
  fi
  command -v openssl >/dev/null || { echo 'openssl not found, so the password cannot be generated; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of gradio-auth cannot be checked after the write; nothing written'; exit 2; }
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on ~/.config/text-generation-webui cannot be ruled out; install the acl package; nothing written'; exit 2; }
  case "$(getfacl -d -c -p -- "$HOME/.config/text-generation-webui"; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'the directory ~/.config/text-generation-webui has a default ACL, which a new file inherits in place of umask 077; nothing written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of ~/.config/text-generation-webui; nothing written'; exit 3 ;;
  esac
  set -- "$1" "$(openssl rand -hex 16)"
  [ "${#2}" -eq 32 ] || { echo 'password generation failed; nothing written'; exit 3; }
  case "$2" in *[!0123456789abcdef]*) echo 'password generation failed; nothing written'; exit 3 ;; esac
  printf '%s:%s\n' "$1" "$2" > "$HOME/.config/text-generation-webui/gradio-auth"
  case "$(ls -ln -- "$HOME/.config/text-generation-webui/gradio-auth")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'gradio-auth is not mode 0600, so other accounts may read it; delete ~/.config/text-generation-webui/gradio-auth and do not use the password in it'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `getfacl`, `openssl` or `ls` is not found, and with 3 when `getfacl` or password generation fails or the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `chmod` or the write itself, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

The `set --` line opens with a marker the block checks, so a paste that drops that line is refused rather than run on your shell's own arguments. The block makes the directory mode `0700` first, then refuses, before it generates a password, when `gradio-auth` already exists in any form (a regular file, a FIFO, or a symlink, dangling or not); as with the vLLM block, that holds only in owner-only directories no other account can replace. `umask 077` creates the directory mode `0700` and the file mode `0600`, `set -C` still refuses to overwrite an existing regular file, and the block writes nothing unless the generated password is 32 hex characters. As in the llama.cpp block, it also refuses, before it generates the password, a directory with a default ACL or a missing `getfacl`, and stops with status 3 when `getfacl` fails; after the write it fails unless `ls -ln` shows the file as `-rw-------`; delete a file that fails that check and do not use its password. The password passes only through the subshell's positional parameters and the builtin `printf`; the block clears inherited traps first and assumes a clean shell. Read the password from the file once into your password manager. The file holds it in plaintext at rest, readable by that account and by root, so keep it and its backups out of source control.

The API keys have no file flag and no environment input at the pinned sources: the API reads them only from the parsed arguments. The pinned `modules/shared.py` does read further flags from `CMD_FLAGS.txt` in the user-data directory, and it splices them into Python's own argument list inside the process, so keys placed there stay out of `/proc/<pid>/cmdline`. Do not use the checkout's own `user_data/CMD_FLAGS.txt` for them: at the pinned commit it is a tracked file (it ships with three comment lines), so a key written there is a change to a tracked file that `git diff` prints and `git stash` copies into the repository. At the pinned commit, the update wizard in `one_click.py` runs `git merge --autostash` (stashing the change) and offers `git reset --hard` (discarding it). This was read from the code, not run. Point `--user-data-dir` at a private directory outside the checkout instead, readable only by the account that runs text-generation-webui; it then stands in for the whole `user_data` directory (the model, LoRA and cache directories, among others, default under it), so copy across the models and settings you use. Write generated keys into a new `CMD_FLAGS.txt` there, as that account, substituting the directory's absolute path inside the quotes on the `set --` line (a path with spaces stays one value there). Write each `'` in the path as `'\''`; this is required, because a `'` left unescaped or escaped wrongly ends the quoting early, and the rest of the line can then change the path the block uses or run as shell syntax:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -eC
  umask 077
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_PRIVATE_USER_DATA_DIR'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; nothing written'; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo 'the set -- line needs exactly 1 value, inside the quotes; nothing written'; exit 2; }
  case "$1" in ""|*REPLACE_WITH_*) echo 'substitute the private user-data directory inside the quotes on the set -- line above; nothing written'; exit 2 ;; esac
  case "$1" in /*) ;; *) echo 'give the user-data directory as an absolute path; nothing written'; exit 2 ;; esac
  mkdir -p -- "$1"
  cd -- "$1"
  chmod 700 .
  (
    while :; do
      if [ -e .git ] || [ -L .git ]; then exit 3; fi
      if [ . -ef .. ]; then exit 0; fi
      cd -P .. || exit 4
    done
  ) || case "$?" in 3) echo 'that directory or one above it holds a .git entry; no key written'; exit 2 ;; *) echo 'the walk up from that directory could not reach /; no key written'; exit 3 ;; esac
  if [ -e CMD_FLAGS.txt ] || [ -L CMD_FLAGS.txt ]; then
    echo 'CMD_FLAGS.txt already exists there; use a new private directory; no key written'; exit 2
  fi
  command -v openssl >/dev/null || { echo 'openssl not found, so the keys cannot be generated; no key written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of CMD_FLAGS.txt cannot be checked after the write; no key written'; exit 2; }
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on that directory cannot be ruled out; install the acl package; no key written'; exit 2; }
  case "$(getfacl -d -c -p -- .; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'that directory has a default ACL, which a new file inherits in place of umask 077; no key written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of that directory; no key written'; exit 3 ;;
  esac
  set -- "$(openssl rand -hex 32)" "$(openssl rand -hex 32)"
  [ "${#1}" -eq 64 ] || { echo 'key generation failed; nothing written'; exit 3; }
  [ "${#2}" -eq 64 ] || { echo 'key generation failed; nothing written'; exit 3; }
  case "$1$2" in *[!0123456789abcdef]*) echo 'key generation failed; nothing written'; exit 3 ;; esac
  printf -- '--api-key %s\n--admin-key %s\n' "$1" "$2" > CMD_FLAGS.txt
  case "$(ls -ln -- CMD_FLAGS.txt)" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'CMD_FLAGS.txt is not mode 0600, so other accounts may read it; delete CMD_FLAGS.txt in that directory and do not use the keys in it'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `getfacl`, `openssl` or `ls` is not found, and also when the walk finds a `.git` entry; with 3 when the walk cannot reach `/`, when `getfacl` or key generation fails, or when the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `cd`, `chmod` or the write itself, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

The block creates `CMD_FLAGS.txt` once and never appends to one. Its `set --` line opens with a marker the block checks, so a paste that drops that line is refused rather than run on your shell's own arguments. Before it generates a key, it refuses a relative path; a directory that holds a `.git` entry of any kind, or has one in any directory above it, whether a repository directory, a submodule's or worktree's `.git` file, a symlink or a malformed entry, which covers the checkout's own `user_data`; and a directory where `CMD_FLAGS.txt` already exists in any form, a dangling symlink included. The walk starts in the target directory and steps up with `cd -P ..` until `.` and `..` are the same directory, testing `.git` relative to each one, so symlinks are resolved and no path string is built: a newline or other unusual byte in a directory name, or a physical path longer than the system's path limit, cannot hide an ancestor's `.git`. If any step fails, it stops with status 3 and writes nothing. The walk does not run git, so neither a git error nor an inherited `GIT_*` variable can let the write through. It cannot see a checkout reached through a bind mount, or a repository whose work tree is set elsewhere (a bare "dotfiles" repository used with `--work-tree=$HOME`, for example), so choose a directory you know is outside any checkout. Like the other writers' checks, the walk and the existence check run before the write, not atomically with it, so they hold only in owner-only directories no other account can change, and a `.git` created there between the check and the write is not seen. A directory the block refuses after entering it, or stops in with status 3 before the write, as when the walk cannot reach `/`, is left behind, empty if the block created it, and mode `0700`. The block makes the directory mode `0700` after entering it, so for a directory another account owns `chmod` itself fails and the block stops there, with `chmod`'s error rather than its own message and the directory's mode unchanged; run as root, that `chmod` succeeds on any directory, so do not run the block as root. `umask 077` creates the file mode `0600`, `set -C` also refuses an existing regular file (the explicit check handles the other forms), and the block writes nothing unless both keys are 64 hex characters. As in the llama.cpp block, it also refuses, before it generates a key, a directory with a default ACL, which `chmod 700` does not remove and a new file would inherit in place of the umask, or a missing `getfacl`, and stops with status 3 when `getfacl` fails; after the write it fails unless `ls -ln` shows `CMD_FLAGS.txt` as `-rw-------`; delete a file that fails that check and do not use its keys. The keys pass only through the subshell's positional parameters and the builtin `printf`. Add any other flags you want in the file on new lines after the two key lines, and never add or edit a key line: the loader joins the file's lines before splitting them into arguments, and a later `--api-key` or `--admin-key` would silently replace a key. To rotate the keys, run the block again with a new private directory and move your settings across. Start `server.py` from the installation directory with only non-secret values on its command line, substituting the same path inside the quotes:

```bash
python server.py --user-data-dir 'REPLACE_WITH_PRIVATE_USER_DATA_DIR' --api --gradio-auth-path "$HOME/.config/text-generation-webui/gradio-auth"
```

Start it this way, directly, not through the one-click `start_*` scripts. At the pinned `one_click.py` the launcher joins its own arguments into one string without quoting them (line 24), builds `python server.py` plus that string (line 486) and runs the result through `bash` with `shell=True` (line 208), so a quoted path is split at its spaces and any shell syntax in it runs, and a key passed to those scripts would land on `server.py`'s command line again. This was read in the pinned source, not run. Clients read the API key from the file's `--api-key` line; give the admin key only to the operators who load and unload models. The keys remain in process memory, in the file, and in the startup log (above). The pinned `modules/shared.py`, imported with `--user-data-dir` pointing at a directory the block had written (a path containing a space, with a `--listen-port` line added after the key lines), parsed both keys and that flag from `CMD_FLAGS.txt` while the process's `/proc/self/cmdline` held neither. That run used an earlier form of the block, before its `openssl` and `ls` guards, before a failed `getfacl`, key generation or mode check stopped it with status 3, and before the walk's arm split a `.git` entry (status 2) from a walk that cannot reach `/` (status 3); the current form was not re-run. The launcher and API behaviour above was read in the pinned source (cited in Sources), and no text-generation-webui server was run.

`--api --nowebui` runs the API alone, the right shape for a server where the UI has no business existing. `--ssl-keyfile` and `--ssl-certfile` give both surfaces TLS, but the better pattern is the usual one: keep both ports on loopback and front them with a reverse proxy that terminates TLS and enforces auth (`--subpath` exists for serving the UI under a proxy path). Without TLS, the Gradio login submits credentials in the clear.

One proxy detail is specific to this API: unless `--listen` (or `--public-api`) is set, it rejects any request whose `Host` header is not `localhost` or `127.0.0.1` with a `400`, so a reverse proxy in front of a loopback API must send `Host: localhost` upstream rather than forwarding the public hostname.

## The pattern, whatever the server

1. Bind to `127.0.0.1` (or a private container network); confirm with `ss -tlnp`.
2. Require a per-client API key at the server where supported, or at the proxy otherwise (bearer-token check per [ollama.md](ollama.md)); generate keys per [authentication.md](authentication.md). Keep the key off the server's command line, child processes included: use stdin where the server offers it, otherwise a file the server reads itself, created owner-only, or the guarded one-command prefix assignment of CONTRIBUTING rule 7, which leaves the key readable through `/proc/<pid>/environ` for the server's lifetime. Where a secret is passed in argv (the TGI router's key or the Triton restricted-API flags), its native check is a control against network clients, not against other local accounts; enforce auth at the proxy.
3. TLS in front: [caddy.md](caddy.md), [nginx.md](nginx.md), [cloudflare.md](cloudflare.md), or [tailscale.md](tailscale.md).
4. Human-facing UIs on top of these servers ([open-webui.md](open-webui.md)) carry their own login and MFA ([mfa.md](mfa.md)).

## Verify

**REASONED:** following block; service checks follow the cited server handlers and need unavailable live servers/proxy fixtures. The pgrep subcheck has the recorded stub-process demonstration below. The /invocations subshell was run from a file in Bash 5.3.9 with curl replaced by a stub that prints its arguments: a substituted model name reached the stub once, carrying that name in the JSON body. That /invocations subshell run gave these results: a missing set -- line (with and without a caller argument), a set -- line holding only the marker (also under set -u) and one holding two values each printed its refusal and exited 0, and the unsubstituted placeholder printed its refusal and exited 2, none of them reaching the stub. Bash 5.3.9 bash -n accepted the whole block. The /invocations runs and the bash -n result covered an earlier form, before the key and /invocations subshells took the model server's host on guarded `set --` lines that refuse example.com, example.net, example.org and their subdomains and exit 2 on a partial paste or a wrong value count. They also came before the listener inventory checked for `ss` and before the block ran its parts in one subshell with one exit status. Local bash -n and stub runs of the whole block with `ss` and `pgrep` present, failing and missing, with the placeholders left in and substituted, and with a partial paste, a wrong value count and a reserved name on each host line, also under an inherited `readonly`, `declare -i` and `set -e`, covered a later form, whose host lines lowercased the host with `tr` before refusing those names. Local bash -n, ShellCheck 0.11.0 and stub runs on 2026-11-01 covered the next form, which had no bash check ahead of its parts: each host line refused those names in lower, upper and mixed case, also with `tr` absent and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and under dash refused every host with status 2. A stub run of that form under dash 0.5.12 on 2026-11-02 then stopped at a Bad substitution error in the status fold, with status 2 and no last line. The current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by local bash -n, ShellCheck 0.11.0 and stub runs on 2026-11-02 under Bash 5.3.9 and dash 0.5.12. Under dash it refused at its bash check, before any part ran, with status 2 and the bash message, calling no stub, with the placeholders left in and substituted. Under bash, also under an inherited `set -e` or `nocasematch`, it exited 2 with the placeholders left in or a reserved name on both host lines, 3 for a 401, a keyed 200 and an /invocations 404, and 1 for a 200 without a key or an /invocations 200. With `ss` missing, that 401 case still exited 3. With a lower-case `replace_with_` host on both host lines it exited 2 without calling curl under an inherited `nocasematch` and 3 after probing without it, as the form before the bash check also did in the same runs. The block runs its listener inventory, `pgrep` count, model-list key check and /invocations request as four parts of one subshell with errexit off, and exits once at the end. It exits 1 if the model list answers a request without a key with a 2xx or /invocations answers 200 without one. Otherwise it exits 3 if `ss`, `pgrep` or a request fails, the request without a key gets neither 401 nor a 2xx, the positive control with the key does not answer 200, or /invocations answers anything but 200. It exits 2 if a part refuses, including a missing `ss`, `pgrep` or curl and an unsubstituted or partly pasted `set --` line, only while no other part found something or was inconclusive, and otherwise 0. In a shell without bash's `shopt`, such as dash, it exits 2 at its bash check, before any part runs; that check runs in a subshell of its own, so it leaves the block's `nocasematch` setting as your shell left it. A fixed deployment therefore also ends with 3, because the block cannot tell a proxy's refusal of /invocations from vLLM's own error; its last line leaves the listener list, any process count above 0 and the printed /invocations headers and `invocations-body.txt` for you to judge. These local guard runs observe no server or proxy, so the whole mixed block remains REASONED. The key check and the /invocations request now check for curl before their first request. In stub runs on 2026-11-29 with ss, pgrep and curl stubbed and no network, a missing curl made the block exit 2, also under `bash -e`, where the form before this change exited 3 after both requests failed. With the stub curl's 401 both forms exited 3, under dash with curl missing both exited 2 at the bash check, and both refused the placeholders with 2.

```bash
(                                       # one subshell around the whole block, so one exit status covers all four parts
  set +e                                # errexit off here, so each part's status is recorded below instead of ending the block
  (shopt -u nocasematch) || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # a shell without bash's shopt, such as dash, refuses here before any part runs; the check runs in its own subshell, so the block's nocasematch setting stays as your shell left it
  set --                                # each part's exit status, in order, folded into the block's status at the end
  (                                     # the listener inventory: 2 when ss is not installed, 3 when it fails
    command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
    ss -tlnp   # every listener; 8080/8000/8001/8002/3000/80/9000/30000/5000/7860/1234. ss shows only a
               # namespace-local BIND, not a host firewall, a cloud security group, or Docker -p NAT
               # publication. From another host, probe EACH backend listener's own host and port (adapt the
               # subshell below, which shows the technique for one endpoint) and confirm each is refused
    set -- "$?"                         # ss's exit status
    [ "$1" = 0 ] || { echo "ss -tlnp exit $1: the listener list did not print; inconclusive"; exit 3; }
    exit 0                              # the listener list is not classified: judge it yourself
  )
  set -- "$@" "$?"
  (                                     # the argv count: 2 when pgrep is not installed, 3 when it fails
    command -v pgrep >/dev/null || { echo "pgrep is not installed here; not counting processes"; exit 2; }
    pgrep -c -f -- '(^| )--((admin-)?api-key|admin-key|gradio-auth|http-restricted-api|grpc-restricted-protocol)( |=)'
             # counts visible command lines carrying one of those secret-bearing arguments; 0 means none was seen
             # right now, and any match needs a look. Triton's restricted-API flags carry the secret in their
             # value, so a match is expected when you pass either flag on the command line. It does not see a key in a file the server
             # reads, in a server's environment (VLLM_API_KEY, LLAMA_API_KEY), inside another argument's value
             # (vLLM's Rust-frontend --args-json), on an abbreviated option that argparse or getopt_long accepts
             # (--api-k X, --http-restricted=...), or on a flag the pattern does not name
    set -- "$?"                         # pgrep's exit status: 0 when a process matched, 1 when none did
    case "$1" in
      0) echo "a visible command line carries one of those arguments: a lead to check yourself, not classified" ;;
      1) ;;
      *) echo "pgrep exit $1: the count is not reliable; inconclusive"; exit 3 ;;
    esac
    exit 0
  )
  set -- "$@" "$?"
  (
    # Feed the API key to curl on stdin (curl --header @-), never in argv:
    # -H "Authorization: Bearer KEY" is readable in ps / /proc/<pid>/cmdline.
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    # The API key you substitute on the set -- line enters shell history.
    # Use a short-lived key or clear that history line afterward.
    # Stdin closes the argv channel only: it does not hide the key from set -x
    # tracing or your own account's view of the process.
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_MODEL_HOST' 'REPLACE_WITH_API_KEY'   # the public host name your proxy serves the model API on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then the API key: replace inside the quotes, keeping them
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      ""|*REPLACE_WITH_*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute your public host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
    case "$1" in
      example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -u nocasematch   # every match below compares letter case exactly again
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the API key, value 2, sent only in an Authorization header that curl reads on stdin (-H @-), never in a URL
    case "$2" in *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the API key on the set -- line above; not probing"; exit 2 ;; esac
    command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
    set -- "$1" "$2" "$(curl -q -g -sS --noproxy '*' -w 'http=%{http_code} exit=%{exitcode}\n' "https://$1/v1/models"; printf '\n%s' "$?")"   # PROXY-policy test: 401 without a key. TGI leaves /v1/models outside its native key middleware, so a 200 is not proof the backend enforces the key
    set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the host, the key, curl's output, then curl's exit status
    printf '%s' "$3"
    case "$4:${3##*http=}" in
      0:401\ *) set -- "$1" "$2" 0 ;;   # the expected refusal, a pass only if the positive control below answers 200; it shows the proxy's policy, as only a 401 from the backend listener itself shows the backend's key is enforced
      0:2??\ *) echo "FINDING: the model list answered without a key"; set -- "$1" "$2" 1 ;;
      *) echo "the request without a key got neither 401 nor a 2xx; inconclusive"; set -- "$1" "$2" 3 ;;
    esac
    set -- "$3" "$(printf 'Authorization: Bearer %s\n' "$2" | curl -q -g -sS --noproxy '*' -w 'http=%{http_code} exit=%{exitcode}\n' -H @- "https://$1/v1/models"; printf '\n%s' "$?")"   # positive control: 200 with a model list, printed
    set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status so far, curl's output, then curl's exit status; the key is no longer held
    printf '%s' "$2"
    case "$3:${2##*http=}" in
      0:200\ *) ;;
      *) echo "the positive control with the key did not answer 200; inconclusive"; [ "$1" = 1 ] || set -- 3 ;;
    esac
    exit "$1"
  )
  set -- "$@" "$?"
  (
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_MODEL_HOST' 'REPLACE_WITH_A_REAL_SERVED_MODEL'   # the same model API host name as the key check above, no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then a real served model name: replace inside the quotes, keeping them
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      ""|*REPLACE_WITH_*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute your public host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
    case "$1" in
      example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -u nocasematch   # every match below compares letter case exactly again
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the served model name, value 2, sent only as the model value in the JSON request body, never in a URL
    case "$2" in ""|*REPLACE_WITH_*) echo 'substitute a real served model name inside the quotes on the set -- line above; not probing'; exit 2 ;; esac
    command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
    set -- "$(curl -q -g -sS --noproxy '*' -D - -o invocations-body.txt -w 'http=%{http_code}\n' -X POST -H 'Content-Type: application/json' \
      -d "{\"model\":\"$2\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}]}" "https://$1/invocations"
      printf '\n%s' "$?")"             # curl's headers and http= line, then curl's exit status
    set -- "${1%$'\n'*}" "${1##*$'\n'}"
    printf '%s' "$1"
    case "$2:${1##*http=}" in
      0:200*) echo "FINDING: /invocations answered 200 without a key, so the route reaches vLLM unauthenticated"; exit 1 ;;
      0:*) echo "/invocations did not answer 200: judge the headers above and invocations-body.txt as the comments below say; inconclusive"; exit 3 ;;
      *) echo "curl exit $2: the /invocations request failed; inconclusive"; exit 3 ;;
    esac
  )
  set -- "$@" "$?"
                                                        # vLLM /invocations needs JSON (a bare -d '{}' sends form
                                                        # content-type and fails the schema) and a REAL served model.
                                                        # Read the printed headers and saved body, not the status alone: an
                                                        # exposed vLLM given an unknown model also returns 404, so
                                                        # http=404 is AMBIGUOUS with the proxy's own denial. A
                                                        # vLLM-originated reply (200, or a JSON error body) means the
                                                        # route is reachable without the key; a 403/404 only proves
                                                        # denial if the PROXY rejected BEFORE forwarding (its route config
                                                        # or correlated upstream/backend logs) - a proxy that intercepts an
                                                        # upstream error (nginx proxy_intercept_errors) serves its own page
                                                        # while the no-key request reached vLLM, which is reachability, not
                                                        # denial. Treat anything ambiguous as inconclusive
  set -- 0 "$@"                         # the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 2, a part that refused to run, which outranks 0, so a refusal gives 2 only while nothing else was recorded), then each part's status
  while [ "$#" -gt 1 ]; do
    case "$2:$1" in
      1:*|3:0|3:2|3:3|2:0) set -- "$2" "${@:3}" ;;
      0:*|2:*|3:*) set -- "$1" "${@:3}" ;;
      *) echo "a part ended with status $2, which none of them sets; inconclusive"; case "$1" in 1) set -- 1 "${@:3}" ;; *) set -- 3 "${@:3}" ;; esac ;;
    esac
  done
  echo "block exit $1; the listener list and any process count above 0 are not classified, and an inconclusive /invocations answer needs your proxy's logs, so judge them yourself"
  exit "$1"
)
```

REASONED: following block; text-generation-webui authentication follows the cited modules/api/script.py, and no container runtime is available. This paragraph also records the mixed process-matching evidence and parser/visibility limitations of the preceding block's `pgrep` line, from the printed expression and cited parser sources. The historical stub-process observations below were reproduced locally with Python 3.14.4 sleeping for 20 seconds and procps-ng 4.0.4 running the printed pgrep line against one stub at a time, with all seven listed matching cases printing 1 and exiting 0 and all nine listed non-matching cases printing 0 and exiting 1, no stderr, and each stub stopped afterward. The pgrep line's demonstration covered only local expression matching, without a listener or model server, leaving service-parser and process-visibility behavior untested and the preceding mixed service block REASONED. The current form of that block runs the unchanged `pgrep` line as its own part and records its status. The `pgrep` line counts processes whose visible command line has an argument that is `--api-key`, `--admin-api-key`, `--admin-key`, `--gradio-auth`, `--http-restricted-api` or `--grpc-restricted-protocol` followed by a space or `=`, the forms in which llama-server, vLLM, SGLang, the TGI router, text-generation-webui and Triton take a secret on the command line. The `pgrep` line prints a count and never a key, and it excludes itself. A count is a lead, not proof: an empty value, or an argument of unrelated text that contains ` --api-key `, matches too, and `0` means only that no visible process matched at that moment. It was demonstrated on the authoring host against stub processes that opened no listener (`python3` sleeping with the test arguments, procps-ng 4.0.4). The stub arguments `--api-key DUMMY_NOT_A_SECRET`, `--admin-key DUMMY_NOT_A_SECRET`, `--admin-api-key=DUMMY_NOT_A_SECRET`, `--gradio-auth u:DUMMY_NOT_A_SECRET`, `--http-restricted-api=model-repository:admin-key=DUMMY_NOT_A_SECRET`, `--grpc-restricted-protocol=model-repository:admin-key=DUMMY_NOT_A_SECRET` and an empty `--api-key=` each counted `1`. The stub arguments `--api-key-file /x`, `--gradio-auth-path /x`, `--config /x`, `notes--api-key x`, `--admin-keys x`, `--http-restricted-api-x y`, `--args-json '{"api_key":["DUMMY_NOT_A_SECRET"]}'`, and the abbreviations `--api-k DUMMY_NOT_A_SECRET` and `--http-restricted=model-repository:k=DUMMY_NOT_A_SECRET` each counted `0`. The `pgrep` line therefore tells the file-based launch forms from the argv ones, and it misses a key inside a JSON argument or behind an abbreviated option (the pinned text-generation-webui parser keeps argparse's default prefix matching, and Triton's `getopt_long` accepts an unambiguous prefix). No model server was run for it. A `hidepid` proc mount limits the count to your own processes, and a process that has scrubbed its own arguments is not seen. For the text-generation-webui block that follows, anonymous model-list authentication, direct-listener targeting and transport/Host-error interpretation follow the cited modules/api/script.py; no live text-generation-webui instance or external vantage was available. Bash 5.3.9 bash -n accepted all four Verify shell fences, the first in an earlier form, before its key and /invocations probes took the model server's host on guarded `set --` lines, its listener inventory checked for `ss` and it ran its parts in one subshell with one exit status. The first fence's current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by the local bash -n and stub runs recorded above it. The complete following subshell with curl replaced by printf LOCAL_CURL emitted one marker for 192.168.50.7 and for bad value, but none for empty input, the original placeholder or set -- without arguments. All exited 0; this guard does not validate host syntax and a skipped probe is not a pass. For the text-generation-webui block, the bash -n and stub runs recorded here used an earlier form, whose guard refusals left the subshell with status 0. Local bash -n and stub runs of a later form, whose guard refusals left the subshell with status 2 and whose leading comment no longer declared it, saw each guard refusal exit 2 without calling curl and a substituted host reach curl once, the block then exiting with curl's own status. Its current form exits 1 for a 200 and 3 for a 401 or any other answer. That form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by local bash -n, ShellCheck 0.11.0 and stub runs on 2026-11-02 under Bash 5.3.9 and dash 0.5.12 with a curl stub. In those runs, also under an inherited `set -e`, each guard refusal exited 2 without calling curl, a 200 exited 1, and a 401, a 400, 403 or 404, a curl exit 7 or 28 and a missing curl each exited 3. That block now checks for curl before its request: in stub runs on 2026-11-29, a missing curl exited 2 under bash, `bash -e` and dash, where the form before this change exited 3, and a stub 401 exited 3 under both forms. For the Triton block, the bash -n run recorded here preceded the removal of `REASONED:` from its leading comment, which changed no command, and local bash -n and ShellCheck 0.11.0 runs covered a later form that ended with curl's own status. Its current form exits 1 for a 200, 0 for a 403 carrying Triton's restriction message and 3 for any other answer. That form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by local bash -n, ShellCheck 0.11.0 and stub runs on 2026-11-02 under Bash 5.3.9 and dash 0.5.12 with a curl stub. In those runs a 200 exited 1 and that 403 exited 0, and a 403 without the message, a 401, a 404, a curl exit 7 or 28 and a missing curl each exited 3. That block now checks for curl first: in stub runs on 2026-11-29, a missing curl exited 2 under bash, `bash -e` and dash, where the form before this change exited 3, and a stub 401 exited 3 under both forms. For the vLLM internal-listener block, the bash -n run recorded here used an earlier form, whose Python target refusal and `NO CONNECTION` result each exited with status 1. A later form, whose target refusal exits with status 2 and whose `NO CONNECTION` result exits with status 3, was covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and in a stub run on 2026-11-02 under Bash 5.3.9 it ended with status 127 when `python3` was not installed. Its current form checks for `python3` first and refuses with status 2 when it is missing. That form, before it gained `python3 -I`, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by local bash -n, ShellCheck 0.11.0 and stub runs on 2026-11-02 under Bash 5.3.9 and dash 0.5.12. In those runs a missing `python3` and the placeholders left in each exited 2 without running `python3`, and a `python3` stub's statuses 0, 2 and 3 passed through unchanged. That block now runs `python3 -I`, so Python does not import a module from your working directory. Its program is unchanged, and those runs covered the form before this change. For text-generation-webui, ask the API edge for the model list without a key. This step is reasoned, not demonstrated: the authoring environment has no container runtime to stand up a live instance, so the expected `401` is derived from the bearer-token check in `modules/api/script.py` (cited in Sources), not observed. The block prints the `exitcode` and `errormsg` write-out variables, which need curl 7.75.0 or newer. A `200` with a model list means the API is open to anyone; a `401` shows the key is enforced only when it comes from the API listener itself, not a fronting proxy. The block exits 1 for that `200` and 3 for a `401`, any other answer or a failed request, because it cannot tell the API's own `401` from a fronting proxy's; confirm a `401` against the API listener's own address and port directly. A transfer error is inconclusive: a TLS failure (`exit=35` or `exit=60`) in particular means something did answer, since the API serves plain HTTP unless `--ssl-keyfile`/`--ssl-certfile` are set, so read the `exit` and `err` fields, fix any DNS, TLS, or client cause, and confirm the API listener's own address and port directly from the intended vantage. A `400` carrying `Invalid host header` is the API rejecting the forwarded `Host` (see the reverse-proxy note above), not an authentication result, and a rejection page from your proxy proves only the proxy.

```bash
# text-generation-webui authentication follows the cited modules/api/script.py; no container runtime is available.
(                              # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the host on the set -- line above; not probing"; exit 2 ;;
  esac
  command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
  set -- "$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "https://$1/v1/models")"   # the response body, then curl's http= line
  printf '%s\n' "$1"
  case "${1##*http=}" in
    '200 exit=0 '*) echo "FINDING: the API listed its models without a key"; exit 1 ;;
    '401 exit=0 '*) echo "the request without a key got 401, but this block cannot tell the API's own 401 from a fronting proxy's; confirm it against the API listener directly; inconclusive"; exit 3 ;;
    *) echo "no 200 or 401 from a completed request; inconclusive: read the http, exit and err fields above"; exit 3 ;;
  esac
)
```

REASONED: following block; the before/after logging read and all stated inconclusive outcomes follow the linked Triton logging handler and restriction check; no running Triton HTTP listener or isolated logging fixture. Local bash -n checks syntax only, not the expected 200/settings and 403/restriction responses. For Triton, this read checks the `logging` restriction directly on the server host. **REASONED, not demonstrated:** no Triton server, container runtime, or GPU is available in the authoring environment. On an isolated instance with logging support, run it before and after applying the restriction above. Before, expect HTTP 200 with settings JSON containing `log_file` and `log_verbose_level`; after, expect HTTP 403 with `This API is restricted, expecting header 'gateway-key'`. These outcomes follow from the [logging handler](https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L2031-L2149) and [restriction check](https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L4939-L4953). Use the same address and port for both runs. This command assumes Triton's HTTP listener is on loopback port 8000 and needs curl 7.75.0 or newer. A connection error, a proxy rejection, 404, or a logging-unsupported response is inconclusive; a failing request alone is not a pass. The block exits 1 for a 200, the unrestricted state, 0 for a 403 whose body carries Triton's `This API is restricted` message and 3 for any other answer, including a 403 without that message, or a failed request. This checks only logging over HTTP, not the other categories, gRPC, or external listener isolation. The existing `pgrep` check measures argv exposure, not API authorization.

```bash
# Triton logging restriction follows the pinned logging handler and restriction check; no server, runtime, or GPU is available.
(                              # a subshell, so each exit below ends only it
  command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
  set -- "$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    http://127.0.0.1:8000/v2/logging)"   # the response body, then curl's http= line
  printf '%s\n' "$1"
  case "${1##*http=}" in
    '200 exit=0 '*) echo "FINDING: the logging API answered 200 without the restriction header"; exit 1 ;;
    '403 exit=0 '*) case "$1" in *'This API is restricted'*) echo "the logging API refused the request with 403 and Triton's restriction message, the fixed answer"; exit 0 ;; esac ;;
  esac
  echo "no 200, and no 403 with Triton's restriction message, from a completed request; inconclusive: read the http, exit and err fields above"
  exit 3
)
```

### vLLM internal-listener isolation (REASONED: cited v0.36.0 listener constructors; no multi-node cluster)

**REASONED, not demonstrated:** no multi-GPU or multi-node cluster is available in the authoring environment. The expected distinction follows from v0.36.0's [internal-network warning and firewall guidance](https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L157-L186) and the listener constructors cited below. No vLLM server was run for this addition.

On every node, first run `command -v ss`, which prints the path of `ss` or nothing; if it prints nothing, `ss` is not installed and no inventory can be taken, so install it rather than reading the missing output as no listeners. Then run `sudo ss -tlnp` in the host and service network namespaces, during startup and after the engines become ready. Where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH (the guide's cited sudo sudoers manual, secure_path entry), so `command -v ss` can print nothing although sudo would find `ss`, or print a path although sudo cannot run it. Record each vLLM, worker and backend listener, including dynamically assigned ports; re-inventory after a restart. Check container publications and cloud firewall rules too. A private bind or an absent startup-only handshake is not proof that the remaining ports are isolated.

For each endpoint intended for cross-node traffic, run this block in `remote` mode from a trusted cluster peer and then from a host outside the allowed cluster network. Substitute the actual numeric node address reachable from that vantage and the observed port inside the existing quotes on the `set --` line; use the node endpoint, not the API proxy.

For a deliberately loopback-only endpoint, such as a NIXL handshake left on localhost, first run the same block in `local` mode from the listener's own network namespace, substituting its observed numeric loopback address and port. Confirm with the socket inventory that the process binds only the intended loopback addresses, and check that no container publication or forwarding rule exposes it. Then run in `remote` mode from both remote vantages against the node's non-loopback addresses and corresponding ports, including any mapped ports found in the inventory. Do not widen a bind to obtain a remote positive control. Change the mode inside its existing quotes too. The block only attempts a TCP connection and sends no application payload:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'remote' 'REPLACE_WITH_TARGET_IP' 'REPLACE_WITH_INTERNAL_PORT'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo 'the set -- line needs exactly 3 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the mode, value 1, which the probe accepts only as remote or local
  case "$1" in
    *REPLACE_WITH_*) echo 'substitute the target IP and port; not probing'; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the TCP port, value 3, which the probe reads as an integer from 1 to 65535
  case "$3" in
    *REPLACE_WITH_*) echo 'substitute the target IP and port; not probing'; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks all three values joined; the target address, value 2, passes the non-ASCII guard above, the mode, value 1, must be remote or local, and the port, value 3, is read as an integer from 1 to 65535
  case "$1$2$3" in
    *REPLACE_WITH_*) echo 'substitute the target IP and port; not probing'; exit 2 ;;
  esac
  command -v python3 >/dev/null || { echo 'python3 is not installed here; not probing'; exit 2; }
  python3 -I - "$@" <<'PYPROBE'
import ipaddress
import socket
import sys

try:
    mode = sys.argv[1]
    if mode not in ("remote", "local"):
        raise ValueError("mode must be remote or local")
    address = ipaddress.ip_address(sys.argv[2])
    effective_address = getattr(address, "ipv4_mapped", None) or address
    port = int(sys.argv[3])
    if effective_address.is_unspecified or not 1 <= port <= 65535:
        raise ValueError("use an observed listener address and a valid port")
    if mode == "remote" and effective_address.is_loopback:
        raise ValueError("remote mode needs the non-loopback node IP")
    if mode == "local" and not effective_address.is_loopback:
        raise ValueError("local mode needs the listener's loopback IP")
except ValueError as exc:
    print(f"Invalid target; not probing: {exc}", file=sys.stderr)
    sys.exit(2)
try:
    with socket.create_connection((str(address), port), timeout=5):
        print("CONNECTED: this internal listener is reachable from this host")
except OSError as exc:
    print(f"NO CONNECTION: {exc}; inconclusive without the paired control", file=sys.stderr)
    sys.exit(3)
PYPROBE
)
```

For cross-node endpoints in an intentionally exposed test deployment, the outside probe should report `CONNECTED`. After isolation, the trusted peer must still connect while the outside probe reports `NO CONNECTION`; confirm that firewall logs or counters attribute the latter to the intended rule. For deliberately loopback-only endpoints, the positive control is `CONNECTED` from the same network namespace; both remote probes should report `NO CONNECTION`, supported by the confirmed loopback binds and absence of forwarding. A remote connection to such an endpoint exposes it; a trusted peer is not expected to connect. Where a firewall also blocks a tested path, collect its rule evidence. A negative remote result alone proves neither bind isolation nor firewall enforcement. A stopped process, changed dynamic port, wrong address, routing failure or local socket error is inconclusive. Capture the handshake while it is listening during startup. This checks TCP reachability only; verify any RDMA or other non-TCP transport separately with the selected backend's tools.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- llama.cpp server README (defaults, `--api-key` and its `LLAMA_API_KEY` environment input, `--api-key-file` ("path to file containing API keys, one per line") and its `LLAMA_ARG_API_KEY_FILE` environment input, the `LLAMA_ARG_*` environment inputs most options carry, `LLAMA_ARG_HOST` for `--host` among them, SSL flags). Sources for this item: https://github.com/ggml-org/llama.cpp/blob/e0dff58475bc9ed68eedcb265ee998f2fcabb3b1/tools/server/README.md
- vLLM documentation: https://docs.vllm.ai/en/latest/
- vLLM v0.36.0 network isolation, TCPStore warning and Ray trust model: https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L3-L55, https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L157-L186 and https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L560-L656
- vLLM v0.36.0 node-address detection, open-port allocator and unauthenticated ZMQ socket construction: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L53-L92, https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L146-L226 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L316-L383
- vLLM v0.36.0 engine IPC/TCP addresses, handshake and DP coordinator. Sources for the vLLM v0.36.0 engine IPC/TCP addresses, handshake and DP coordinator: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1140-L1211, https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1254-L1434 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/coordinator.py#L56-L77. Sources for the Ray V2 dynamic store: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/ray_executor_v2.py#L130-L142. Sources for the coordination TCPStore's DP master address: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1236-L1241
- vLLM v0.36.0 DP flags and headless deployment examples: https://github.com/vllm-project/vllm/blob/v0.36.0/docs/serving/data_parallel_deployment.md#L38-L81; headless execution: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L237-L286
- vLLM v0.36.0 parallel configuration defaults and initialization: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/config/parallel.py#L240-L571 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/config/parallel.py#L1287-L1357; serving address selection: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/engine/arg_utils.py#L2631-L2657
- vLLM v0.36.0 TCP/file rendezvous and stateless stores. Sources for the vLLM v0.36.0 TCP/file rendezvous and stateless stores: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/parallel_state.py#L1948-L2075 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/utils.py#L565-L604 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/utils.py#L771-L784. Sources for the remote message-queue bind: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/device_communicators/shm_broadcast.py#L564-L582. Sources for the backend address selection: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/multiproc_executor.py#L179-L201 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/ray_executor_v2.py#L329-L338
- vLLM v0.36.0 single-GPU file-store path and Gloo group creation: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/uniproc_executor.py#L68-L74, https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L126-L127 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/parallel_state.py#L518-L531
- vLLM v0.36.0 environment settings for node IP/ports, offline DP and connector side channels: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L754-L768, https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1666-L1678 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1938-L1945. Sources for the v0.36.0 P2P KV-offload control socket's bind host and port (`VLLM_P2P_SIDE_CHANNEL_HOST`, `VLLM_P2P_SIDE_CHANNEL_PORT`): https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1946-L1955. Sources for the code that binds that socket: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/manager.py#L356-L364, https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/manager.py#L383 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/control/zmq.py#L178-L182
- vLLM v0.36.0 NIXL handshake address and listener. Sources for the vLLM v0.36.0 NIXL handshake address and listener: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/nixl/base_scheduler.py#L78-L84 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/nixl/base_scheduler.py#L353-L446. Sources for the Mooncake bootstrap and worker listeners: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L2431-L2589 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L2850-L2885. Sources for the producer worker activation: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L3828-L3854. Sources for the bootstrap rank selection and port: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L5693-L5742
- vLLM v0.36.0 gRPC selector and insecure bind. Sources for the vLLM v0.36.0 gRPC selector and insecure bind: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L504-L511 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/grpc_server.py#L192-L235. Sources for the DP supervisor port default 9256: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L325-L327. Sources for the routes and bind: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/dp_supervisor.py#L244-L262 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/dp_supervisor.py#L346-L372. Sources for the supervisor activation: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L102-L112 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L162-L165
- vLLM v0.36.0 frontend defaults (`host=None`, port 8000; unchanged, checked December 2026): https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L305-L327
- vLLM v0.36.0 frontend socket bind (unset host binds every IPv4 interface; unchanged, checked December 2026): https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/launcher.py#L380-L394 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/launcher.py#L418-L441
- vLLM v0.36.0 API key scope (including `/cohere`), unprotected `/invocations` and profiler routes: https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L188-L312 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/serve/middleware/authenticate.py#L12-L64
- vLLM v0.36.0 CORS default (an empty `allowed_origins` list; at v0.30.0 it was `["*"]`, changed in v0.32.0 by #61009), checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L350-L353. Sources for the v0.30.0 `["*"]` default: https://github.com/vllm-project/vllm/blob/v0.30.0/vllm/entrypoints/launchers/cli_args.py#L291
- vLLM v0.36.0 Rust frontend `--grpc-port` checks, bind and missing authentication, checked December 2026. Sources for the `--grpc-port` checks and bind: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L519-L552 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L335-L337. Sources for the security page's statement that the gRPC interface "does not implement authentication, authorization, or encryption": https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L466-L488
- vLLM v0.36.0 P2P KV-offload tier (peer addresses from API `kv_transfer_params`, ZeroMQ peer session limits, proxy advice), checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L385-L403
- vLLM advisory published as GHSA-4hhp-h66f-j5j7 (checked December 2026): https://github.com/vllm-project/vllm/security/advisories/GHSA-4hhp-h66f-j5j7
- vLLM release notes, read for the v0.35.0 and v0.36.0 re-pins, checked December 2026: v0.32.0 for the CORS default change (#61009), three security advisories and the Rust frontend's `--grpc-port` (#59659, notes line 91), and v0.35.0 for the `--root-path` fix (#52794), the `grpc_server` deprecation (#66688) and the Rust frontend's refusal of unimplemented settings (#70332). The v0.36.0 notes give the removed gRPC `Render` service (#71801). The v0.32.0 advisories are GHSA-frvg-qw88-hww9 (P2P peer bounds, #51504, notes line 96), GHSA-4hhp-h66f-j5j7 (chat template resource exhaustion, #50300, notes line 94) and GHSA-q97c-p368-75c4 (tokenizer `max_token_id` off-by-one, #59491, notes line 95), all three also in notes line 14. GHSA-q97c-p368-75c4 changes no advice in this guide. The v0.33.0rc3 notes (lines 97 and 115) give the Rust frontend's `--trust-request-chat-template` (#62673), and the v0.34.0 notes (lines 354 and 391) give `/v1/systemone` honoring it (#64503). The v0.33.0rc3 notes (line 97) also apply the Rust frontend's MiniJinja fuel limit only to request-supplied templates (#62374). The v0.31.0 notes (line 91) give `POST /release_kv_cache_memory` (#44890), and the v0.32.0 notes (line 63) give `POST /weight_checker` (#51350). Each notes line number counts lines of that release's notes body text, which the release pages do not number. Sources for the vLLM release notes: https://github.com/vllm-project/vllm/releases/tag/v0.31.0, https://github.com/vllm-project/vllm/releases/tag/v0.32.0, https://github.com/vllm-project/vllm/releases/tag/v0.33.0rc3, https://github.com/vllm-project/vllm/releases/tag/v0.34.0, https://github.com/vllm-project/vllm/releases/tag/v0.35.0 and https://github.com/vllm-project/vllm/releases/tag/v0.36.0
- vLLM v0.36.0 `--api-key` (`FrontendArgs.api_key`, a list of keys; read in source, not run), checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L358-L368
- vLLM source at commit dee37d89115db4c94a820a79a78a7828e141c910, kept for the recorded parser-class and process-matching runs: https://github.com/vllm-project/vllm/blob/dee37d89115db4c94a820a79a78a7828e141c910/vllm/entrypoints/launchers/cli_args.py#L304 and https://github.com/vllm-project/vllm/blob/dee37d89115db4c94a820a79a78a7828e141c910/vllm/utils/argparse_utils.py#L329-L330
- vLLM v0.36.0 frontend TLS options `ssl_keyfile`, `ssl_certfile` and `ssl_ca_certs` (`FrontendArgs`; read in source, not run), checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L369-L374
- vLLM v0.36.0 `VLLM_API_KEY`, declared in `envs.py` and read as the fallback when `--api-key` is unset, the CLI taking precedence, checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L863-L864 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/serve/middleware/register.py#L32-L36
- vLLM v0.36.0 `--config` YAML loader (expanded only when `--config` is its own argument, `.yaml` or `.yml` required, `yaml.safe_load`, each key turned into the option `--<key>` and merged into the in-process argument list before parsing), checked December 2026. Sources for the vLLM `--config` YAML loader (1 of 2): https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L371-L372 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L559-L604. Sources for the vLLM `--config` YAML loader (2 of 2): https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L633-L645 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L670-L671. Sources for the `--config` option that accepts `--config=FILE` as a plain value: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L498-L503
- vLLM v0.36.0 startup log of non-default arguments with `api_key` redacted, checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/startup.py#L48-L60 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/startup.py#L94-L96. Sources for the unredacted `--grpc` argument log: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/grpc_server.py#L169
- vLLM v0.36.0 API server processes started through `multiprocessing` `spawn`, arguments pickled rather than on a command line, checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/utils.py#L204-L253. The opt-in Rust frontend is started only when `VLLM_USE_RUST_FRONTEND` selects it, and receives the non-default arguments, `api_key` included, as `--args-json` on its command line. Sources for the opt-in Rust frontend: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/utils.py#L483-L485 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L80-L82. Sources for the `auto` value and its dry run: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L596-L601 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/frontend_selection.py#L188-L197
- vLLM v0.36.0 routes that need `VLLM_SERVER_DEV_MODE=1`, checked December 2026. Sources for `/release_kv_cache_memory` and the router switch: https://github.com/vllm-project/vllm/blob/v0.36.0/docs/features/sleep_mode.md#L297-L305 and https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/api_server/routers.py#L46-L49. Sources for the RL routes that v0.35.0 listed as keyless without that mode: https://github.com/vllm-project/vllm/blob/v0.35.0/docs/usage/security.md#L243-L260. Sources for the v0.35.0 code that gates them: https://github.com/vllm-project/vllm/blob/v0.35.0/vllm/entrypoints/launchers/api_server/routers.py#L46-L53
- vLLM v0.36.0 Rust frontend limit on request-supplied chat templates (`VLLM_CHAT_TEMPLATE_FUEL`), checked December 2026: https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L856-L862
- vLLM security advisory GHSA-h27m-wg45-v2gf (late P2P messages after request ID reuse; patched in v0.36.0), checked December 2026: https://github.com/vllm-project/vllm/security/advisories/GHSA-h27m-wg45-v2gf
- TGI launcher arguments (--hostname, --port, --api-key, --prometheus-port): https://huggingface.co/docs/text-generation-inference/reference/launcher
- TGI launcher `hostname` default `0.0.0.0` and `port` default 3000, each also read from the environment (pinned tag v3.3.7, the last release before the repository was archived): https://github.com/huggingface/text-generation-inference/blob/v3.3.7/launcher/src/main.rs#L769-L774
- TGI image built from the repository's main `Dockerfile`, `ENV ... PORT=80` (pinned tag v3.3.7): https://github.com/huggingface/text-generation-inference/blob/v3.3.7/Dockerfile#L147-L149
- TGI router: a `--hostname` that does not parse as an IP address logs "Invalid hostname, defaulting to 0.0.0.0" and binds `0.0.0.0` (pinned tag v3.3.7): https://github.com/huggingface/text-generation-inference/blob/v3.3.7/router/src/server.rs#L1906-L1910
- TGI router source (what --api-key enforces): https://github.com/huggingface/text-generation-inference/blob/24ee40d143d8d046039f12f76940a85886cbe152/router/src/server.rs
- TGI repository (maintenance-mode notice, archived 2026-03-21): https://github.com/huggingface/text-generation-inference
- SGLang server arguments, --host, --port, --api-key, --admin-api-key and SSL flags; docs.sglang.ai redirects here (rolling documentation, checked September 2026): https://docs.sglang.io/docs/advanced_features/server_arguments
- Triton secure deployment considerations (rolling documentation, checked September 2026): https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/customization_guide/deploy.html
- Triton listener defaults: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.h#L191-L219 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.h#L51-L67
- Triton gRPC TLS flags and restricted protocols: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L558-L576 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L632-L640
- Triton command line parser (HTTP address and port, restricted APIs): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L477-L516
- Triton cloud endpoints outside the restriction flags (commit 546a78766fb112128aa0b10a70c55f4f39c3b1df): the SageMaker multi-model invoke dispatch, which reaches inference without a restriction check, and the Vertex AI redirect header with its unrestricted `metrics` target. Sources for the Triton cloud endpoints outside the restriction flags (1 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/sagemaker_server.cc#L198-L225 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L34-L37. Sources for the Triton cloud endpoints outside the restriction flags (2 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L142-L145 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L245-L272. Sources for the shared-memory platform limits: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_shared_memory.md#L65-L68
- Triton `--http-restricted-api` and `--grpc-restricted-protocol` at 546a78766fb112128aa0b10a70c55f4f39c3b1df: option formats (508-516, 632-640), argv parse loop (1329-1330), HTTP and gRPC handlers passing `optarg` (1420-1423, 1561-1566), and the complete restricted-feature and generic value parsers (2094-2164). The latter split the argument and store its literal value, without file or environment lookup on that path. That statement is not a claim about every possible launch mechanism. Sources for this item (1 of 3): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L508-L516 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L632-L640. Sources for this item (2 of 3): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1329-L1330 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1420-L1423. Sources for this item (3 of 3): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1561-L1566 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2094-L2164
- Triton category names and initially unrestricted state: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/restricted_features.h#L37-L112
- Triton HTTP route patterns and dispatch: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L1140-L1149 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L4786-L4885
- Triton dynamic logging (mutable settings, file-path disclosure, refusal to change the file path): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L2031-L2149
- Triton trace settings API and file-path refusal. Sources for the Triton trace settings API and file-path refusal: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L1759-L2027. Sources for the defaults: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.h#L180-L188. Sources for the runtime updates and file-path requirement: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/tracer.cc#L221-L232 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/tracer.cc#L1244-L1249. Sources for the startup trace flags (1 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L739-L750 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2247-L2278. Sources for the startup trace flags (2 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2297-L2312
- Triton client shared memory (disabled by default, opt-in flag, platform limits): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_shared_memory.md#L29-L68; status and mutation handlers: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L2177-L2378
- Triton repository index and inline load overrides. Sources for this item (1 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L59-L90 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L136-L152. Sources for this item (2 of 2): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L350-L400
- Triton model configuration and statistics reads: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L1684-L1755; generation routes use the inference restriction: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L3324-L3334
- Triton restriction grouping/parser. Sources for the Triton restriction grouping/parser: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2095-L2163. Sources for the gRPC header prefix: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.h#L47-L49. Sources for the HTTP rejection: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L4939-L4953. Sources for the gRPC rejection: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.cc#L194-L225
- Triton metrics path and unauthenticated Prometheus handler. Sources for the Triton metrics path and unauthenticated Prometheus handler: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.h#L143-L157 and https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L308-L345. Sources for the metrics controls: https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L708-L725
- Triton model control modes (`none` by default, repository polling under `poll`, API load/unload under `explicit`): https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L424-L434
- LM Studio local server: https://lmstudio.ai/docs/developer/core/server
- LM Studio serve on local network: https://lmstudio.ai/docs/developer/core/server/serve-on-network
- LM Studio server settings: https://lmstudio.ai/docs/developer/core/server/settings
- LM Studio authentication: https://lmstudio.ai/docs/developer/core/authentication
- LM Studio OpenAI compatibility (localhost:1234 examples): https://lmstudio.ai/docs/developer/openai-compat
- text-generation-webui, OpenAI-compatible API documentation: https://github.com/oobabooga/textgen/blob/ceade2eb1ba3f84518076270df2240b6bbb01da0/docs/12%20-%20OpenAI%20API.md
- text-generation-webui, flag definitions and defaults (modules/shared.py): https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py
- text-generation-webui, `--user-data-dir` and the in-process `CMD_FLAGS.txt` loader (lines whose first non-space character is `#` skipped, the rest split as shell words and spliced into Python's `sys.argv` before parsing). Sources for this item: https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py#L50 and https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py#L221-L236. Sources for the directory resolution: https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/paths.py#L5-L21
- text-generation-webui, `user_data/CMD_FLAGS.txt` shipped as a tracked file of three comment lines: https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/user_data/CMD_FLAGS.txt
- text-generation-webui one-click launcher (its own arguments joined unquoted and run through `bash` as `server.py`'s command line, the update wizard's `git merge --autostash` and `git reset --hard`; read in source, not run). Sources for this item (1 of 2): https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L24, https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L208 and https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L396. Sources for this item (2 of 2): https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L485-L486, https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L504 and https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L527
- text-generation-webui `--gradio-auth-path` loader (entries split at commas and line breaks, whitespace stripped, each split at every `:`): https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/server.py#L90-L95
- text-generation-webui, API bind and key checks (modules/api/script.py): https://github.com/oobabooga/textgen/blob/619a2b8ee4b7e48541a9be5c07e04cd31b91b44f/modules/api/script.py
- text-generation-webui, the API key and a distinct admin key logged in plaintext at INFO at startup: https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/api/script.py#L594-L597 and https://github.com/oobabooga/textgen/blob/619a2b8ee4b7e48541a9be5c07e04cd31b91b44f/modules/api/script.py#L599-L602
- curl manual (the `exitcode` and `errormsg` write-out variables, both added in curl 7.75.0): https://curl.se/docs/manpage.html
- SGLang `host` and `port` field defaults, `127.0.0.1` and `30000` (pinned tag v1.0.1; that the `--host`/`--port` flags use these fields rests on the server-arguments docs above): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L74-L75
- SGLang `--config` ("Read CLI options from a config file. Must be a YAML file with configuration options."; pinned tag v1.0.1): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L457-L459
- SGLang configuration loader (`yaml.safe_load`, a `.yaml` or `.yml` suffix required, each key turned into the option `--<key>` and the values merged into the argument list before parsing; pinned tag v1.0.1). Sources for this item: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/server_args_config_parser.py#L142-L214 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/server_args_config_parser.py#L92-L107
- SGLang admin key from `SGLANG_ADMIN_API_KEY` when the flag is unset, and an environment registry with no entry for the API key (pinned tag v1.0.1, checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L29-L35 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/environ.py. The v1.0.0 release notes name the variable (#49896). Sources for the v0.5.20 registry, which lists neither key: https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/environ.py
- SGLang key redaction at v1.0.1 (read in source, not run; checked December 2026). Sources for the `api_key` and `admin_api_key` fields: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L171-L178. Sources for the redacted field list and the redacted launch command (1 of 2): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L742-L772 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L367-L379. Sources for the redacted field list and the redacted launch command (2 of 2): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L840-L847 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L868-L874. Sources for the INFO log of `server_args=`: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L191-L192 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1249. Sources for `/server_info`: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/http_server.py#L917-L950 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/server_utils.py#L208-L217. Sources for a normal endpoint requiring only the API key, and for the paths that need none: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L190-L196 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L145-L151
- SGLang v0.5.20 key fields, startup log of both keys and optional admin level on `/flush_cache` and `/abort_request` (read in source, not run; checked December 2026). Sources for the fields and the log: https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/fields/serving.py#L155-L162, https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/server_args.py#L311-L325 and https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/engine.py#L1109. Sources for the two routes: https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L990-L991 and https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L1632-L1633
- SGLang route auth levels at v1.0.1 and the rule for the optional admin level (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth_levels.json and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L173-L188
- SGLang v0.5.23 optional admin level on the weight-update, `/flush_cache` and `/abort_request` routes, and a startup log that redacts only watermark fields (read in source, not run; checked December 2026). Sources for the rule and a weight-update route: https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/utils/auth.py#L128-L151 and https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1436-L1437. Sources for the other two routes: https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1025-L1026 and https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1721-L1722. Sources for the log: https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/engine.py#L173-L174, https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/engine.py#L1185 and https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/sampling/watermarking/core.py#L25-L30
- SGLang encoder server: a check with the admin key only at v1.0.1, and no key check at v0.5.23 (read in source, not run; checked December 2026). Sources for v1.0.1 and its data routes: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/http_server.py#L97-L99 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/http_server.py#L282-L487. Sources for v0.5.23: https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/disaggregation/encoder/http_server.py
- SGLang diffusion server: the v1.0.1 release notes add its key check (#52929) and say it always blocks private media hosts (#51738), checked December 2026. Its v0.5.23 and v1.0.0 code has no key check, and its v1.0.1 code takes both media host flags (read in source, not run). Sources for this item: https://github.com/sgl-project/sglang/releases/tag/v1.0.1 and https://github.com/sgl-project/sglang/security/advisories/GHSA-6c2x-4694-jcfw Sources for its code at both releases and the media host check: https://github.com/sgl-project/sglang/blob/v1.0.0/python/sglang/multimodal_gen/runtime/entrypoints/http_server.py#L662-L724, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/entrypoints/http_server.py#L815-L817, https://github.com/sgl-project/sglang/blob/v1.0.0/python/sglang/multimodal_gen/runtime/server_args/server_args.py, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L4640-L4647 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/multimodal/media_io.py#L267-L270
- SGLang WebSocket requests and the key check: the v0.5.23 check passes them through and serves `/v1/realtime`; the v1.0.0 release notes apply keys to WebSocket routes (#49894) (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/utils/auth.py#L174-L177, https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1982-L1983, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L214 and https://github.com/sgl-project/sglang/releases/tag/v1.0.0
- SGLang listeners and key checks with several tokenizer workers, the legacy gRPC modes, the encoder bootstrap server and the diffusion role and stage sockets (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L2578-L2606, https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L258-L261, https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L2870-L2898, https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/serving_hook.py#L328-L336, https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/serving_hook.py#L385-L389, https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/disaggregation/encoder/receiver.py#L175-L205, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L177-L207, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/tokenizer_manager.py#L1213-L1227, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/disagg.py#L185-L188, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/disagg.py#L102-L120, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L649-L657, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L533-L588, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/coordinator.py#L279-L302, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/worker.py#L263-L287
- SGLang's use of PyTorch's rendezvous store at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 5): https://github.com/sgl-project/sglang/blob/v1.0.1/python/pyproject.toml#L6 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/bootstrap.py#L259-L274. Sources for this item (2 of 5): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2747-L2754 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2762-L2775. Sources for this item (3 of 5): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2631-L2662 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L922-L927. Sources for this item (4 of 5): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L245-L260 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/managers/gpu_worker.py#L462-L487. Sources for this item (5 of 5): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L1731-L1734 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/runtime.py#L1768-L1774
- SGLang record CVE-2026-93034, arbitrary code execution through the ZMQ message decoder (checked December 2026): https://www.cve.org/CVERecord?id=CVE-2026-93034
- SGLang v1.0.1 scheduler port settling, expert backup condition and native gRPC condition (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L1715-L1730, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1292-L1296 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L328-L334
- SGLang v1.0.1 Rust listeners, load publishing and the port exchange socket (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/rust_server/server.py#L177-L196, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/observability.py#L143-L146 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L560-L625
- Gradio 6.34.0 share link default (checked December 2026): https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/blocks.py#L3576-L3587
- SGLang v1.0.1 Supernode ready event publisher and TCP control port (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/peer.py#L355-L364, https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/transport.py#L176-L182 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/transport.py#L250-L258
- SGLang v1.0.1 diffusion web UI launch, with no login and no address passed (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/apps/webui/main.py#L271-L276
- Gradio 6.34.0 default server address, from `GRADIO_SERVER_NAME` or 127.0.0.1 (checked December 2026): https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/http_server.py#L33 and https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/http_server.py#L118
- PyTorch v2.15.0 store: rank 0 opens it, the server gets no host and binds the wildcard address, and it reads no key (read in source, not run; checked December 2026). Sources for this item (1 of 3): https://github.com/pytorch/pytorch/blob/v2.15.0/torch/distributed/rendezvous.py#L214-L223 and https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/TCPStore.cpp#L248-L272. Sources for this item (2 of 3): https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L261-L276 and https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L1258-L1271. Sources for this item (3 of 3): https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L850-L862 and https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreBackend.cpp#L648-L655
- SGLang internal sockets of attention data parallelism and `SGLANG_ZMQ_ALLOWED_PEERS` at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L966-L1061 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L562-L599. Sources for this item (2 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L677-L722 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/load_snapshot.py#L923-L930. Sources for this item (3 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L288-L307 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L490-L529
- SGLang prefill and decode sockets at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/disagg_service.py#L22-L47 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L3939-L3943. Sources for this item (2 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L4281-L4287 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L441-L443. Sources for this item (3 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/pp_consensus_store.py#L71-L77 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/pd_disaggregation_hook.py#L274-L324. Sources for this item (4 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/rust/sglang-server/src/api_server/http/app.rs#L258-L268
- SGLang KV cache events at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 2): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L812-L832 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L613-L656. Sources for this item (2 of 2): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L776-L805 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L280-L290
- SGLang optional helper listeners at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1359-L1374 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1399-L1403. Sources for this item (2 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1445-L1449 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/elastic_ep/expert_backup_manager.py#L57-L66. Sources for this item (3 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/hf3fs/mini_3fs_metadata_server.py#L204-L214 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/hf3fs/mini_3fs_metadata_server.py#L509-L517. Sources for this item (4 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1251-L1266 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine_info_bootstrap_server.py#L47-L90. Sources for this item (5 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/device_communicators/shm_broadcast.py#L234-L249 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/gated_launch.py#L75-L99. Sources for this item (6 of 6): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/bootstrap.py#L225-L227
- SGLang load feed, health server of later nodes, diffusion role metrics and leader link at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/scheduler_components/load_publisher.py#L111-L125 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/server_utils.py#L253-L300. Sources for this item (2 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1322-L1331 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/observability/metrics.py#L47-L54. Sources for this item (3 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/scheduler_components/shm_tag_exchange.py#L158-L176
- SGLang encoder over gRPC and the native gRPC port at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L84-L88 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L282-L286. Sources for this item (2 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/grpc_server.py#L290-L310 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/rust_server/config.py#L510-L519. Sources for this item (3 of 3): https://github.com/sgl-project/sglang/blob/v1.0.1/rust/sglang-server/src/utils/startup.rs#L22-L47
- SGLang embedding ports of the language workers at v1.0.1 (read in source, not run; checked December 2026). Sources for this item: https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L2053-L2059 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L2213-L2216
- SGLang diffusion scheduler, role and stage sockets at v1.0.1 (read in source, not run; checked December 2026). Sources for this item (1 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L3706-L3729 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/disagg.py#L19-L25. Sources for this item (2 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/orchestrator.py#L400-L421 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/scheduler_mixin.py#L463-L470. Sources for this item (3 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L687-L699 and https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/managers/scheduler.py#L171-L177. Sources for this item (4 of 4): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/launch.py#L144
- SGLang native gRPC port refused beside either key at v1.0.1 (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L311-L327
- SGLang media host flags at v1.0.1 (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/mm.py#L101-L121
- SGLang native TLS fields at v1.0.1 (read in source, not run; checked December 2026): https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L150-L166
- SGLang release notes for v1.0.1 and the releases before it, checked December 2026: v0.5.23 as the last v0.5 release, v1.0.0 for the endpoints that need an admin key (#49896) and the key redaction (#48518), and v1.0.1 for the private media host block (#51738). Sources for the SGLang release notes: https://github.com/sgl-project/sglang/releases/tag/v0.5.23, https://github.com/sgl-project/sglang/releases/tag/v1.0.0 and https://github.com/sgl-project/sglang/releases/tag/v1.0.1
- SGLang security advisories, each with its patched release in its text, checked December 2026. Sources for the advisories (1 of 4): https://github.com/sgl-project/sglang/security/advisories/GHSA-r8xv-p3w3-58q4, https://github.com/sgl-project/sglang/security/advisories/GHSA-cpqq-22v3-2wfm and https://github.com/sgl-project/sglang/security/advisories/GHSA-f4vj-wx52-xw47. Sources for the advisories (2 of 4): https://github.com/sgl-project/sglang/security/advisories/GHSA-g9rw-rvrw-h747, https://github.com/sgl-project/sglang/security/advisories/GHSA-q2qw-8xmh-cvvp and https://github.com/sgl-project/sglang/security/advisories/GHSA-fpcf-r8v9-57v9. Sources for the advisories (3 of 4): https://github.com/sgl-project/sglang/security/advisories/GHSA-xmq5-469h-5mwf, https://github.com/sgl-project/sglang/security/advisories/GHSA-fm7p-7wpc-xq28 and https://github.com/sgl-project/sglang/security/advisories/GHSA-f86f-x7qc-88rq. Sources for the advisories (4 of 4): https://github.com/sgl-project/sglang/security/advisories/GHSA-6c2x-4694-jcfw
- TGI launcher: `api_key` is `#[clap(long, env)]`, and the launcher pushes `--api-key` and the value into the router's arguments (pinned tag v3.3.7): https://github.com/huggingface/text-generation-inference/blob/v3.3.7/launcher/src/main.rs
- Linux ACLs, acl(5): default ACL inheritance and how a default ACL takes the place of the umask for new files (man-pages; checked against the local acl 2.3.2 manual, October 2026): https://man7.org/linux/man-pages/man5/acl.5.html
- getfacl(1): `-d` (default ACL), `-c` (omit the header) and `-p` (keep leading `/`) options (man-pages; checked against the local acl 2.3.2 manual, October 2026): https://man7.org/linux/man-pages/man1/getfacl.1.html
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- llama: llama.cpp (e0dff58475bc9ed68eedcb265ee998f2fcabb3b1)
- vllm: vLLM (v0.36.0)
- tgi: TGI launcher/image (v3.3.7)
- sglang: SGLang (v1.0.1)
- sglang-old: SGLang earlier release (v0.5.20)
- sglang-last: SGLang earlier release (v0.5.23)
- gradio: Gradio server source (6.34.0)
- torch: PyTorch (v2.15.0)
- vllm-advisories: vLLM security advisory records (unknown)
- sglang-advisories: SGLang security advisory records (unknown)
- vllm-a: vLLM source of the recorded runs (dee37d89115db4c94a820a79a78a7828e141c910)
- tgi-router: TGI router (24ee40d143d8d046039f12f76940a85886cbe152)
- tgi-docs: TGI documentation (unknown)
- sglang-rolling: SGLang documentation (rolling) (unknown)
- triton: Triton source (546a78766fb112128aa0b10a70c55f4f39c3b1df)
- triton-rolling: Triton documentation (rolling) (unknown)
- lmstudio: LM Studio documentation (unknown)
- webui: text-generation-webui source (c022565b1257a9c7d9a5128c8b4c03587559cf08)
- webui-api: text-generation-webui API source (619a2b8ee4b7e48541a9be5c07e04cd31b91b44f)
- webui-docs: text-generation-webui API documentation (ceade2eb1ba3f84518076270df2240b6bbb01da0)
- curl: curl minimum write-out version (7.75.0)

Claims (full source mapping in the JSON block below):

- llama-bind (REASONED; llama): llama-server defaults to 127.0.0.1:8080. Guide advice: retain loopback and exclude inherited LLAMA_ARG_* overrides.
- llama-key (REASONED; llama): api-key-file reads one key per line, with # comments. Guide advice: protect the plaintext file and avoid argv/environment secret exposure.
- llama-env (REASONED; llama): Guide advice: clear LLAMA_API_KEY and LLAMA_ARG_API_KEY_FILE; reject a file without a key line and test native refusal/acceptance directly.
- llama-tls (REASONED; llama): Native PEM TLS needs a build with DLLAMA_OPENSSL=ON and ssl-key-file/ssl-cert-file; otherwise use a TLS proxy.
- vllm-key (REASONED; vllm): --api-key takes precedence over the VLLM_API_KEY fallback. Guide advice: keep secrets out of launch argv.
- vllm-file (REASONED; vllm): --config=FILE is accepted without loading the key. Guide advice: use protected YAML via two-word --config FILE and clear inherited VLLM_API_KEY.
- vllm-process (REASONED; vllm): Python spawn transfers API server arguments through a pipe; the opt-in Rust frontend and the auto dry run put api_key in --args-json argv, so clear VLLM_USE_RUST_FRONTEND.
- vllm-logs (REASONED; vllm): HTTP startup redacts api_key, but gRPC logs the argument set unredacted. Guide advice: protect those logs.
- vllm-scope (REASONED; vllm): API key covers /v1, /v2, /inference and /cohere; /invocations, other listed routes, enabled profiler routes and unprotected plugins remain outside it. RL routes and release_kv_cache_memory exist only with VLLM_SERVER_DEV_MODE=1, also keyless.
- vllm-cors (REASONED; vllm): CORS allowed_origins defaults to an empty list at v0.36.0; it was * at v0.30.0. Guide advice: list exact origins and never * with credentials.
- vllm-bind (REASONED; vllm): Unset frontend host listens on 0.0.0.0:8000. Guide advice: explicitly select 127.0.0.1.
- vllm-tls (REASONED; vllm): Frontend ssl-keyfile, ssl-certfile and ssl-ca-certs support TLS. Guide advice: a proxy or tunnel remains the recommended boundary.
- vllm-isolation (REASONED; vllm): HTTP key/TLS do not protect internal TCPStore, ZMQ or collective channels; the vLLM security guide advises isolating nodes so internal ports reach only trusted hosts, and vLLM treats the Ray cluster as one trust domain. Guide advice: treat Ray as one trust domain.
- vllm-store (REASONED; vllm): TCPStore listens on all interfaces by default; stateless rank-zero binding and other rendezvous paths differ. Guide advice: inventory actual transport sockets.
- vllm-master (REASONED; vllm): Multi-node multiprocessing uses master-addr and master-port, default 29501; DP adds ports and Ray V2 can bind port zero.
- vllm-handshake (REASONED; vllm): Remote/elastic multiprocessing DP uses startup TCP handshake on data-parallel-address/rpc-port, default 29550; otherwise IPC, with Ray bypassing that constructor.
- vllm-channels (REASONED; vllm): Remote engine request/result and coordinator channels use dynamic TCP, local paths generally IPC with elastic exceptions.
- vllm-queues (REASONED; vllm): Worker queues add dynamic TCP only for remote readers, using detected multiprocessing or Ray node addresses; headless removes only the HTTP frontend.
- nixl (REASONED; vllm): Opt-in NIXL handshake defaults localhost:5600 plus DP index and starts with metadata; its host/port settings are separate.
- mooncake (REASONED; vllm): Producer/kv_both bootstrap uses wildcard 8998 at selected ranks; producer workers use node IP/dynamic ports; consumer-only workers omit those listeners.
- vllm-p2p (REASONED; vllm, vllm-advisories): The P2P KV-offload tier binds a ZeroMQ socket on localhost:5710 plus the data-parallel index by default; v0.36.0 fixes late messages on reused request IDs. Guide advice: admit those ports only from trusted peers.
- vllm-grpc (REASONED; vllm): Optional gRPC replaces HTTP with unauthenticated plaintext on host/port, default 0.0.0.0:8000; Rust-only grpc-port adds a keyless plaintext gRPC listener on host, which can expose prompt and output tokens when KV cache events are on.
- vllm-supervisor (REASONED; vllm): Multi-port external-LB mode adds keyless health supervision after child readiness on host:9256 by default; frontend TLS options apply.
- vllm-node-ip (REASONED; vllm): Automatic node detection can choose public IP or fall back to wildcard. Guide advice: set per-node VLLM_HOST_IP and serving master/DP addresses deliberately.
- vllm-ports (REASONED; vllm): VLLM_PORT starts allocation, not a firewall range; DP fallback variables are not serving-flag substitutes and DP master port also reserves ten ports.
- vllm-single (REASONED; vllm): Single-GPU normally uses a file store and local IPC at v0.36.0; Gloo groups still require listener inventory.
- tgi-bind (REASONED; tgi): Launcher defaults 0.0.0.0:3000 via hostname/port flags or HOSTNAME/PORT. Guide advice: bind privately.
- tgi-image (REASONED; tgi): Main image sets PORT=80; Docker's non-IP hostname makes router fall back to wildcard.
- tgi-lifecycle (REASONED; tgi-docs): Guide records maintenance mode and archive on 2026-03-21. Guide advice: retain controls and plan migration.
- tgi-key-argv (REASONED; tgi): Launcher passes API_KEY or --api-key to router argv; no launcher input avoids that exposure to local process observers.
- tgi-auth (REASONED; tgi-router): Bearer middleware protects base inference routes with 401, not health/info/metrics, KServe, v1/models or Vertex prediction. Guide advice: enforce proxy allowlists/auth.
- tgi-tls (REASONED; tgi-docs): Launcher has no TLS option. Guide advice: terminate TLS in front.
- tgi-metrics (REASONED; tgi-docs, tgi): Separate Prometheus listener defaults 9000 and is unauthenticated. Guide advice: keep it private.
- sglang-bind (REASONED; sglang): SGLang defaults 127.0.0.1:30000. Guide advice: retain private host/port.
- sglang-auth (REASONED; sglang, sglang-old, sglang-last): api-key protects ordinary endpoints and admin-api-key administrative ones; from v1.0.0 weight updates, LoRA loading and profiling are refused without an admin key. Before it, the API key unlocked weight updates only on a server with no admin key. flush_cache and abort_request take the admin key if set, else the API key. An empty API key leaves ordinary requests open.
- sglang-file (REASONED; sglang, sglang-old): Protected YAML --config keeps both keys out of kernel argv; SGLANG_ADMIN_API_KEY is an environment input for the admin key from v1.0.0 and is absent from the v0.5.20 registry, and neither registry has one for the API key.
- sglang-log (REASONED; sglang, sglang-old, sglang-last): The INFO startup log of server_args redacts both keys at v1.0.1 and holds them at v0.5.20 and v0.5.23. Guide advice: protect the log of a release before v1.0.0.
- sglang-info (REASONED; sglang, sglang-advisories): server_info and get_server_info redact both keys and launch_command at v1.0.1, where the API key is enough for them; v0.5.8 through v0.5.23 disclose the keys. Guide advice: upgrade, rotate exposed keys and keep both routes off the proxy allowlist.
- sglang-fixes (REASONED; sglang-advisories): Ten advisories on keys, checkpoints and listeners are fixed between v0.5.21 and v1.0.0. A specific network address in --host still exposes the diffusion scheduler socket. Guide advice: in every version, firewall the scheduler, embedding and disaggregation server ports.
- sglang-media (REASONED; sglang): v1.0.1 answers 400 to media URLs at private, loopback, link-local or cloud metadata addresses unless allow-private-media-hosts is set or allowed-media-domains names the host; setting the latter refuses other hosts. Guide advice: leave the first off and list only trusted hosts.
- sglang-servers (REASONED; sglang, sglang-last, sglang-advisories): The diffusion server has no key check before v1.0.1. The encoder server ignores the API key: its data routes are keyless at v1.0.1 and every route is at v0.5.23. Guide advice: run v1.0.1 for diffusion and firewall the encoder port.
- sglang-grpc (REASONED; sglang, sglang-old, sglang-advisories): From v0.5.20 startup refuses grpc-port when either key is set, since that listener bypasses the HTTP key check; before v1.0.0 the legacy gRPC modes, on port plus 10000 by default, skip the refusal. At v1.0.1 grpc-mode works only with encoder-only and serves the encoder over plaintext gRPC on --port without a key. Guide advice: on every release, admit only trusted clients to the gRPC port.
- sglang-multiworker (REASONED; sglang, sglang-old, sglang-last): Before v1.0.0 a server with tokenizer-worker-num above 1 refuses an API key and ignores the admin key. Guide advice: use one worker, or upgrade.
- sglang-bootstrap (REASONED; sglang, sglang-old): The bootstrap server of a language-only process (default port 8997) takes no key on its routes. Guide advice: admit only the deployment's hosts; enough are the encoder hosts and language workers for this port, and the encoder hosts for the embedding ports.
- sglang-roles (REASONED; sglang): At v1.0.1 a standalone diffusion role binds its work socket on every interface. The disaggregation server binds its scheduler port and the result ports after it on the --host address, and stage sockets take messages without a key. Guide advice: firewall these ports, and admit only deployment hosts.
- sglang-websocket (REASONED; sglang, sglang-last): Before v1.0.0 the key check skips WebSocket requests, so /v1/realtime answers without a key even when one is set. Guide advice: refuse that route at the proxy, or upgrade.
- sglang-store (REASONED; sglang, torch): At v1.0.1 every start of a language model or encoder server opens PyTorch's rendezvous store on every interface, whatever --host says, and the store checks no key. Its port is that of dist-init-addr, nccl-port or a free one, normally from 22000 to 29999. Guide advice: block every inbound port that you do not serve on purpose.
- sglang-store-more (REASONED; sglang, torch): At v1.0.1 diffusion on several GPUs opens the rendezvous store on master-port, default 30005; the NIXL and elastic Mooncake modes add a second store, default port 29600.
- sglang-ports-conditions (REASONED; sglang): At v1.0.1 the diffusion scheduler port 5555 is randomized up to 5655 without strict-ports; backup needs elastic-ep-backend; native gRPC needs the Rust server, whose HTTP API also listens after port; load publishing and a no-address port exchange open too. Guide advice: admit only the deployment's own hosts.
- sglang-supernode (REASONED; sglang): At v1.0.1 the Supernode storage backend binds a ZeroMQ publisher at a configured ready_event_endpoint; its TCP peer control requires mutual TLS. Guide advice: admit only the deployment's own hosts.
- sglang-peers (REASONED; sglang, sglang-advisories): With attn-dp-size above 1, internal sockets listen on dist-init-addr ports plus 1, 2, 5, 6, 13 and free ones. SGLANG_ZMQ_ALLOWED_PEERS narrows only these; empty admits every peer. CVE-2026-93034 (to v0.5.20, no fixed release named) describes code execution in this decoder. Guide advice: keep the firewall.
- sglang-webui (REASONED; sglang, gradio): SGLang v1.0.1 starts the diffusion web UI on webui-port, default 12312, with no login or address; Gradio 6.34.0 uses GRADIO_SERVER_NAME or 127.0.0.1, and opens a public link on GRADIO_SHARE or a hosted notebook. SGLang does not pin that Gradio version.
- sglang-pd (REASONED; sglang): The prefill bootstrap registry (default port 8998) listens on the --host address with no key, or on the API port with the Rust server, and every prefill and decode rank opens a free port on the network address. Guide advice: admit only the deployment's hosts and keep the registry routes off the proxy allowlist.
- sglang-events (REASONED; sglang): With the zmq publisher, kv-events-config publishes prompt token ids without a key on port 5557 plus the data-parallel rank, on every interface by default; replay_endpoint opens a second port. Guide advice: for a local consumer, bind a loopback address.
- sglang-helpers (REASONED; sglang): Optional helpers at v1.0.1 listen without a key: the debug dumper, the expert backup (default from port 10000), the mini 3FS metadata server (default port 18000) and the weight transfer registry (default port 6789). Guide advice: the list may not be complete, so block by default.
- sglang-helpers-more (REASONED; sglang): At v1.0.1 these also listen without a key: the broadcast between nodes, the gated launch port, the load feed, the health server of later nodes, the metrics of a diffusion role and the leader link between two hosts.
- sglang-tls (REASONED; sglang-rolling, sglang): ssl-keyfile/ssl-certfile/ssl-ca-certs provide native TLS; enable-ssl-refresh reloads renewed certificates.
- triton-listeners (REASONED; triton): Triton defaults to wildcard HTTP 8000, gRPC 8001 and metrics 8002. Guide advice: bind each privately.
- triton-protocols (REASONED; triton, triton-rolling): HTTP/gRPC default enabled; the Triton deployment guide advises exposing only required capabilities, so disable unused protocols and metrics. Guide advice: keep gateway authorization.
- triton-tls (REASONED; triton): gRPC supports TLS and mutual TLS with certificate/key flags; HTTP requires fronting TLS.
- triton-secrets (REASONED; triton): The restricted-API handlers pass getopt_long optarg to ParseRestrictedFeatureOption, which extracts the literal key/value from the argument; these flags put the secret in argv.
- triton-categories (REASONED; triton): All nine compiled categories default unrestricted; restrictions are per category/protocol, and groups must not overlap.
- triton-health (REASONED; triton): Unrestricted health/metadata/inference, including HTTP generate/generate_stream, need no key; restricting health also affects probes.
- triton-logging (REASONED; triton): Logging API reads settings/file path and changes verbosity/format/levels, but cannot change log_file.
- triton-trace (REASONED; triton): Trace settings API remains available when tracing is OFF; default triton mode needs a startup file path before enabling tracing, and API cannot change that path.
- triton-shm (REASONED; triton): Shared-memory status is readable; registration/use defaults off until allow-client-shm=true, with GPU/platform restrictions.
- triton-repository (REASONED; triton): Repository index is readable; API load/unload require explicit mode, not default none or poll, and can accept config/inline files or unload dependents.
- triton-reads (REASONED; triton): Model-config and supported statistics reads are independent of model-control mode.
- triton-denial (REASONED; triton): HTTP expects configured header and returns 403 on failure; gRPC prefixes triton-grpc-protocol- and returns UNAVAILABLE with restriction message.
- triton-cloud (REASONED; triton): Conditional Vertex/SageMaker listeners need separate inventory/isolation; SageMaker invoke bypasses restrictions and Vertex redirect headers can reach unrestricted metrics.
- triton-metrics (REASONED; triton): Metrics 8002 at /metrics or /metrics/ is unauthenticated and outside both restriction flags. Guide advice: isolate or disable it.
- lmstudio-bind (REASONED; lmstudio): Desktop server uses localhost:1234; Serve on Local Network or bind 0.0.0.0 widens access.
- lmstudio-auth (REASONED; lmstudio): Authentication defaults off; Require Authentication and bearer tokens are documented for 0.4.0+. Guide advice: enable it before remote access.
- lmstudio-tls (REASONED; lmstudio): Server settings list no TLS. Guide advice: use a tailnet or authenticated TLS proxy for remote access.
- webui-listeners (REASONED; webui, webui-api): Gradio defaults 127.0.0.1:7860; optional --api defaults 127.0.0.1:5000; both start unauthenticated.
- webui-bind (REASONED; webui, webui-api): --listen widens both enabled surfaces; listen-port/api-port move them and listen-host only works with listen.
- webui-publication (REASONED; webui-api, webui): --share publishes Gradio UI and --public-api publishes API through a Cloudflare tunnel. Guide advice: treat both as publication.
- webui-ui-auth (REASONED; webui): gradio-auth-path protects UI only; file entries split on commas/newlines and every colon, so use permitted username and generated hex password.
- webui-api-auth (REASONED; webui-api, webui-docs): api-key protects OpenAI routes via bearer and Anthropic messages via x-api-key; admin-key protects administration and defaults to api-key, not vice versa.
- webui-key-logs (REASONED; webui-api, webui): API startup logs api-key and distinct admin-key in plaintext at INFO. Guide advice: protect output and rotate after disclosure.
- webui-file (REASONED; webui): API keys lack file/environment flags; private external user-data-dir CMD_FLAGS.txt supplies in-process arguments, keeping keys out of kernel argv.
- webui-checkout (REASONED; webui): Checkout CMD_FLAGS.txt is tracked; git diff/stash and one-click autostash/reset can expose or discard keys. Guide advice: use a new private directory outside checkout.
- webui-launcher (REASONED; webui): One-click unquoted argument joining and shell=True can split paths or execute shell syntax. Guide advice: run server.py directly.
- webui-api-only (REASONED; webui, webui-docs): --api --nowebui removes UI; ssl-keyfile/ssl-certfile provide both surfaces TLS. Guide advice: proxy TLS/auth is the recommended pattern.
- webui-host (REASONED; webui-api): Loopback API rejects Host other than localhost/127.0.0.1 with 400 unless listen/public-api is set; proxy must rewrite Host.
- verify-listeners (REASONED; llama, vllm, tgi, triton, sglang): Guide advice: inspect all backend listeners, namespaces and publications. ss alone proves no external isolation.
- verify-proxy-auth (REASONED; tgi-router, curl): Proxy model-list probes expect no-key 401 and keyed 200/list; only the backend listener's own 401 shows its key is enforced, and TGI model listing does not establish native key enforcement.
- verify-invocations (REASONED; vllm): Unknown-model 404 or proxy-intercepted errors cannot establish vLLM route denial. Guide advice: use valid JSON/served model and upstream evidence.
- verify-webui (REASONED; webui-api, curl): No-key API model-list 200 is exposure; 401 is inconclusive until confirmed at the API listener, as a proxy's 401 looks the same; TLS/transport errors or invalid Host are inconclusive and proxy rejection proves only proxy policy.
- verify-triton (REASONED; triton, curl): Direct HTTP logging should change from 200/settings to 403/restriction; other errors prove neither this control nor other categories/protocols.
- verify-cluster (REASONED; vllm): Guide advice: inventory startup/dynamic sockets; trusted peers connect to cross-node endpoints while outsiders fail with firewall evidence; local-only endpoints need local positive controls.
- verify-transport (REASONED; vllm): TCP probe establishes only reachability; stale ports, wrong address or stopped service are inconclusive, and RDMA/non-TCP need separate tests.
- vllm-parser-run (DEMONSTRATED; vllm-a): Isolated parser harness with stubbed logger/minimal serve parser loaded --config FILE but not --config=FILE; no vLLM server was run.
- webui-parser-run (DEMONSTRATED; webui): Imported shared.py parsed keys and a later flag from a private path containing a space while kernel cmdline held neither; no server was run.
- argv-test (DEMONSTRATED; llama, vllm-a, sglang-old, tgi, webui, triton): Recorded procps-ng 4.0.4 stub-process checks distinguish named secret flags from file flags; JSON, abbreviations, hidden/scrubbed argv remain misses.

````json
{
  "schema": 1,
  "checked": "2026-12-26",
  "documentation_checked": "2026-09",
  "body_sha256": "fd604c64ebee6a7e4df3bd4093fa91dd9d9a31ce113b5a5b941cdd4180752362",
  "components": {
    "llama": {
      "name": "llama.cpp",
      "basis": "e0dff58475bc9ed68eedcb265ee998f2fcabb3b1",
      "sources": {
        "s808f8d1c8da9": "https://github.com/ggml-org/llama.cpp/blob/e0dff58475bc9ed68eedcb265ee998f2fcabb3b1/tools/server/README.md"
      }
    },
    "vllm": {
      "name": "vLLM",
      "basis": "v0.36.0",
      "sources": {
        "s5ea500d68718": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L188-L312",
        "sf50d1693d0c6": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/serve/middleware/authenticate.py#L12-L64",
        "sb4b326e91cd3": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L305-L327",
        "sd9023c293754": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/launcher.py#L380-L394",
        "s441b446449b0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/launcher.py#L418-L441",
        "saf4e41044551": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L157-L186",
        "s3de638c994ef": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L3-L55",
        "s9425812aaeb6": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L560-L656",
        "s40870f378137": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/parallel_state.py#L1948-L2075",
        "s27160a6d3e04": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/utils.py#L565-L604",
        "sc1d134f2ac65": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/utils.py#L771-L784",
        "sb4960b682e9d": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/config/parallel.py#L240-L571",
        "sc54f9fa4796c": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/config/parallel.py#L1287-L1357",
        "s2db1c703701e": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/ray_executor_v2.py#L130-L142",
        "s37fee737f4d6": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1140-L1211",
        "s6363480fc3c7": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1254-L1434",
        "sc550d21131cc": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/coordinator.py#L56-L77",
        "s2f142d073206": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/device_communicators/shm_broadcast.py#L564-L582",
        "s2d648ecad167": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/multiproc_executor.py#L179-L201",
        "s725bdd7d13e0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/ray_executor_v2.py#L329-L338",
        "saf3ab4d8c3d3": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L237-L286",
        "s4ab96dc621bb": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/nixl/base_scheduler.py#L353-L446",
        "s16290cacdb8c": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/nixl/base_scheduler.py#L78-L84",
        "s083b1ecbf92d": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1938-L1945",
        "s30f5ddcff8a0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L2850-L2885",
        "s24d660b5340b": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L3828-L3854",
        "sa3ed5eafa9e3": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L5693-L5742",
        "sb7143bf2f0b1": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/kv_transfer/kv_connector/v1/mooncake/mooncake_connector.py#L2431-L2589",
        "s3739ab237e5f": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L504-L511",
        "sdf9b2b2560ab": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/grpc_server.py#L192-L235",
        "sd54aff9d3726": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L162-L165",
        "s5a9d68a7f900": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L102-L112",
        "s4f74c519f2df": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L325-L327",
        "sa3e0276deb31": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/dp_supervisor.py#L244-L262",
        "sf4066574c7b0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/dp_supervisor.py#L346-L372",
        "s8ee807f86135": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L53-L92",
        "sb33dda1fca3e": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/engine/arg_utils.py#L2631-L2657",
        "s20f840cd15da": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L754-L768",
        "sa0eaff74e53a": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L146-L226",
        "s24daca928d9f": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1666-L1678",
        "s8dd20bcfcbc8": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/distributed/parallel_state.py#L518-L531",
        "s0d4918a47864": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/network_utils.py#L126-L127",
        "s1ea4a5e8c997": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/executor/uniproc_executor.py#L68-L74",
        "s2d6d1ba67dee": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L350-L353",
        "sfb84ab66aea1": "https://github.com/vllm-project/vllm/blob/v0.30.0/vllm/entrypoints/launchers/cli_args.py#L291",
        "s3122ffc1cc31": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L519-L552",
        "sadde9f0826d1": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L335-L337",
        "sb1eb6ff1304a": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L466-L488",
        "sba034150bf7a": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/engine/utils.py#L1236-L1241",
        "s83a753b4160c": "https://github.com/vllm-project/vllm/releases/tag/v0.32.0",
        "sa075624a3f26": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L358-L368",
        "sda68a264a4e9": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/serve/middleware/register.py#L32-L36",
        "s10a5de2ccb82": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L863-L864",
        "s4bf4f4603731": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L371-L372",
        "sf025c76cea80": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L559-L604",
        "s4ad6aec59a93": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L633-L645",
        "s929e4fe8821a": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/utils/argparse_utils.py#L670-L671",
        "s850ff450894f": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L498-L503",
        "s5715be6276be": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/utils.py#L204-L253",
        "se262f35615d4": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/utils.py#L483-L485",
        "s20310155c0a0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/cli/serve.py#L80-L82",
        "s9ce4ec010fd0": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L596-L601",
        "s64ced8798112": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/frontend_selection.py#L188-L197",
        "s3542d055c521": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/startup.py#L48-L60",
        "s454e8e781666": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/startup.py#L94-L96",
        "s2088fcb55ba7": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/grpc_server.py#L169",
        "sceb7f5916082": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/common/cli_args.py#L369-L374",
        "s44739fae5edd": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/features/sleep_mode.md#L297-L305",
        "s91b7ed3ec73a": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/entrypoints/launchers/api_server/routers.py#L46-L49",
        "se6454f02a05f": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/envs.py#L1946-L1955",
        "sb4b625652c59": "https://github.com/vllm-project/vllm/blob/v0.36.0/docs/usage/security.md#L385-L403",
        "s6fae35c59052": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/manager.py#L356-L364",
        "sfae2d7cb67c4": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/manager.py#L383",
        "sf391e8498995": "https://github.com/vllm-project/vllm/blob/v0.36.0/vllm/v1/kv_offload/tiering/p2p/control/zmq.py#L178-L182"
      }
    },
    "tgi": {
      "name": "TGI launcher/image",
      "basis": "v3.3.7",
      "sources": {
        "s6d442de48f37": "https://github.com/huggingface/text-generation-inference/blob/v3.3.7/launcher/src/main.rs#L769-L774",
        "se7504fa5bd0c": "https://github.com/huggingface/text-generation-inference/blob/v3.3.7/Dockerfile#L147-L149",
        "sbe4cfd078ceb": "https://github.com/huggingface/text-generation-inference/blob/v3.3.7/router/src/server.rs#L1906-L1910",
        "s3f8623221ee5": "https://github.com/huggingface/text-generation-inference/blob/v3.3.7/launcher/src/main.rs"
      }
    },
    "sglang": {
      "name": "SGLang",
      "basis": "v1.0.1",
      "sources": {
        "se0cb2ed85423": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/peer.py#L355-L364",
        "s8dc5eda5ff1e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/transport.py#L176-L182",
        "s2e3b343a3959": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/supernode/transport.py#L250-L258",
        "s5bbb457fa78a": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L1715-L1730",
        "sda3fc86238bd": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1292-L1296",
        "s50fa2a09d9bc": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L328-L334",
        "s8e0636ebd46e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/rust_server/server.py#L177-L196",
        "sb0015d1fd62d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/observability.py#L143-L146",
        "s3fd09678eb28": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L560-L625",
        "sdaa6767acd8f": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/apps/webui/main.py#L271-L276",
        "s81373394b457": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/worker.py#L263-L287",
        "s2f5196f08a41": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/coordinator.py#L279-L302",
        "s0c73ff803fd1": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L533-L588",
        "sec514a1d1e26": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L649-L657",
        "s5a5552afafaa": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/disagg.py#L102-L120",
        "s191760d9a328": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/disagg.py#L185-L188",
        "sf474d62b4d1a": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/tokenizer_manager.py#L1213-L1227",
        "s057a36a17daf": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L177-L207",
        "s09df83200951": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/multimodal/media_io.py#L267-L270",
        "s79f9dfb6a9a5": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L4640-L4647",
        "s79fbc7576d9d": "https://github.com/sgl-project/sglang/blob/v1.0.0/python/sglang/multimodal_gen/runtime/server_args/server_args.py",
        "sd7803c5ebc23": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/entrypoints/http_server.py#L815-L817",
        "sdab04ef2b17d": "https://github.com/sgl-project/sglang/blob/v1.0.0/python/sglang/multimodal_gen/runtime/entrypoints/http_server.py#L662-L724",
        "s579617e80ca6": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L214",
        "s7d7be96d6bf8": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L74-L75",
        "s60cb72a38c76": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L171-L178",
        "s46c652571b1d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L190-L196",
        "sc04b050c9759": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L457-L459",
        "s628dbeee4469": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/server_args_config_parser.py#L142-L214",
        "s2b2156d0c4b8": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/server_args_config_parser.py#L92-L107",
        "s8b58e0dc8ee7": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/environ.py",
        "sbea289ab71de": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1249",
        "sfba837abf3ad": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L367-L379",
        "sf5195ef4366e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L840-L847",
        "s6e2cebd49c37": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L868-L874",
        "sf88d61c5e27d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/http_server.py#L917-L950",
        "s5c6d68984573": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L145-L151",
        "sfd9f9562ecf1": "https://github.com/sgl-project/sglang/releases/tag/v1.0.0",
        "s3afd7ebaebb2": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L29-L35",
        "sb7ae631722e9": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L191-L192",
        "s3b9bc855954d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L742-L772",
        "s3b07b17d5371": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/server_utils.py#L208-L217",
        "s5834bff256c9": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L150-L166",
        "s3badbff6e03e": "https://github.com/sgl-project/sglang/releases/tag/v1.0.1",
        "sb488945a26f1": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth_levels.json",
        "s0f416ff880f3": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/auth.py#L173-L188",
        "s152e84a6ad55": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L311-L327",
        "s05f057ddcc07": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/mm.py#L101-L121",
        "sf7f70529ac6f": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/http_server.py#L97-L99",
        "s4b9f631f16ef": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/http_server.py#L282-L487",
        "s568bc388398d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/pyproject.toml#L6",
        "sc7b4f7e80cf6": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/bootstrap.py#L259-L274",
        "s48f4b344f6fe": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2747-L2754",
        "s0bdf750a2caf": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2762-L2775",
        "sc7a57584b1ca": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/parallel_state.py#L2631-L2662",
        "sc6be00756cde": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L922-L927",
        "se7865e6ee7e5": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L245-L260",
        "s27dd3c9cedec": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/managers/gpu_worker.py#L462-L487",
        "s50b5f4215f48": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L1731-L1734",
        "s58c0009e2cbb": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/runtime.py#L1768-L1774",
        "scf038acc84d1": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/server_args.py#L966-L1061",
        "sef6f2384737f": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L562-L599",
        "s236b9ea91880": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/data_parallel_controller.py#L677-L722",
        "sde33f7bc6083": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/load_snapshot.py#L923-L930",
        "sf7f364768e28": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L288-L307",
        "sd1dcc58aacad": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/utils/network.py#L490-L529",
        "sb950eb1696cd": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/disagg_service.py#L22-L47",
        "s326d35c1f3fe": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L3939-L3943",
        "s002e1587d238": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L4281-L4287",
        "se27b788fcfd8": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/common/conn.py#L441-L443",
        "saa88a2059847": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/pp_consensus_store.py#L71-L77",
        "s181c84126d8d": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/pd_disaggregation_hook.py#L274-L324",
        "sde8e22c56a0a": "https://github.com/sgl-project/sglang/blob/v1.0.1/rust/sglang-server/src/api_server/http/app.rs#L258-L268",
        "sbb2658ebdaae": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L812-L832",
        "s05121ea0bfb5": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L613-L656",
        "s9b7cb2aba1f8": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L776-L805",
        "s4c85472b0a69": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/kv_events.py#L280-L290",
        "s4f46cbb75833": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1359-L1374",
        "se2918fcc5a85": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1399-L1403",
        "s1835efa94456": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/debug_utils/dumper.py#L1445-L1449",
        "s032373377f4e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/elastic_ep/expert_backup_manager.py#L57-L66",
        "s2b6dee7e4f5e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/hf3fs/mini_3fs_metadata_server.py#L204-L214",
        "sd5b0786b2831": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/mem_cache/storage/hf3fs/mini_3fs_metadata_server.py#L509-L517",
        "s4656807cbaf4": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1251-L1266",
        "s36a099d7acbd": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine_info_bootstrap_server.py#L47-L90",
        "s36e932028f59": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/device_communicators/shm_broadcast.py#L234-L249",
        "se610eb5bc893": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/gated_launch.py#L75-L99",
        "s354a39ab61af": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/distributed/bootstrap.py#L225-L227",
        "s80f723f4849e": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/scheduler_components/load_publisher.py#L111-L125",
        "sa0a031a2e700": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/server_utils.py#L253-L300",
        "s376aa72a40be": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/entrypoints/engine.py#L1322-L1331",
        "sec0644ebe967": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/observability/metrics.py#L47-L54",
        "sad4bce729a68": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/managers/scheduler_components/shm_tag_exchange.py#L158-L176",
        "sd4e142d0e9c5": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/fields/serving.py#L84-L88",
        "sce7398caa1b8": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/arg_groups/serving_hook.py#L282-L286",
        "sb4154c1fdc78": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/grpc_server.py#L290-L310",
        "sea6075f345fb": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/rust_server/config.py#L510-L519",
        "sbe348e5ce1d7": "https://github.com/sgl-project/sglang/blob/v1.0.1/rust/sglang-server/src/utils/startup.rs#L22-L47",
        "sec969c6482f1": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L2053-L2059",
        "saad4869a1c5a": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/srt/disaggregation/encoder/receiver.py#L2213-L2216",
        "s55b2ff901173": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/server_args.py#L3706-L3729",
        "sebe7a7758eb0": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/server_args/disagg.py#L19-L25",
        "sd3ed3946581c": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/orchestrator.py#L400-L421",
        "se67100d10e0f": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/scheduler_mixin.py#L463-L470",
        "s41f132467352": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/launch_server.py#L687-L699",
        "s49b5ab6d7724": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/managers/scheduler.py#L171-L177",
        "s252770252b38": "https://github.com/sgl-project/sglang/blob/v1.0.1/python/sglang/multimodal_gen/runtime/disaggregation/deployment/launch.py#L144"
      }
    },
    "sglang-old": {
      "name": "SGLang earlier release",
      "basis": "v0.5.20",
      "sources": {
        "s862c415fb875": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/disaggregation/encoder/receiver.py#L175-L205",
        "sbc38aa8d7238": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/serving_hook.py#L385-L389",
        "sd5cb5b82f486": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/serving_hook.py#L328-L336",
        "s5423575176be": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L2578-L2606",
        "s3334b77adb1c": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L990-L991",
        "s074f867c453d": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/http_server.py#L1632-L1633",
        "s50e55d90147c": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/entrypoints/engine.py#L1109",
        "se29cdc6dade1": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/server_args.py#L311-L325",
        "sbf57dc2f54d2": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/arg_groups/fields/serving.py#L155-L162",
        "scc4de2d1f4bc": "https://github.com/sgl-project/sglang/blob/v0.5.20/python/sglang/srt/environ.py"
      }
    },
    "sglang-last": {
      "name": "SGLang earlier release",
      "basis": "v0.5.23",
      "sources": {
        "sc9f39072a0b6": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L2870-L2898",
        "s8eced87dcb81": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L258-L261",
        "sa3faaef18fd1": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1982-L1983",
        "s409d1d1d688f": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/utils/auth.py#L174-L177",
        "s45df86d35aa4": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/utils/auth.py#L128-L151",
        "s540add8c78f2": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1436-L1437",
        "s0bb11a15c469": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1025-L1026",
        "s6f8495a305a9": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/http_server.py#L1721-L1722",
        "sf18804041ebb": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/engine.py#L173-L174",
        "sc332b6da5a57": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/entrypoints/engine.py#L1185",
        "s03af295ee743": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/sampling/watermarking/core.py#L25-L30",
        "s3bb53ee4db7d": "https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/disaggregation/encoder/http_server.py"
      }
    },
    "gradio": {
      "name": "Gradio server source",
      "basis": "6.34.0",
      "sources": {
        "s07a2cf741a0d": "https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/blocks.py#L3576-L3587",
        "s5bd52a110403": "https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/http_server.py#L33",
        "s28be2ca05270": "https://github.com/gradio-app/gradio/blob/gradio%406.34.0/gradio/http_server.py#L118"
      }
    },
    "torch": {
      "name": "PyTorch",
      "basis": "v2.15.0",
      "sources": {
        "s9ea1fd57dd84": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/distributed/rendezvous.py#L214-L223",
        "s929e3e300103": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/TCPStore.cpp#L248-L272",
        "s7e6de716da84": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L261-L276",
        "s98e589c79134": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L1258-L1271",
        "s9ab42a8c65fc": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreLibUvBackend.cpp#L850-L862",
        "sdab79c301deb": "https://github.com/pytorch/pytorch/blob/v2.15.0/torch/csrc/distributed/c10d/store/TCPStoreBackend.cpp#L648-L655"
      }
    },
    "vllm-advisories": {
      "name": "vLLM security advisory records",
      "basis": "unknown",
      "sources": {
        "s5c4d77e77796": "https://github.com/vllm-project/vllm/security/advisories/GHSA-4hhp-h66f-j5j7",
        "s3977ca8ad115": "https://github.com/vllm-project/vllm/security/advisories/GHSA-h27m-wg45-v2gf"
      }
    },
    "sglang-advisories": {
      "name": "SGLang security advisory records",
      "basis": "unknown",
      "sources": {
        "s76e53e8afa1f": "https://www.cve.org/CVERecord?id=CVE-2026-93034",
        "sf743fd33b018": "https://github.com/sgl-project/sglang/security/advisories/GHSA-r8xv-p3w3-58q4",
        "se3f09a1daf49": "https://github.com/sgl-project/sglang/security/advisories/GHSA-cpqq-22v3-2wfm",
        "sd1d116db8ed0": "https://github.com/sgl-project/sglang/security/advisories/GHSA-f4vj-wx52-xw47",
        "s725f20734846": "https://github.com/sgl-project/sglang/security/advisories/GHSA-g9rw-rvrw-h747",
        "sbd6c51ce95f1": "https://github.com/sgl-project/sglang/security/advisories/GHSA-q2qw-8xmh-cvvp",
        "s4cc0a2a4f730": "https://github.com/sgl-project/sglang/security/advisories/GHSA-fpcf-r8v9-57v9",
        "s0c1d3fbd46c1": "https://github.com/sgl-project/sglang/security/advisories/GHSA-xmq5-469h-5mwf",
        "see71328844ab": "https://github.com/sgl-project/sglang/security/advisories/GHSA-fm7p-7wpc-xq28",
        "sa35748a12de2": "https://github.com/sgl-project/sglang/security/advisories/GHSA-f86f-x7qc-88rq",
        "sdc476d814bb3": "https://github.com/sgl-project/sglang/security/advisories/GHSA-6c2x-4694-jcfw"
      }
    },
    "vllm-a": {
      "name": "vLLM source of the recorded runs",
      "basis": "dee37d89115db4c94a820a79a78a7828e141c910",
      "sources": {
        "s7b472d8bd2d0": "https://github.com/vllm-project/vllm/blob/dee37d89115db4c94a820a79a78a7828e141c910/vllm/entrypoints/launchers/cli_args.py#L304",
        "safb9d5e38921": "https://github.com/vllm-project/vllm/blob/dee37d89115db4c94a820a79a78a7828e141c910/vllm/utils/argparse_utils.py#L329-L330"
      }
    },
    "tgi-router": {
      "name": "TGI router",
      "basis": "24ee40d143d8d046039f12f76940a85886cbe152",
      "sources": {
        "sc46baeb2e20d": "https://github.com/huggingface/text-generation-inference/blob/24ee40d143d8d046039f12f76940a85886cbe152/router/src/server.rs"
      }
    },
    "tgi-docs": {
      "name": "TGI documentation",
      "basis": "unknown",
      "sources": {
        "s07efbedb395d": "https://github.com/huggingface/text-generation-inference",
        "sf21d69ac884f": "https://huggingface.co/docs/text-generation-inference/reference/launcher"
      }
    },
    "sglang-rolling": {
      "name": "SGLang documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sd4ed6d838a92": "https://docs.sglang.io/docs/advanced_features/server_arguments"
      }
    },
    "triton": {
      "name": "Triton source",
      "basis": "546a78766fb112128aa0b10a70c55f4f39c3b1df",
      "sources": {
        "s33bf29bf71da": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.h#L191-L219",
        "s67ab19969241": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.h#L51-L67",
        "sa915d43059a2": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L708-L725",
        "sc8b533580b3b": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L558-L576",
        "s5f927b497e5d": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L508-L516",
        "s705af5df3dd8": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L632-L640",
        "s1b9ce89125bd": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/restricted_features.h#L37-L112",
        "sa9c069223fba": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2095-L2163",
        "s79fae2bcb514": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L3324-L3334",
        "s2a4cdfc6be30": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L4939-L4953",
        "s7f5038fa0fe2": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L2031-L2149",
        "s2fee6c80ec1d": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.h#L180-L188",
        "s4b469f1c21de": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L1759-L2027",
        "sce84579a9a6e": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/tracer.cc#L1244-L1249",
        "s682fdddf06a8": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/tracer.cc#L221-L232",
        "sc68b8b9a1b21": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L739-L750",
        "sb1f8ac2356f6": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_shared_memory.md#L29-L68",
        "s601665063934": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L2177-L2378",
        "s9fe885785c49": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_shared_memory.md#L65-L68",
        "s6f16e1d770dc": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L136-L152",
        "s48cab4cab77d": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L350-L400",
        "sa63a1d3d8242": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/docs/protocol/extension_model_repository.md#L59-L90",
        "s7d85aace8e33": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L424-L434",
        "s8501fbc9ecb4": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L1684-L1755",
        "s2f7f38a83db9": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.cc#L194-L225",
        "s614cd673f20f": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/grpc/grpc_server.h#L47-L49",
        "sad0e75f73ba4": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/sagemaker_server.cc#L198-L225",
        "s672bf7fa57b3": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L142-L145",
        "s0c7905e1e132": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L245-L272",
        "s0ce822aef316": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/vertex_ai_server.cc#L34-L37",
        "se9f3f1a88325": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.cc#L308-L345",
        "s9cd72f11c287": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/http_server.h#L143-L157",
        "s9b9781d2f4b7": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1329-L1330",
        "s187aa891771b": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1420-L1423",
        "sa56acd1228f1": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L1561-L1566",
        "sae12ee4472dc": "https://github.com/triton-inference-server/server/blob/546a78766fb112128aa0b10a70c55f4f39c3b1df/src/command_line_parser.cc#L2094-L2164"
      }
    },
    "triton-rolling": {
      "name": "Triton documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sf92f4669ae27": "https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/customization_guide/deploy.html"
      }
    },
    "lmstudio": {
      "name": "LM Studio documentation",
      "basis": "unknown",
      "sources": {
        "s776be8700529": "https://lmstudio.ai/docs/developer/core/server",
        "s6b9f80dc5c59": "https://lmstudio.ai/docs/developer/core/server/serve-on-network",
        "sb756d0785d3d": "https://lmstudio.ai/docs/developer/openai-compat",
        "sb940f6563319": "https://lmstudio.ai/docs/developer/core/authentication",
        "sb7e0fa7490b2": "https://lmstudio.ai/docs/developer/core/server/settings"
      }
    },
    "webui": {
      "name": "text-generation-webui source",
      "basis": "c022565b1257a9c7d9a5128c8b4c03587559cf08",
      "sources": {
        "sb0d40ae366d1": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py",
        "see2c95000c1a": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/server.py#L90-L95",
        "s7b1b7795f4bb": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/api/script.py#L594-L597",
        "s63f4da305bf6": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py#L50",
        "sb5e84cf31785": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/paths.py#L5-L21",
        "s9b1b924c1e6f": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/user_data/CMD_FLAGS.txt",
        "sb88452cb3112": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L24",
        "s45c4e1f82410": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/modules/shared.py#L221-L236",
        "s553a5ba9a675": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L396",
        "sbee956b3df58": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L504",
        "sfc2e359190f8": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L527",
        "s4655a1f1241b": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L208",
        "sc2a4d6823a2b": "https://github.com/oobabooga/textgen/blob/c022565b1257a9c7d9a5128c8b4c03587559cf08/one_click.py#L485-L486"
      }
    },
    "webui-api": {
      "name": "text-generation-webui API source",
      "basis": "619a2b8ee4b7e48541a9be5c07e04cd31b91b44f",
      "sources": {
        "s7534b811a6d8": "https://github.com/oobabooga/textgen/blob/619a2b8ee4b7e48541a9be5c07e04cd31b91b44f/modules/api/script.py",
        "s3847a98d7189": "https://github.com/oobabooga/textgen/blob/619a2b8ee4b7e48541a9be5c07e04cd31b91b44f/modules/api/script.py#L599-L602"
      }
    },
    "webui-docs": {
      "name": "text-generation-webui API documentation",
      "basis": "ceade2eb1ba3f84518076270df2240b6bbb01da0",
      "sources": {
        "s3ed187b2ec4e": "https://github.com/oobabooga/textgen/blob/ceade2eb1ba3f84518076270df2240b6bbb01da0/docs/12%20-%20OpenAI%20API.md"
      }
    },
    "curl": {
      "name": "curl minimum write-out version",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    }
  },
  "claims": {
    "llama-bind": {"text": "llama-server defaults to 127.0.0.1:8080. Guide advice: retain loopback and exclude inherited LLAMA_ARG_* overrides.", "components": ["llama"], "sources": ["llama:s808f8d1c8da9"], "status": "REASONED"},
    "llama-key": {"text": "api-key-file reads one key per line, with # comments. Guide advice: protect the plaintext file and avoid argv/environment secret exposure.", "components": ["llama"], "sources": ["llama:s808f8d1c8da9"], "status": "REASONED"},
    "llama-env": {"text": "Guide advice: clear LLAMA_API_KEY and LLAMA_ARG_API_KEY_FILE; reject a file without a key line and test native refusal/acceptance directly.", "components": ["llama"], "sources": ["llama:s808f8d1c8da9"], "status": "REASONED"},
    "llama-tls": {"text": "Native PEM TLS needs a build with DLLAMA_OPENSSL=ON and ssl-key-file/ssl-cert-file; otherwise use a TLS proxy.", "components": ["llama"], "sources": ["llama:s808f8d1c8da9"], "status": "REASONED"},
    "vllm-key": {"text": "--api-key takes precedence over the VLLM_API_KEY fallback. Guide advice: keep secrets out of launch argv.", "components": ["vllm"], "sources": ["vllm:sa075624a3f26", "vllm:sda68a264a4e9", "vllm:s10a5de2ccb82"], "status": "REASONED"},
    "vllm-file": {"text": "--config=FILE is accepted without loading the key. Guide advice: use protected YAML via two-word --config FILE and clear inherited VLLM_API_KEY.", "components": ["vllm"], "sources": ["vllm:s4bf4f4603731", "vllm:sda68a264a4e9", "vllm:sf025c76cea80", "vllm:s4ad6aec59a93", "vllm:s929e4fe8821a", "vllm:s850ff450894f"], "status": "REASONED"},
    "vllm-process": {"text": "Python spawn transfers API server arguments through a pipe; the opt-in Rust frontend and the auto dry run put api_key in --args-json argv, so clear VLLM_USE_RUST_FRONTEND.", "components": ["vllm"], "sources": ["vllm:s5715be6276be", "vllm:se262f35615d4", "vllm:s20310155c0a0", "vllm:s9ce4ec010fd0", "vllm:s64ced8798112"], "status": "REASONED"},
    "vllm-logs": {"text": "HTTP startup redacts api_key, but gRPC logs the argument set unredacted. Guide advice: protect those logs.", "components": ["vllm"], "sources": ["vllm:s3542d055c521", "vllm:s454e8e781666", "vllm:s2088fcb55ba7"], "status": "REASONED"},
    "vllm-scope": {"text": "API key covers /v1, /v2, /inference and /cohere; /invocations, other listed routes, enabled profiler routes and unprotected plugins remain outside it. RL routes and release_kv_cache_memory exist only with VLLM_SERVER_DEV_MODE=1, also keyless.", "components": ["vllm"], "sources": ["vllm:s5ea500d68718", "vllm:sf50d1693d0c6", "vllm:s44739fae5edd", "vllm:s91b7ed3ec73a"], "status": "REASONED", "verify": [1]},
    "vllm-cors": {"text": "CORS allowed_origins defaults to an empty list at v0.36.0; it was * at v0.30.0. Guide advice: list exact origins and never * with credentials.", "components": ["vllm"], "sources": ["vllm:s2d6d1ba67dee", "vllm:sfb84ab66aea1", "vllm:s83a753b4160c"], "status": "REASONED"},
    "vllm-bind": {"text": "Unset frontend host listens on 0.0.0.0:8000. Guide advice: explicitly select 127.0.0.1.", "components": ["vllm"], "sources": ["vllm:sb4b326e91cd3", "vllm:sd9023c293754", "vllm:s441b446449b0"], "status": "REASONED"},
    "vllm-tls": {"text": "Frontend ssl-keyfile, ssl-certfile and ssl-ca-certs support TLS. Guide advice: a proxy or tunnel remains the recommended boundary.", "components": ["vllm"], "sources": ["vllm:sceb7f5916082"], "status": "REASONED"},
    "vllm-isolation": {"text": "HTTP key/TLS do not protect internal TCPStore, ZMQ or collective channels; the vLLM security guide advises isolating nodes so internal ports reach only trusted hosts, and vLLM treats the Ray cluster as one trust domain. Guide advice: treat Ray as one trust domain.", "components": ["vllm"], "sources": ["vllm:saf4e41044551", "vllm:s3de638c994ef", "vllm:s9425812aaeb6"], "status": "REASONED"},
    "vllm-store": {"text": "TCPStore listens on all interfaces by default; stateless rank-zero binding and other rendezvous paths differ. Guide advice: inventory actual transport sockets.", "components": ["vllm"], "sources": ["vllm:s40870f378137", "vllm:s27160a6d3e04", "vllm:sc1d134f2ac65", "vllm:saf4e41044551", "vllm:s6363480fc3c7", "vllm:sba034150bf7a"], "status": "REASONED"},
    "vllm-master": {"text": "Multi-node multiprocessing uses master-addr and master-port, default 29501; DP adds ports and Ray V2 can bind port zero.", "components": ["vllm"], "sources": ["vllm:sb4960b682e9d", "vllm:sc54f9fa4796c", "vllm:s2db1c703701e"], "status": "REASONED"},
    "vllm-handshake": {"text": "Remote/elastic multiprocessing DP uses startup TCP handshake on data-parallel-address/rpc-port, default 29550; otherwise IPC, with Ray bypassing that constructor.", "components": ["vllm"], "sources": ["vllm:s37fee737f4d6", "vllm:s6363480fc3c7", "vllm:sb4960b682e9d"], "status": "REASONED"},
    "vllm-channels": {"text": "Remote engine request/result and coordinator channels use dynamic TCP, local paths generally IPC with elastic exceptions.", "components": ["vllm"], "sources": ["vllm:s37fee737f4d6", "vllm:s6363480fc3c7", "vllm:sc550d21131cc"], "status": "REASONED"},
    "vllm-queues": {"text": "Worker queues add dynamic TCP only for remote readers, using detected multiprocessing or Ray node addresses; headless removes only the HTTP frontend.", "components": ["vllm"], "sources": ["vllm:s2f142d073206", "vllm:s2d648ecad167", "vllm:s725bdd7d13e0", "vllm:saf3ab4d8c3d3"], "status": "REASONED"},
    "nixl": {"text": "Opt-in NIXL handshake defaults localhost:5600 plus DP index and starts with metadata; its host/port settings are separate.", "components": ["vllm"], "sources": ["vllm:s4ab96dc621bb", "vllm:s16290cacdb8c", "vllm:s083b1ecbf92d"], "status": "REASONED"},
    "mooncake": {"text": "Producer/kv_both bootstrap uses wildcard 8998 at selected ranks; producer workers use node IP/dynamic ports; consumer-only workers omit those listeners.", "components": ["vllm"], "sources": ["vllm:s30f5ddcff8a0", "vllm:s24d660b5340b", "vllm:sa3ed5eafa9e3", "vllm:sb7143bf2f0b1"], "status": "REASONED"},
    "vllm-p2p": {"text": "The P2P KV-offload tier binds a ZeroMQ socket on localhost:5710 plus the data-parallel index by default; v0.36.0 fixes late messages on reused request IDs. Guide advice: admit those ports only from trusted peers.", "components": ["vllm", "vllm-advisories"], "sources": ["vllm:se6454f02a05f", "vllm:sb4b625652c59", "vllm:s6fae35c59052", "vllm:sfae2d7cb67c4", "vllm:sf391e8498995", "vllm-advisories:s3977ca8ad115"], "status": "REASONED"},
    "vllm-grpc": {"text": "Optional gRPC replaces HTTP with unauthenticated plaintext on host/port, default 0.0.0.0:8000; Rust-only grpc-port adds a keyless plaintext gRPC listener on host, which can expose prompt and output tokens when KV cache events are on.", "components": ["vllm"], "sources": ["vllm:s3739ab237e5f", "vllm:sdf9b2b2560ab", "vllm:s3122ffc1cc31", "vllm:sadde9f0826d1", "vllm:sb1eb6ff1304a"], "status": "REASONED"},
    "vllm-supervisor": {"text": "Multi-port external-LB mode adds keyless health supervision after child readiness on host:9256 by default; frontend TLS options apply.", "components": ["vllm"], "sources": ["vllm:sd54aff9d3726", "vllm:s5a9d68a7f900", "vllm:s4f74c519f2df", "vllm:sa3e0276deb31", "vllm:sf4066574c7b0"], "status": "REASONED"},
    "vllm-node-ip": {"text": "Automatic node detection can choose public IP or fall back to wildcard. Guide advice: set per-node VLLM_HOST_IP and serving master/DP addresses deliberately.", "components": ["vllm"], "sources": ["vllm:s8ee807f86135", "vllm:sb33dda1fca3e", "vllm:s20f840cd15da"], "status": "REASONED"},
    "vllm-ports": {"text": "VLLM_PORT starts allocation, not a firewall range; DP fallback variables are not serving-flag substitutes and DP master port also reserves ten ports.", "components": ["vllm"], "sources": ["vllm:sa0eaff74e53a", "vllm:s24daca928d9f", "vllm:s20f840cd15da"], "status": "REASONED"},
    "vllm-single": {"text": "Single-GPU normally uses a file store and local IPC at v0.36.0; Gloo groups still require listener inventory.", "components": ["vllm"], "sources": ["vllm:s8dd20bcfcbc8", "vllm:s0d4918a47864", "vllm:s1ea4a5e8c997"], "status": "REASONED"},
    "tgi-bind": {"text": "Launcher defaults 0.0.0.0:3000 via hostname/port flags or HOSTNAME/PORT. Guide advice: bind privately.", "components": ["tgi"], "sources": ["tgi:s6d442de48f37"], "status": "REASONED"},
    "tgi-image": {"text": "Main image sets PORT=80; Docker's non-IP hostname makes router fall back to wildcard.", "components": ["tgi"], "sources": ["tgi:se7504fa5bd0c", "tgi:sbe4cfd078ceb"], "status": "REASONED"},
    "tgi-lifecycle": {"text": "Guide records maintenance mode and archive on 2026-03-21. Guide advice: retain controls and plan migration.", "components": ["tgi-docs"], "sources": ["tgi-docs:s07efbedb395d"], "status": "REASONED"},
    "tgi-key-argv": {"text": "Launcher passes API_KEY or --api-key to router argv; no launcher input avoids that exposure to local process observers.", "components": ["tgi"], "sources": ["tgi:s3f8623221ee5"], "status": "REASONED"},
    "tgi-auth": {"text": "Bearer middleware protects base inference routes with 401, not health/info/metrics, KServe, v1/models or Vertex prediction. Guide advice: enforce proxy allowlists/auth.", "components": ["tgi-router"], "sources": ["tgi-router:sc46baeb2e20d"], "status": "REASONED"},
    "tgi-tls": {"text": "Launcher has no TLS option. Guide advice: terminate TLS in front.", "components": ["tgi-docs"], "sources": ["tgi-docs:sf21d69ac884f"], "status": "REASONED"},
    "tgi-metrics": {"text": "Separate Prometheus listener defaults 9000 and is unauthenticated. Guide advice: keep it private.", "components": ["tgi-docs", "tgi"], "sources": ["tgi-docs:sf21d69ac884f", "tgi:s3f8623221ee5"], "status": "REASONED"},
    "sglang-bind": {"text": "SGLang defaults 127.0.0.1:30000. Guide advice: retain private host/port.", "components": ["sglang"], "sources": ["sglang:s7d7be96d6bf8"], "status": "REASONED"},
    "sglang-auth": {"text": "api-key protects ordinary endpoints and admin-api-key administrative ones; from v1.0.0 weight updates, LoRA loading and profiling are refused without an admin key. Before it, the API key unlocked weight updates only on a server with no admin key. flush_cache and abort_request take the admin key if set, else the API key. An empty API key leaves ordinary requests open.", "components": ["sglang", "sglang-old", "sglang-last"], "sources": ["sglang:s60cb72a38c76", "sglang:s46c652571b1d", "sglang:s5c6d68984573", "sglang:sfd9f9562ecf1", "sglang-old:s3334b77adb1c", "sglang-old:s074f867c453d", "sglang:sb488945a26f1", "sglang:s0f416ff880f3", "sglang-last:s45df86d35aa4", "sglang-last:s540add8c78f2", "sglang-last:s0bb11a15c469", "sglang-last:s6f8495a305a9"], "status": "REASONED"},
    "sglang-file": {"text": "Protected YAML --config keeps both keys out of kernel argv; SGLANG_ADMIN_API_KEY is an environment input for the admin key from v1.0.0 and is absent from the v0.5.20 registry, and neither registry has one for the API key.", "components": ["sglang", "sglang-old"], "sources": ["sglang:sc04b050c9759", "sglang:s628dbeee4469", "sglang:s2b2156d0c4b8", "sglang:s8b58e0dc8ee7", "sglang:s3afd7ebaebb2", "sglang:sfd9f9562ecf1", "sglang-old:scc4de2d1f4bc"], "status": "REASONED"},
    "sglang-log": {"text": "The INFO startup log of server_args redacts both keys at v1.0.1 and holds them at v0.5.20 and v0.5.23. Guide advice: protect the log of a release before v1.0.0.", "components": ["sglang", "sglang-old", "sglang-last"], "sources": ["sglang:sbea289ab71de", "sglang:sb7ae631722e9", "sglang:s3b9bc855954d", "sglang:sfd9f9562ecf1", "sglang-old:s50e55d90147c", "sglang-old:se29cdc6dade1", "sglang-last:sf18804041ebb", "sglang-last:sc332b6da5a57", "sglang-last:s03af295ee743"], "status": "REASONED"},
    "sglang-info": {"text": "server_info and get_server_info redact both keys and launch_command at v1.0.1, where the API key is enough for them; v0.5.8 through v0.5.23 disclose the keys. Guide advice: upgrade, rotate exposed keys and keep both routes off the proxy allowlist.", "components": ["sglang", "sglang-advisories"], "sources": ["sglang:sf88d61c5e27d", "sglang:s3b07b17d5371", "sglang:s3b9bc855954d", "sglang:sfba837abf3ad", "sglang:sf5195ef4366e", "sglang:s6e2cebd49c37", "sglang-advisories:sf743fd33b018", "sglang:sb488945a26f1", "sglang:s46c652571b1d"], "status": "REASONED"},
    "sglang-fixes": {"text": "Ten advisories on keys, checkpoints and listeners are fixed between v0.5.21 and v1.0.0. A specific network address in --host still exposes the diffusion scheduler socket. Guide advice: in every version, firewall the scheduler, embedding and disaggregation server ports.", "components": ["sglang-advisories"], "sources": ["sglang-advisories:sf743fd33b018", "sglang-advisories:se3f09a1daf49", "sglang-advisories:sd1d116db8ed0", "sglang-advisories:s725f20734846", "sglang-advisories:sbd6c51ce95f1", "sglang-advisories:s4cc0a2a4f730", "sglang-advisories:s0c1d3fbd46c1", "sglang-advisories:see71328844ab", "sglang-advisories:sa35748a12de2", "sglang-advisories:sdc476d814bb3"], "status": "REASONED"},
    "sglang-media": {"text": "v1.0.1 answers 400 to media URLs at private, loopback, link-local or cloud metadata addresses unless allow-private-media-hosts is set or allowed-media-domains names the host; setting the latter refuses other hosts. Guide advice: leave the first off and list only trusted hosts.", "components": ["sglang"], "sources": ["sglang:s3badbff6e03e", "sglang:s05f057ddcc07", "sglang:s09df83200951"], "status": "REASONED"},
    "sglang-servers": {"text": "The diffusion server has no key check before v1.0.1. The encoder server ignores the API key: its data routes are keyless at v1.0.1 and every route is at v0.5.23. Guide advice: run v1.0.1 for diffusion and firewall the encoder port.", "components": ["sglang", "sglang-last", "sglang-advisories"], "sources": ["sglang:s3badbff6e03e", "sglang:sf7f70529ac6f", "sglang:s4b9f631f16ef", "sglang:sb488945a26f1", "sglang-last:s3bb53ee4db7d", "sglang-advisories:sdc476d814bb3", "sglang:sdab04ef2b17d", "sglang:sd7803c5ebc23", "sglang:s79fbc7576d9d", "sglang:s79f9dfb6a9a5", "sglang:s09df83200951"], "status": "REASONED"},
    "sglang-grpc": {"text": "From v0.5.20 startup refuses grpc-port when either key is set, since that listener bypasses the HTTP key check; before v1.0.0 the legacy gRPC modes, on port plus 10000 by default, skip the refusal. At v1.0.1 grpc-mode works only with encoder-only and serves the encoder over plaintext gRPC on --port without a key. Guide advice: on every release, admit only trusted clients to the gRPC port.", "components": ["sglang", "sglang-old", "sglang-advisories"], "sources": ["sglang:s152e84a6ad55", "sglang-advisories:sf743fd33b018", "sglang-old:sd5cb5b82f486", "sglang-old:sbc38aa8d7238", "sglang:sd4e142d0e9c5", "sglang:sce7398caa1b8", "sglang:sb4154c1fdc78", "sglang:sea6075f345fb", "sglang:sbe348e5ce1d7"], "status": "REASONED"},
    "sglang-multiworker": {"text": "Before v1.0.0 a server with tokenizer-worker-num above 1 refuses an API key and ignores the admin key. Guide advice: use one worker, or upgrade.", "components": ["sglang", "sglang-old", "sglang-last"], "sources": ["sglang-old:s5423575176be", "sglang-last:s8eced87dcb81", "sglang-last:sc9f39072a0b6", "sglang:sfd9f9562ecf1"], "status": "REASONED"},
    "sglang-bootstrap": {"text": "The bootstrap server of a language-only process (default port 8997) takes no key on its routes. Guide advice: admit only the deployment's hosts; enough are the encoder hosts and language workers for this port, and the encoder hosts for the embedding ports.", "components": ["sglang", "sglang-old"], "sources": ["sglang-old:s862c415fb875", "sglang:s057a36a17daf", "sglang:sf474d62b4d1a", "sglang:s191760d9a328", "sglang:sec969c6482f1", "sglang:saad4869a1c5a"], "status": "REASONED"},
    "sglang-roles": {"text": "At v1.0.1 a standalone diffusion role binds its work socket on every interface. The disaggregation server binds its scheduler port and the result ports after it on the --host address, and stage sockets take messages without a key. Guide advice: firewall these ports, and admit only deployment hosts.", "components": ["sglang"], "sources": ["sglang:s5a5552afafaa", "sglang:sec514a1d1e26", "sglang:s0c73ff803fd1", "sglang:s2f5196f08a41", "sglang:s81373394b457", "sglang:s55b2ff901173", "sglang:sebe7a7758eb0", "sglang:sd3ed3946581c", "sglang:se67100d10e0f", "sglang:s41f132467352", "sglang:s49b5ab6d7724", "sglang:s252770252b38"], "status": "REASONED"},
    "sglang-websocket": {"text": "Before v1.0.0 the key check skips WebSocket requests, so /v1/realtime answers without a key even when one is set. Guide advice: refuse that route at the proxy, or upgrade.", "components": ["sglang", "sglang-last"], "sources": ["sglang-last:s409d1d1d688f", "sglang-last:sa3faaef18fd1", "sglang:s579617e80ca6", "sglang:sfd9f9562ecf1"], "status": "REASONED"},
    "sglang-store": {"text": "At v1.0.1 every start of a language model or encoder server opens PyTorch's rendezvous store on every interface, whatever --host says, and the store checks no key. Its port is that of dist-init-addr, nccl-port or a free one, normally from 22000 to 29999. Guide advice: block every inbound port that you do not serve on purpose.", "components": ["sglang", "torch"], "sources": ["sglang:s568bc388398d", "sglang:sc7b4f7e80cf6", "sglang:s48f4b344f6fe", "sglang:s0bdf750a2caf", "sglang:sc7a57584b1ca", "sglang:sc6be00756cde", "sglang:se7865e6ee7e5", "sglang:s27dd3c9cedec", "sglang:s50b5f4215f48", "sglang:s58c0009e2cbb", "torch:s9ea1fd57dd84", "torch:s929e3e300103", "torch:s7e6de716da84", "torch:s98e589c79134", "torch:s9ab42a8c65fc", "torch:sdab79c301deb", "sglang:s8b58e0dc8ee7"], "status": "REASONED"},
    "sglang-store-more": {"text": "At v1.0.1 diffusion on several GPUs opens the rendezvous store on master-port, default 30005; the NIXL and elastic Mooncake modes add a second store, default port 29600.", "components": ["sglang", "torch"], "sources": ["sglang:s568bc388398d", "sglang:sc7b4f7e80cf6", "sglang:s48f4b344f6fe", "sglang:s0bdf750a2caf", "sglang:sc7a57584b1ca", "sglang:sc6be00756cde", "sglang:se7865e6ee7e5", "sglang:s27dd3c9cedec", "sglang:s50b5f4215f48", "sglang:s58c0009e2cbb", "torch:s9ea1fd57dd84", "torch:s929e3e300103", "torch:s7e6de716da84", "torch:s98e589c79134", "torch:s9ab42a8c65fc", "torch:sdab79c301deb", "sglang:s8b58e0dc8ee7"], "status": "REASONED"},
    "sglang-ports-conditions": {"text": "At v1.0.1 the diffusion scheduler port 5555 is randomized up to 5655 without strict-ports; backup needs elastic-ep-backend; native gRPC needs the Rust server, whose HTTP API also listens after port; load publishing and a no-address port exchange open too. Guide advice: admit only the deployment's own hosts.", "components": ["sglang"], "sources": ["sglang:s5bbb457fa78a", "sglang:sda3fc86238bd", "sglang:s50fa2a09d9bc", "sglang:s8e0636ebd46e", "sglang:sb0015d1fd62d", "sglang:s3fd09678eb28"], "status": "REASONED"},
    "sglang-supernode": {"text": "At v1.0.1 the Supernode storage backend binds a ZeroMQ publisher at a configured ready_event_endpoint; its TCP peer control requires mutual TLS. Guide advice: admit only the deployment's own hosts.", "components": ["sglang"], "sources": ["sglang:se0cb2ed85423", "sglang:s8dc5eda5ff1e", "sglang:s2e3b343a3959"], "status": "REASONED"},
    "sglang-peers": {"text": "With attn-dp-size above 1, internal sockets listen on dist-init-addr ports plus 1, 2, 5, 6, 13 and free ones. SGLANG_ZMQ_ALLOWED_PEERS narrows only these; empty admits every peer. CVE-2026-93034 (to v0.5.20, no fixed release named) describes code execution in this decoder. Guide advice: keep the firewall.", "components": ["sglang", "sglang-advisories"], "sources": ["sglang:scf038acc84d1", "sglang:sef6f2384737f", "sglang:s236b9ea91880", "sglang:sde33f7bc6083", "sglang:sf7f364768e28", "sglang:sd1dcc58aacad", "sglang:s8b58e0dc8ee7", "sglang-advisories:s76e53e8afa1f"], "status": "REASONED"},
    "sglang-webui": {"text": "SGLang v1.0.1 starts the diffusion web UI on webui-port, default 12312, with no login or address; Gradio 6.34.0 uses GRADIO_SERVER_NAME or 127.0.0.1, and opens a public link on GRADIO_SHARE or a hosted notebook. SGLang does not pin that Gradio version.", "components": ["sglang", "gradio"], "sources": ["sglang:sdaa6767acd8f", "gradio:s5bd52a110403", "gradio:s28be2ca05270", "gradio:s07a2cf741a0d"], "status": "REASONED"},
    "sglang-pd": {"text": "The prefill bootstrap registry (default port 8998) listens on the --host address with no key, or on the API port with the Rust server, and every prefill and decode rank opens a free port on the network address. Guide advice: admit only the deployment's hosts and keep the registry routes off the proxy allowlist.", "components": ["sglang"], "sources": ["sglang:sb950eb1696cd", "sglang:s326d35c1f3fe", "sglang:s002e1587d238", "sglang:se27b788fcfd8", "sglang:saa88a2059847", "sglang:s181c84126d8d", "sglang:sde8e22c56a0a"], "status": "REASONED"},
    "sglang-events": {"text": "With the zmq publisher, kv-events-config publishes prompt token ids without a key on port 5557 plus the data-parallel rank, on every interface by default; replay_endpoint opens a second port. Guide advice: for a local consumer, bind a loopback address.", "components": ["sglang"], "sources": ["sglang:sbb2658ebdaae", "sglang:s05121ea0bfb5", "sglang:s9b7cb2aba1f8", "sglang:s4c85472b0a69"], "status": "REASONED"},
    "sglang-helpers": {"text": "Optional helpers at v1.0.1 listen without a key: the debug dumper, the expert backup (default from port 10000), the mini 3FS metadata server (default port 18000) and the weight transfer registry (default port 6789). Guide advice: the list may not be complete, so block by default.", "components": ["sglang"], "sources": ["sglang:s4f46cbb75833", "sglang:se2918fcc5a85", "sglang:s1835efa94456", "sglang:s032373377f4e", "sglang:s2b6dee7e4f5e", "sglang:sd5b0786b2831", "sglang:s4656807cbaf4", "sglang:s36a099d7acbd", "sglang:s36e932028f59", "sglang:se610eb5bc893", "sglang:s354a39ab61af", "sglang:s80f723f4849e", "sglang:sa0a031a2e700", "sglang:s376aa72a40be", "sglang:sec0644ebe967", "sglang:sad4bce729a68", "sglang:s8b58e0dc8ee7"], "status": "REASONED"},
    "sglang-helpers-more": {"text": "At v1.0.1 these also listen without a key: the broadcast between nodes, the gated launch port, the load feed, the health server of later nodes, the metrics of a diffusion role and the leader link between two hosts.", "components": ["sglang"], "sources": ["sglang:s4f46cbb75833", "sglang:se2918fcc5a85", "sglang:s1835efa94456", "sglang:s032373377f4e", "sglang:s2b6dee7e4f5e", "sglang:sd5b0786b2831", "sglang:s4656807cbaf4", "sglang:s36a099d7acbd", "sglang:s36e932028f59", "sglang:se610eb5bc893", "sglang:s354a39ab61af", "sglang:s80f723f4849e", "sglang:sa0a031a2e700", "sglang:s376aa72a40be", "sglang:sec0644ebe967", "sglang:sad4bce729a68", "sglang:s8b58e0dc8ee7"], "status": "REASONED"},
    "sglang-tls": {"text": "ssl-keyfile/ssl-certfile/ssl-ca-certs provide native TLS; enable-ssl-refresh reloads renewed certificates.", "components": ["sglang-rolling", "sglang"], "sources": ["sglang-rolling:sd4ed6d838a92", "sglang:s5834bff256c9"], "status": "REASONED"},
    "triton-listeners": {"text": "Triton defaults to wildcard HTTP 8000, gRPC 8001 and metrics 8002. Guide advice: bind each privately.", "components": ["triton"], "sources": ["triton:s33bf29bf71da", "triton:s67ab19969241"], "status": "REASONED"},
    "triton-protocols": {"text": "HTTP/gRPC default enabled; the Triton deployment guide advises exposing only required capabilities, so disable unused protocols and metrics. Guide advice: keep gateway authorization.", "components": ["triton", "triton-rolling"], "sources": ["triton-rolling:sf92f4669ae27", "triton:s33bf29bf71da", "triton:sa915d43059a2"], "status": "REASONED"},
    "triton-tls": {"text": "gRPC supports TLS and mutual TLS with certificate/key flags; HTTP requires fronting TLS.", "components": ["triton"], "sources": ["triton:sc8b533580b3b", "triton:s67ab19969241"], "status": "REASONED"},
    "triton-secrets": {"text": "The restricted-API handlers pass getopt_long optarg to ParseRestrictedFeatureOption, which extracts the literal key/value from the argument; these flags put the secret in argv.", "components": ["triton"], "sources": ["triton:s5f927b497e5d", "triton:s705af5df3dd8", "triton:s9b9781d2f4b7", "triton:s187aa891771b", "triton:sa56acd1228f1", "triton:sae12ee4472dc"], "status": "REASONED"},
    "triton-categories": {"text": "All nine compiled categories default unrestricted; restrictions are per category/protocol, and groups must not overlap.", "components": ["triton"], "sources": ["triton:s1b9ce89125bd", "triton:sa9c069223fba"], "status": "REASONED"},
    "triton-health": {"text": "Unrestricted health/metadata/inference, including HTTP generate/generate_stream, need no key; restricting health also affects probes.", "components": ["triton"], "sources": ["triton:s1b9ce89125bd", "triton:s79fae2bcb514", "triton:s2a4cdfc6be30"], "status": "REASONED"},
    "triton-logging": {"text": "Logging API reads settings/file path and changes verbosity/format/levels, but cannot change log_file.", "components": ["triton"], "sources": ["triton:s7f5038fa0fe2"], "status": "REASONED"},
    "triton-trace": {"text": "Trace settings API remains available when tracing is OFF; default triton mode needs a startup file path before enabling tracing, and API cannot change that path.", "components": ["triton"], "sources": ["triton:s2fee6c80ec1d", "triton:s4b469f1c21de", "triton:sce84579a9a6e", "triton:s682fdddf06a8", "triton:sc68b8b9a1b21"], "status": "REASONED"},
    "triton-shm": {"text": "Shared-memory status is readable; registration/use defaults off until allow-client-shm=true, with GPU/platform restrictions.", "components": ["triton"], "sources": ["triton:sb1f8ac2356f6", "triton:s601665063934", "triton:s9fe885785c49"], "status": "REASONED"},
    "triton-repository": {"text": "Repository index is readable; API load/unload require explicit mode, not default none or poll, and can accept config/inline files or unload dependents.", "components": ["triton"], "sources": ["triton:s6f16e1d770dc", "triton:s48cab4cab77d", "triton:sa63a1d3d8242", "triton:s7d85aace8e33"], "status": "REASONED"},
    "triton-reads": {"text": "Model-config and supported statistics reads are independent of model-control mode.", "components": ["triton"], "sources": ["triton:s8501fbc9ecb4"], "status": "REASONED"},
    "triton-denial": {"text": "HTTP expects configured header and returns 403 on failure; gRPC prefixes triton-grpc-protocol- and returns UNAVAILABLE with restriction message.", "components": ["triton"], "sources": ["triton:sa9c069223fba", "triton:s2f7f38a83db9", "triton:s614cd673f20f", "triton:s2a4cdfc6be30"], "status": "REASONED"},
    "triton-cloud": {"text": "Conditional Vertex/SageMaker listeners need separate inventory/isolation; SageMaker invoke bypasses restrictions and Vertex redirect headers can reach unrestricted metrics.", "components": ["triton"], "sources": ["triton:sad0e75f73ba4", "triton:s672bf7fa57b3", "triton:s0c7905e1e132", "triton:s0ce822aef316"], "status": "REASONED"},
    "triton-metrics": {"text": "Metrics 8002 at /metrics or /metrics/ is unauthenticated and outside both restriction flags. Guide advice: isolate or disable it.", "components": ["triton"], "sources": ["triton:sa915d43059a2", "triton:se9f3f1a88325", "triton:s9cd72f11c287"], "status": "REASONED"},
    "lmstudio-bind": {"text": "Desktop server uses localhost:1234; Serve on Local Network or bind 0.0.0.0 widens access.", "components": ["lmstudio"], "sources": ["lmstudio:s776be8700529", "lmstudio:s6b9f80dc5c59", "lmstudio:sb756d0785d3d"], "status": "REASONED"},
    "lmstudio-auth": {"text": "Authentication defaults off; Require Authentication and bearer tokens are documented for 0.4.0+. Guide advice: enable it before remote access.", "components": ["lmstudio"], "sources": ["lmstudio:sb940f6563319"], "status": "REASONED"},
    "lmstudio-tls": {"text": "Server settings list no TLS. Guide advice: use a tailnet or authenticated TLS proxy for remote access.", "components": ["lmstudio"], "sources": ["lmstudio:sb7e0fa7490b2"], "status": "REASONED"},
    "webui-listeners": {"text": "Gradio defaults 127.0.0.1:7860; optional --api defaults 127.0.0.1:5000; both start unauthenticated.", "components": ["webui", "webui-api"], "sources": ["webui:sb0d40ae366d1", "webui-api:s7534b811a6d8"], "status": "REASONED"},
    "webui-bind": {"text": "--listen widens both enabled surfaces; listen-port/api-port move them and listen-host only works with listen.", "components": ["webui", "webui-api"], "sources": ["webui:sb0d40ae366d1", "webui-api:s7534b811a6d8"], "status": "REASONED"},
    "webui-publication": {"text": "--share publishes Gradio UI and --public-api publishes API through a Cloudflare tunnel. Guide advice: treat both as publication.", "components": ["webui-api", "webui"], "sources": ["webui:sb0d40ae366d1", "webui-api:s7534b811a6d8"], "status": "REASONED"},
    "webui-ui-auth": {"text": "gradio-auth-path protects UI only; file entries split on commas/newlines and every colon, so use permitted username and generated hex password.", "components": ["webui"], "sources": ["webui:see2c95000c1a"], "status": "REASONED"},
    "webui-api-auth": {"text": "api-key protects OpenAI routes via bearer and Anthropic messages via x-api-key; admin-key protects administration and defaults to api-key, not vice versa.", "components": ["webui-api", "webui-docs"], "sources": ["webui-api:s7534b811a6d8", "webui-docs:s3ed187b2ec4e"], "status": "REASONED"},
    "webui-key-logs": {"text": "API startup logs api-key and distinct admin-key in plaintext at INFO. Guide advice: protect output and rotate after disclosure.", "components": ["webui-api", "webui"], "sources": ["webui-api:s3847a98d7189", "webui:s7b1b7795f4bb"], "status": "REASONED"},
    "webui-file": {"text": "API keys lack file/environment flags; private external user-data-dir CMD_FLAGS.txt supplies in-process arguments, keeping keys out of kernel argv.", "components": ["webui"], "sources": ["webui:sb0d40ae366d1", "webui:s63f4da305bf6", "webui:sb5e84cf31785", "webui:s45c4e1f82410"], "status": "REASONED"},
    "webui-checkout": {"text": "Checkout CMD_FLAGS.txt is tracked; git diff/stash and one-click autostash/reset can expose or discard keys. Guide advice: use a new private directory outside checkout.", "components": ["webui"], "sources": ["webui:s9b1b924c1e6f", "webui:sb88452cb3112", "webui:s553a5ba9a675", "webui:sbee956b3df58", "webui:sfc2e359190f8"], "status": "REASONED"},
    "webui-launcher": {"text": "One-click unquoted argument joining and shell=True can split paths or execute shell syntax. Guide advice: run server.py directly.", "components": ["webui"], "sources": ["webui:sb88452cb3112", "webui:s4655a1f1241b", "webui:sc2a4d6823a2b"], "status": "REASONED"},
    "webui-api-only": {"text": "--api --nowebui removes UI; ssl-keyfile/ssl-certfile provide both surfaces TLS. Guide advice: proxy TLS/auth is the recommended pattern.", "components": ["webui", "webui-docs"], "sources": ["webui:sb0d40ae366d1", "webui-docs:s3ed187b2ec4e"], "status": "REASONED"},
    "webui-host": {"text": "Loopback API rejects Host other than localhost/127.0.0.1 with 400 unless listen/public-api is set; proxy must rewrite Host.", "components": ["webui-api"], "sources": ["webui-api:s7534b811a6d8"], "status": "REASONED"},
    "verify-listeners": {"text": "Guide advice: inspect all backend listeners, namespaces and publications. ss alone proves no external isolation.", "components": ["llama", "vllm", "tgi", "triton", "sglang"], "sources": ["llama:s808f8d1c8da9", "vllm:sb4b326e91cd3", "tgi:s6d442de48f37", "triton:s33bf29bf71da", "sglang:s7d7be96d6bf8"], "status": "REASONED", "verify": [1]},
    "verify-proxy-auth": {"text": "Proxy model-list probes expect no-key 401 and keyed 200/list; only the backend listener's own 401 shows its key is enforced, and TGI model listing does not establish native key enforcement.", "components": ["tgi-router", "curl"], "sources": ["tgi-router:sc46baeb2e20d", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-invocations": {"text": "Unknown-model 404 or proxy-intercepted errors cannot establish vLLM route denial. Guide advice: use valid JSON/served model and upstream evidence.", "components": ["vllm"], "sources": ["vllm:s5ea500d68718", "vllm:sf50d1693d0c6"], "status": "REASONED", "verify": [1]},
    "verify-webui": {"text": "No-key API model-list 200 is exposure; 401 is inconclusive until confirmed at the API listener, as a proxy's 401 looks the same; TLS/transport errors or invalid Host are inconclusive and proxy rejection proves only proxy policy.", "components": ["webui-api", "curl"], "sources": ["webui-api:s7534b811a6d8", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [2]},
    "verify-triton": {"text": "Direct HTTP logging should change from 200/settings to 403/restriction; other errors prove neither this control nor other categories/protocols.", "components": ["triton", "curl"], "sources": ["triton:s7f5038fa0fe2", "triton:s2a4cdfc6be30", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [3]},
    "verify-cluster": {"text": "Guide advice: inventory startup/dynamic sockets; trusted peers connect to cross-node endpoints while outsiders fail with firewall evidence; local-only endpoints need local positive controls.", "components": ["vllm"], "sources": ["vllm:saf4e41044551", "vllm:s37fee737f4d6", "vllm:s6363480fc3c7"], "status": "REASONED", "verify": [4]},
    "verify-transport": {"text": "TCP probe establishes only reachability; stale ports, wrong address or stopped service are inconclusive, and RDMA/non-TCP need separate tests.", "components": ["vllm"], "sources": ["vllm:saf4e41044551", "vllm:s3de638c994ef"], "status": "REASONED", "verify": [4]},
    "vllm-parser-run": {"text": "Isolated parser harness with stubbed logger/minimal serve parser loaded --config FILE but not --config=FILE; no vLLM server was run.", "components": ["vllm-a"], "sources": ["vllm-a:safb9d5e38921"], "status": "DEMONSTRATED", "evidence": "The pinned parser class was also run on its own, outside vLLM, with vLLM's logger stubbed and a minimal `serve` parser in place of vLLM's own: with `--config FILE` it turned the generated file's `api-key` line into a one-element key list, and with `--config=FILE` it left the key unset."},
    "webui-parser-run": {"text": "Imported shared.py parsed keys and a later flag from a private path containing a space while kernel cmdline held neither; no server was run.", "components": ["webui"], "sources": ["webui:s63f4da305bf6"], "status": "DEMONSTRATED", "evidence": "The pinned `modules/shared.py`, imported with `--user-data-dir` pointing at a directory the block had written (a path containing a space, with a `--listen-port` line added after the key lines), parsed both keys and that flag from `CMD_FLAGS.txt` while the process's `/proc/self/cmdline` held neither"},
    "argv-test": {"text": "Recorded procps-ng 4.0.4 stub-process checks distinguish named secret flags from file flags; JSON, abbreviations, hidden/scrubbed argv remain misses.", "components": ["llama", "vllm-a", "sglang-old", "tgi", "webui", "triton"], "sources": ["llama:s808f8d1c8da9", "vllm-a:s7b472d8bd2d0", "sglang-old:sbf57dc2f54d2", "tgi:s3f8623221ee5", "webui:sb0d40ae366d1", "triton:s5f927b497e5d"], "status": "DEMONSTRATED", "evidence": "`--api-key DUMMY_NOT_A_SECRET`, `--admin-key DUMMY_NOT_A_SECRET`, `--admin-api-key=DUMMY_NOT_A_SECRET`, `--gradio-auth u:DUMMY_NOT_A_SECRET`, `--http-restricted-api=model-repository:admin-key=DUMMY_NOT_A_SECRET`, `--grpc-restricted-protocol=model-repository:admin-key=DUMMY_NOT_A_SECRET` and an empty `--api-key=` each counted `1`"}
  }
}
````
<!-- version-basis:end -->
