# Python web apps: TLS and authentication

Flask, FastAPI and Django are Python web frameworks, served by Uvicorn or Gunicorn. This guide helps your AI assistant deploy them securely, including loopback behind a TLS proxy or a managed platform's required listener, Django's HTTPS settings, authentication, and `http.server` only as a last resort, for curated files over SSH.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/python.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Django documentation 6.1, Python http.server documentation 3.14.4, Python http.server source v3.15.2, Python standard library documentation 3.14, CPython ssl source and documentation v3.15.2, CPython secrets documentation and source v3.15.2, and CPython build files v3.15.3, plus 9 more recorded bases; 4 further sources are pinned to a commit and 7 carry no recorded version. Metadata reviewed 2026-11-06; documentation checked September 2026. The guide records 30 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Covers Flask, FastAPI/Uvicorn, Gunicorn, and Django. This guide's preferred production layout: bind the app server to `127.0.0.1` and terminate TLS in a reverse proxy ([caddy.md](caddy.md), [nginx.md](nginx.md)) or behind [cloudflare.md](cloudflare.md). For managed HTTP ingress, bind the listener required by your deployment; TLS termination depends on the platform and configuration described below ([paas.md](paas.md)). The app servers can also terminate TLS themselves, shown below. Certificates: [free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md).

## 1. TLS per server

Flask's built-in server (development only; it is not a production server, TLS or not):

```python
app.run(host="127.0.0.1", port=8443, ssl_context=("cert.pem", "key.pem"))
# ssl_context="adhoc" generates a throwaway self-signed cert; requires the cryptography package
```

The snippet assumes a Flask `app` created as in the example on [PyPI's Flask 3.1.3 entry](https://pypi.org/pypi/Flask/3.1.3/json): `from flask import Flask`, then `app = Flask(__name__)`; the package name is `Flask` and the import name `flask`. Install Flask with `pip install Flask`, per the [Flask 3.1.3 installation page](https://github.com/pallets/flask/blob/3.1.3/docs/installation.rst). The `"adhoc"` option's cryptography package installs with `pip install cryptography`, the line in [PyPI's cryptography 50.0.2 entry](https://pypi.org/pypi/cryptography/50.0.2/json).

Gunicorn (Flask/Django/WSGI in production):

```bash
gunicorn --bind 0.0.0.0:8443 \
  --certfile /etc/ssl/certs/server.crt \
  --keyfile  /etc/ssl/private/server.key \
  app:app
```

Install Gunicorn with `pip install gunicorn`, the install line in the [Gunicorn 27.0.1 README](https://github.com/benoitc/gunicorn/blob/27.0.1/README.md); release 27.0.1 is in [PyPI's gunicorn 27.0.1 entry](https://pypi.org/pypi/gunicorn/27.0.1/json).

Uvicorn (FastAPI/ASGI):

```bash
uvicorn main:app --host 0.0.0.0 --port 8443 \
  --ssl-certfile /etc/ssl/certs/server.crt \
  --ssl-keyfile  /etc/ssl/private/server.key
```

Install Uvicorn with `pip install uvicorn`, the install line in the [Uvicorn 0.55.0 documentation index](https://github.com/encode/uvicorn/blob/0.55.0/docs/index.md); release 0.55.0 is in [PyPI's uvicorn 0.55.0 entry](https://pypi.org/pypi/uvicorn/0.55.0/json). The snippet's `main:app` names the ASGI application to run in the `"<module>:<attribute>"` format of the [Uvicorn 0.55.0 settings page](https://github.com/encode/uvicorn/blob/0.55.0/docs/settings.md), so it expects an `app` attribute in a `main` module; the documentation index's example defines `app` in `main.py` and runs `uvicorn main:app`.

This guide's advice: Bind to `0.0.0.0` only when either (a) the process itself terminates TLS with authentication in place, or (b) a platform terminates TLS at its ingress and reaches your app over a private or container network. Otherwise, on a host you expose directly, keep `127.0.0.1` and terminate TLS in a reverse proxy.

This guide's advice for managed platforms: do not add extra listeners; bind only the listener required by your deployment. The documented HTTP ingress mappings are:

- Render web services must bind `0.0.0.0`. Render recommends the `PORT` environment variable (at the time of writing, default port 10000, configurable), can usually detect another bound port, and requires the public HTTP server to use `PORT` when multiple ports are bound ([web services](https://render.com/docs/web-services)).
- Heroku assigns each web process its port through `PORT` ([runtime principles](https://devcenter.heroku.com/articles/runtime-principles)), and Heroku's Node.js deployment page says the web process must bind to that port or the dyno does not start ([deploying Node.js](https://devcenter.heroku.com/articles/deploying-nodejs)). Fir Private Spaces networking uses IPv6 by default; Heroku warns that IPv4-only assumptions do not bind properly and recommends an IPv6 or dual-stack listener, typically `::` ([generations](https://devcenter.heroku.com/articles/generations)). Heroku's HTTP routing page lists IPv6 as unsupported in the Cedar generation without naming a listener address ([HTTP routing](https://devcenter.heroku.com/articles/http-routing)). This guide's assessment: none of the Heroku pages checked (runtime principles, HTTP routing, generations, dynos, Procfile, Gunicorn deployment, Node.js deployment, the Python and Node.js getting-started tutorials and Node.js best practices, all listed in Sources) states a listener address for Cedar. This guide's assessment of those pages: apart from the Fir recommendation above, the addresses they show are local-development URLs and sample log output. That absence is not evidence that Heroku accepts any listener address.
- Fly Proxy HTTP services must be reachable over IPv4: use `0.0.0.0` and match the configured `internal_port` to the app listener ([service binding](https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L33-L42)). IPv4-mapped IPv6 wildcard behaviour depends on the VM and runtime ([wildcard qualification](https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L92-L92)).
- Railway domains route to a detected or selected internal target port ([target ports](https://docs.railway.com/networking/domains/working-with-domains#target-ports)). Railway says web servers should bind `0.0.0.0` and listen on the automatically injected `PORT` ([listener and port](https://docs.railway.com/networking/troubleshooting/application-failed-to-respond#application-not-listening-on-the-correct-host-or-port)). Its edge proxy (tcp-proxy) terminates TLS; traffic is then forwarded over Railway's internal network to the deployment ([request flow](https://docs.railway.com/networking/edge-networking#request-flow)).

Render's load balancer terminates inbound HTTPS and forwards HTTP to the web service ([web services](https://render.com/docs/web-services)). Heroku's HTTP routing page describes a load balancer offering SSL termination and routers forwarding HTTP to web dynos; it notes that both Private Spaces generations have different routers, so this is not a complete account of Private Spaces routing ([HTTP routing](https://devcenter.heroku.com/articles/http-routing)). Fly Proxy's `tls` handler terminates TLS and forwards plaintext ([TLS handler](https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L174-L176)); without handlers it passes TCP through, allowing the app to terminate TLS itself ([TCP passthrough](https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L93-L97)). This guide's advice: plain HTTP is acceptable only behind protected ingress that terminates TLS; application authentication is still required ([paas.md](paas.md)).

## 2. Django settings for HTTPS

```python
DEBUG = False                            # never True in production: debug pages leak source excerpts, local variables and settings
ALLOWED_HOSTS = ["app.example.com"]      # your public host names only; '*' matches any Host and leaves validating it to you
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # only behind a proxy that STRIPS the client's value and sets its own
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600               # start small; raise to 31536000 (1 year) after HTTPS is confirmed working
SECURE_HSTS_INCLUDE_SUBDOMAINS = False   # True ONLY after every subdomain also serves valid HTTPS; the commitment is irreversible for SECURE_HSTS_SECONDS
```

Install Django with `python -m pip install Django`, the install line in the [Django 6.1.3 installation guide](https://github.com/django/django/blob/6.1.3/docs/topics/install.txt); release 6.1.3 is in [PyPI's Django 6.1.3 entry](https://pypi.org/pypi/Django/6.1.3/json).

Django 6.1's deployment checklist says you must never enable debug in production, because debug pages leak excerpts of your source code, local variables and settings; `DEBUG` defaults to `False`, so set it explicitly in production settings in case development settings turned it on. `ALLOWED_HOSTS` (default: an empty list) lists the host names the site may serve, as a guard against HTTP Host header attacks; a value of `'*'` matches anything and leaves validating the Host header to you, and code that reads the Host header from `request.META` directly bypasses this check. With `DEBUG = False`, an empty `ALLOWED_HOSTS` makes Django return every request as "Bad Request (400)".

`SECURE_PROXY_SSL_HEADER` must be set only when a proxy you control, or a managed platform that reliably guarantees this, strips any client-supplied `X-Forwarded-Proto` from every request and sets it itself from the real connection scheme; otherwise a client can spoof it and make Django treat plain HTTP as HTTPS. Leave it unset if you are not behind such a proxy, and confirm the app is reachable only through that proxy, not directly. Run `python manage.py check --deploy` and fix what it reports.

## 3. Authentication

Follow [authentication.md](authentication.md). Framework specifics:

- Keep Django's built-in password hashing; do not replace it with custom code (this guide's advice).
- If your Flask or FastAPI application implements its own password accounts, provide its account storage and hash passwords with `argon2-cffi` or `bcrypt` (this guide's advice; follow the algorithm and legacy-bcrypt constraints in [authentication.md](authentication.md)):

```python
from argon2 import PasswordHasher
ph = PasswordHasher()
hash_ = ph.hash(password)
ph.verify(hash_, password)   # raises on mismatch
```

Install it with `python -Im pip install argon2-cffi`, the line on the [25.1.0 installation page](https://argon2-cffi.readthedocs.io/en/25.1.0/installation.html); the package installs as `argon2-cffi` but imports as `argon2`, as `from argon2 import PasswordHasher` on [PyPI's argon2-cffi 25.1.0 entry](https://pypi.org/pypi/argon2-cffi/25.1.0/json) shows.

The [argon2-cffi 25.1.0 example](https://github.com/hynek/argon2-cffi/blob/25.1.0/README.md#L11-L28) documents these `PasswordHasher`, `hash` and `verify` calls and a `VerifyMismatchError` on mismatch. The [pinned bcrypt example](https://github.com/pyca/bcrypt/blob/2b4ba9ac84df972e8e81311d09559af8dc82ef33/README.rst#L62-L76) documents `hashpw(password, gensalt())` and `checkpw(password, hashed)`; these API examples do not establish framework user-store capabilities.

- Generate tokens and secrets with the standard library, and load them from the environment (this guide's advice):

```python
import secrets
token = secrets.token_urlsafe(32)
```

In [CPython v3.15.2](https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L89-L101), `token_urlsafe(nbytes=None)` returns URL-safe Base64 text from `nbytes` random bytes; the argument counts input bytes, not output characters. The explicit `32` above is this guide's example choice, not a size suitable for every secret. If the argument is omitted or `None`, it uses `DEFAULT_ENTROPY`, [32 bytes at this pin](https://github.com/python/cpython/blob/v3.15.2/Lib/secrets.py#L31-L45); the [documented default can change](https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L123-L128), including in maintenance releases.

- FastAPI's `fastapi.security` classes (`HTTPBearer`, `APIKeyHeader`, `OAuth2AuthorizationCodeBearer`, and so on) extract the credential from the request and declare the OpenAPI security scheme. The `OpenIdConnect` helper is documented as a stub that does not implement the scheme or use the discovery URL. The checks those classes perform vary by helper (an API-key helper checks only that a value is present; the HTTP and OAuth2 bearer helpers may also check the scheme), but none of those classes authenticate the credential (no signature, issuer, audience, or expiry check). Use them to extract the token, then validate it (signature, issuer, audience, expiry) with an OIDC library such as Authlib, and authorize per [oidc-integration.md](oidc-integration.md).
- Rate-limit login routes (this guide's advice; for example with a proxy-level limit or a library such as slowapi for Starlette/FastAPI ASGI apps' HTTP endpoints; endpoints using slowapi's `limit` decorator must take an explicit `request` argument, and slowapi does not support WebSocket endpoints).
- MFA: add TOTP with [pyotp](https://github.com/pyauth/pyotp) plus the [qrcode](https://pypi.org/project/qrcode/) package for enrolment QR codes; [django-otp](https://pypi.org/project/django-otp/) integrates this into Django. Requirements and options in [mfa.md](mfa.md).

## 4. Client-side TLS discipline

Never ship `verify=False` (requests/httpx) or `ssl._create_unverified_context` (this guide's advice). For an internal CA, point the client at it instead (this guide's advice):

```bash
export REQUESTS_CA_BUNDLE=/path/ca.crt   # requests
export SSL_CERT_FILE=/path/ca.crt        # HTTPX with verify=True and trust_env=True; OpenSSL default CA file for ssl when its default verify paths apply (see caveat below)
```

HTTPX 0.28.1's SSL guide says `SSL_CERT_FILE` and `SSL_CERT_DIR` are not automatically used and shows an explicit context; its code path contradicts that: its sync and async transports pass `verify` and `trust_env` to `create_ssl_context`, which reads `SSL_CERT_FILE` when both are true. Its environment guide says environment variables are used by default but does not list `SSL_CERT_FILE`. This guide's advice: use the export above for that HTTPX code path; pass an explicit CA context for other configurations. With no CA specified and verification enabled, CPython's `ssl.create_default_context()` tries to load default CAs (CPython notes this may fail silently). `ssl.get_default_verify_paths()` reports OpenSSL's default verify paths and environment-variable names.

At CPython v3.15.2, [`SSLContext.load_default_certs()`](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L542-L548) calls `set_default_verify_paths()`, whose [`_ssl.c` implementation](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L5169-L5188) calls OpenSSL's `SSL_CTX_set_default_verify_paths()`. [`get_default_verify_paths()` in `_ssl.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6432-L6474) gets the file and directory environment-variable names from OpenSSL's `X509_get_default_cert_file_env()` and `X509_get_default_cert_dir_env()`; [`ssl.py`](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L390-L405) returns those names and the resolved paths. [OpenSSL openssl-4.1.1](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L51) documents that `SSL_CTX_set_default_verify_paths()` honours both `SSL_CERT_FILE` and `SSL_CERT_DIR` for its default CA file and directory, subject to its environment rules: [these variables are security-sensitive for CA loading](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L289-L298), and [security-sensitive environment variables are not consulted for set-user-ID or set-group-ID executables](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L9-L13).

On Windows builds, where `sys.platform` is `"win32"`, [`ssl.py` imports `enum_certificates`](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L257-L258) and the same [`load_default_certs()`](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L542-L548) first loads certificates from the [`CA` and `ROOT` system stores](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L439-L439) before the default-path call; on other platforms it makes that call alone. [`_load_windows_store_certs()`](https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L529-L540) loads each `x509_asn` certificate whose trust is `True` or includes the requested purpose's OID, and catches an `SSLError` for a certificate that fails to load and a `PermissionError` while enumerating the store, issuing a warning for each. In `_ssl.c`, [`ssl_collect_certificates()`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6667-L6714) collects the named store, read-only, from whichever of the local-machine, local-machine enterprise, local-machine group-policy, current-user, current-user group-policy, services and users system store locations it can open and add. [`enum_certificates`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6716-L6814) returns each certificate with its encoding and a trust value that is `True` when [neither an enhanced key usage property nor an extension is found](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6612-L6665), and otherwise a set of OIDs. This guide's reading: the Windows store loading does not depend on `SSL_CERT_FILE` or `SSL_CERT_DIR`, and neither `ssl.py` nor `_ssl.c` at v3.15.2 has macOS-specific store code, so in these files a macOS build makes only the default-path call into OpenSSL. At v3.15.2, [the clinic header defines the `enum_certificates` and `enum_crls` method-table macros](https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L3227-L3400) only when `_MSC_VER` is defined, and defines both as empty otherwise. `_ssl.c` compiles [both functions and their Windows store helpers](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6584-L6903) only under `_MSC_VER`, so without it [the module method table](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6913-L6914) lists neither function. This guide's assessment: because `ssl.py` imports both names whenever `sys.platform` is `"win32"`, a `win32` build compiled without `_MSC_VER` is expected to fail at that import rather than make the default-path call alone; whether such a build exists, and what it does, needs a run. `_ssl.c` includes [`_ssl/debughelpers.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L456-L456), and [`_ssl/misc.c` and `_ssl/cert.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L1900-L1901). At v3.15.2 it also includes [`_ssl/distrusted_spki.h`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3408-L3408), which [defines the `_distrusted_spki` list](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L23-L73) as 8 SHA-256 digests under the comment "Compromised eMudhra intermediates", each commented with one eMudhra CA name, such as `CN=EM OV TLS CA - G3B,O=eMudhra BV,C=NL`. This guide did not check that each digest is the key of the CA its comment names. At v3.15.2, `_ssl.c` [passes a verify callback to `SSL_CTX_set_verify()`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3492-L3492), and [that callback](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3441-L3466), which its comment says is called once per certificate, checks each certificate in the chain. When OpenSSL's own check of a certificate passed and [the SHA-256 of its SubjectPublicKeyInfo](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3410-L3439) is on that list, the callback sets `X509_V_ERR_CERT_REJECTED` and returns 0, so verification of that certificate fails. This guide's reading: the check does not depend on where the CAs came from, so it applies whichever CA source was loaded, the default paths, the Windows stores or `load_verify_locations`; loading a CA lets OpenSSL build a chain to it, but does not by itself mean a certificate in that chain is accepted. This guide's reading: [`cert.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/cert.c#L1-L252), [`misc.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/misc.c#L1-L34) and [`debughelpers.c`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/debughelpers.c#L1-L249) hold no CA-loading, default-path or system-store code. By the same reading, the [clinic header](https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L1-L3401) supplies wrappers for the CA-loading, default-path and system-store methods and functions `load_verify_locations`, `set_default_verify_paths`, `get_default_verify_paths`, `enum_certificates` and `enum_crls`. They delegate to the implementations in `_ssl.c` (the header's lines 1980, 2249, 3089, 3300 and 3381).

At v3.15.2, [`_set_verify_mode()`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3468-L3494) passes the distrusted-key callback whatever the mode, and `_ssl.c` calls it when it creates [a client or server context](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3610-L3623), from [the `verify_mode` setter](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4081-L4095), and from [the `check_hostname` setter](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4475-L4492) when it turns on hostname checking for a context whose mode is `CERT_NONE`. This guide's reading: the check covers a server verifying client certificates as well as a client verifying a server. A server socket that allows TLS 1.3 post-handshake authentication [passes its current verify callback back](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L998-L1016) when it adds `SSL_VERIFY_POST_HANDSHAKE`, under the comment "Keep ctx verify callback (distrusted SPKI check)". This guide's reading: neither `_ssl.c` nor the header offers an `ssl` setting, environment variable or build condition that shows, removes or extends the list or the callback; the rest of the CPython tree was not searched. What `verify_mode = CERT_NONE` does to this check is not established by these files: `_set_verify_mode()` passes that mode to OpenSSL as `SSL_VERIFY_NONE`, and [`ssl.rst`](https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L498-L507) says that under `CERT_NONE` validation errors do not abort a client socket's handshake and a server does not request a client certificate. [The header's comment](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L1-L17) calls the list a last line of defence, says the list is meant to block keys only while a platform root store's removal of trust is still propagating, and says to block another key by adding its digest to the list. This guide's inference, not run: when the check refuses a certificate, the verifying side sees `ssl.SSLCertVerificationError`, because `_ssl.c` [chooses that class](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L758-L768) when OpenSSL reports a failed certificate verification, [takes `verify_code` and `verify_message`](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L549-L585) from OpenSSL's verify result, here `X509_V_ERR_CERT_REJECTED`, and [sets them on the exception](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L651-L658). What the peer whose certificate was refused sees is not established.

This guide's inference: that CPython default-path call uses those OpenSSL overrides when linked to a library with the cited behaviour, subject to the executable exclusions above. This guide's assessment: a CPython build may link a different OpenSSL release from `openssl-4.1.1`; these lines do not establish which release a given build links, which CAs OpenSSL's default paths or the Windows stores hold on a given host, or whether a deployed configuration takes this path and loads its intended CAs. At v3.15.2, the Windows build script [`PCbuild/get_externals.bat`](https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L57-L57) names `openssl-3.5.9` as its OpenSSL source library and [`openssl-bin-3.5.9`](https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L82-L82) as its OpenSSL binaries. The macOS installer build script [`Mac/BuildScript/build-installer.py`](https://github.com/python/cpython/blob/v3.15.2/Mac/BuildScript/build-installer.py#L249-L252) names `OpenSSL 3.5.9`, with a tarball URL from the `openssl-3.5.9` release. At v3.15.3 the same files name OpenSSL 3.5.10: [Windows source](https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L57-L57), [Windows binaries](https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L82-L82) and [macOS installer](https://github.com/python/cpython/blob/v3.15.3/Mac/BuildScript/build-installer.py#L249-L252). This guide's OpenSSL citations above are at `openssl-4.1.1`, a different release from the OpenSSL 3.5.9 and 3.5.10 that these build files name. At `openssl-3.5.9`, [`SSL_CTX_load_verify_locations`](https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L49) documents the same `SSL_CERT_DIR` and `SSL_CERT_FILE` overrides of the default CA directory and file as the cited `openssl-4.1.1` lines. The two releases' `openssl-env` pages differ: [the 3.5.9 page](https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L9-L12) says the environment is "usually not consulted" when the executable is set-user-ID or set-group-ID. Its [`SSL_CERT_DIR` and `SSL_CERT_FILE` entry](https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L168-L173) does not call either variable security-sensitive. This guide's assessment: only that documentation was read, not OpenSSL 3.5.9's code, so whether 3.5.9 consults `SSL_CERT_FILE` and `SSL_CERT_DIR` for set-user-ID or set-group-ID executables is not established. Which OpenSSL release a given installed, distribution or source build links still needs observation, for example of `ssl.OPENSSL_VERSION` on that installation.

For post-quantum TLS, hybrid key exchange is recommended, not required (see `post-quantum.md`). This guide's inference: Python `ssl` contexts that keep the default TLS group configuration inherit the linked OpenSSL's default groups. In `openssl-4.1.1`, [`TLS_DEFAULT_GROUP_LIST`](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L210-L215) marks hybrid `X25519MLKEM768` in the first tuple and `X25519` in the second for default key shares when available. The [`*` prefix requests a key share and `?` allows unknown groups to be skipped](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L1267-L1274). [`ssl_load_groups()`](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L389-L395) installs the list. Python 3.15 added [`SSLContext.set_groups(groups, /)`](https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1759-L1770), which takes one positional-only string in OpenSSL's group-list format and sets the groups allowed for key agreement on sockets created with the context. [Its `_ssl.c` implementation](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3845-L3861) passes that string to `SSL_CTX_set1_groups_list()`, returns `None` on success and raises `ssl.SSLError` if OpenSSL rejects it. This guide's advice: leave the default groups in place, or include an available hybrid group such as `X25519MLKEM768` in any list you set; a pure ML-KEM group is an approved option, not a defect. [`SSLContext.get_groups(*, include_aliases=False)`](https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1701-L1718) returns the names of the groups implemented for key agreement within the context's minimum and maximum TLS versions, by default only the preferred IANA names, and also their aliases when `include_aliases=True`. [Its `_ssl.c` implementation](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3863-L3924) raises `NotImplementedError` on builds against OpenSSL before 3.5. This guide's reading: that list is the implemented set, not the list `set_groups()` configured or its key-share order. [`SSLSocket.group()`](https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1321-L1326) takes no arguments and returns the name of the group used for key agreement on the connection, or `None` if no connection has been established. [Its `_ssl.c` implementation](https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L2225-L2252) also returns `None` when there is no session or OpenSSL gives no group name from `SSL_get0_group_name()`, and raises `NotImplementedError` on builds against OpenSSL before 3.2. Check `ssl.OPENSSL_VERSION` and the security advisories for that exact release; section 6 prints the group one connection negotiated.

## 5. Do not quick-share files with `http.server`

`python -m http.server` is a common quick-share suggestion, and it is the wrong one on any reachable host. By default it binds every interface (as of Python 3.15.2), and it serves the current directory: source, `.env`, private keys, and database dumps are all downloadable by anyone who can reach the port. It also follows symbolic links, so a link in that directory hands out files from outside it, and the Python docs mark the module as not suitable for production. If you have no alternative, bind loopback and serve a directory that holds only what you mean to share:

```bash
cd /path/to/a/directory/with/nothing/private || exit
python -m http.server -b 127.0.0.1 8000
```

Reach it through an SSH tunnel, including one that runs over your tailnet, never a public bind.

## 6. Verify (REASONED: TLS, authentication and listener expectations follow the Sources below and linked deployment guidance; no deployment run or outcome is recorded in this guide. This metadata-only review has no deployed Python application, proxy or managed ingress to test. The block needs bash: in a shell without bash's shopt, such as dash, it refuses with status 2 before probing. At the end it exits 2 when ss is not installed only if no other part found something or was inconclusive, because a finding and an inconclusive result both outrank that refusal.)

```bash
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST' 'REPLACE_WITH_PROTECTED_PATH'   # the deployment's public host name, no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then a real protected path without its leading slash: replace inside the quotes, keeping them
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
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the protected path, value 2, a path that its own case checks for a leading slash, white space and control characters and that goes only into the probe URL's path, after the literal / that follows the host name, never in a host name
  case "$2" in
    ""|*REPLACE_WITH_*|/*|*[[:space:][:cntrl:]]*) echo "substitute a protected path, without its leading slash, inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" 0                      # the 3rd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused to run), which outranks 0
  curl -q -g -sSI --noproxy '*' "https://$1/" ||     # public HTTPS endpoint: must succeed without -k; if not, investigate the cert, chain, hostname, or your client trust store, never -k
    { echo "curl exit $?: the HTTPS request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
  # An unauthenticated request to a real protected path must be REJECTED and a valid credential ACCEPTED. --noproxy
  # disables YOUR client proxy, not a reverse proxy in front of the app, so if the app sits behind an auth proxy this
  # pair cannot tell whether the app or the proxy enforced it: confirm the layer by probing the app directly or in its logs.
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' -o /dev/null -w '%{http_code}\n' "https://$1/$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
  printf '%s\n' "$5"                      # no credentials: expect 401/403
  case "$4:$5" in
    0:401|0:403) ;;
    0:2??) echo "FINDING: the protected path answered $5 with no credentials"; set -- "$1" "$2" 1 ;;
    0:*) echo "HTTP $5 without credentials is neither the 401/403 pass nor a 2xx finding; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    *) echo "curl exit $4: the request without credentials failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' -H @cred.txt -o /dev/null -w '%{http_code}\n' "https://$1/$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
  printf '%s\n' "$5"                      # valid credential from a file (cred.txt holds a full header line, e.g. "Authorization: Bearer ..."): expect 2xx
  case "$4:$5" in
    0:2??) ;;
    0:*) echo "HTTP $5 with the credential is not the expected 2xx, so the positive control failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    *) echo "curl exit $4: the request with the credential failed (is cred.txt in this directory?); inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
  esac
  if command -v ss >/dev/null; then
    ss -tlnp ||   # every listener: loopback for a same-host reverse proxy, or the platform's required address and port from section 1 on managed ingress
      { echo "ss -tlnp failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
  else
    echo "ss is not installed here; not listing sockets"
    case "$3" in 0) set -- "$1" "$2" 2 ;; esac
  fi
  echo "block exit $3; the HTTPS headers and the listener list above are not classified, so judge them yourself: read every listener against section 1"
  exit "$3"
)
```

- REASONED: Django `DEBUG` and `ALLOWED_HOSTS` checks for section 2, from Django 6.1's settings, system-check and `django-admin` references cited below; no Django project is available here, so no run is recorded. In the project's directory, with the production settings module loaded, run `python manage.py shell --no-imports -c "from django.conf import settings; print(repr(settings.DEBUG), '*' in settings.ALLOWED_HOSTS, len(settings.ALLOWED_HOSTS))"`, which prints three values and no host names or secrets. `--no-imports` turns off the automatic imports the cited page documents for `shell`, so they add nothing to the output, and `repr` prints a string value such as `'False'` with its quotes, which is not the fixed state. The fixed state is exactly `False False` followed by a number of 1 or more. A first value of `True` is the exposed state for `DEBUG`. A second value of `True` means `'*'` is listed, which leaves Host validation to you and is the exposed state by this guide's advice. A count of `0` is the exposed state for `ALLOWED_HOSTS`. A traceback, an import error, no output or any other output is inconclusive, never a pass. Then run `python manage.py check --deploy`: output naming `security.W018` ("You should not have DEBUG set to True in deployment.") or `security.W020` ("ALLOWED_HOSTS must not be empty in deployment.") is the exposed state. Its silence on both is not a pass by itself, because a run that fails to load the settings names neither warning, and W020, by its wording, covers only an empty list, not `'*'`; read it only alongside the `shell` line above, and only when it ran to completion without an error. Both commands read the settings they load, so they do not show that the deployed process uses the same settings module.

REASONED: the negotiated key-exchange group for section 4, from CPython v3.15.2's `SSLSocket.group()` cited above; no deployment is available here, so no run is recorded. Use a client running Python 3.15 or later built against OpenSSL 3.2 or later. Replace `REPLACE_WITH_YOUR_HOST` with your public host name and run `python3 -I -c "import socket, ssl, sys; h = sys.argv[1]; s = ssl.create_default_context().wrap_socket(socket.create_connection((h, 443), timeout=10), server_hostname=h); print(ssl.OPENSSL_VERSION, s.version(), s.group()); s.close()" REPLACE_WITH_YOUR_HOST`. Like [the documented client example](https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L81-L93), it wraps a connection to port 443 from `ssl.create_default_context()` with `server_hostname`, so it opens one verified TLS connection, and it prints the client's OpenSSL release, the TLS version and the negotiated group. A hybrid group such as `X25519MLKEM768` meets this guide's recommendation. A pure ML-KEM group such as `MLKEM1024` is not a failure, because hybrid key exchange is recommended, not required, and pure ML-KEM is an approved option, not a defect. A classical group such as `X25519` or `secp256r1` is the exposed state for this connection, as in `post-quantum.md`, when `ssl.OPENSSL_VERSION` names OpenSSL 3.5 or later; from an older client it is inconclusive, because OpenSSL before 3.5 has no ML-KEM (see `post-quantum.md`). `None`, an unrecognized group name, an `AttributeError` (Python before 3.15), a `NotImplementedError` (OpenSSL before 3.2), a certificate error, a timeout, any other error or no output is inconclusive, never a pass. The group depends on this client's OpenSSL and on the server, so it does not show what other clients negotiate.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

In January 2027 only the CPython v3.15.3 build files below were read for this guide. The other items keep their earlier dates.

- Python `http.server` (binds all interfaces by default, serves the current directory, follows symlinks, not for production) (Python 3.14.4): https://docs.python.org/3/library/http.server.html
- Gunicorn documentation (settings reference: bind, certfile, keyfile, ca_certs): https://gunicorn.org/reference/settings/
- Gunicorn README, `pip install gunicorn` (27.0.1, checked November 2026): https://github.com/benoitc/gunicorn/blob/27.0.1/README.md
- PyPI entry for gunicorn (27.0.1, checked November 2026): https://pypi.org/pypi/gunicorn/27.0.1/json
- Uvicorn settings reference: https://github.com/Kludex/uvicorn/blob/5ac6265a01ff6dcadb0e4250152c3deaf8a168a9/docs/settings.md
- Uvicorn documentation index, `pip install uvicorn` and an `app` in `main.py` run as `uvicorn main:app` (0.55.0, checked November 2026): https://github.com/encode/uvicorn/blob/0.55.0/docs/index.md
- Uvicorn settings, the application to run in the `"<module>:<attribute>"` format (0.55.0, checked November 2026): https://github.com/encode/uvicorn/blob/0.55.0/docs/settings.md
- PyPI entry for uvicorn (0.55.0, checked November 2026): https://pypi.org/pypi/uvicorn/0.55.0/json
- Django deployment checklist: https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/
- Django `DEBUG` setting, default `False`, never deploy with it on (6.1, checked November 2026): https://docs.djangoproject.com/en/6.1/ref/settings/#debug
- Django `ALLOWED_HOSTS` setting, Host header validation and empty default (6.1, checked November 2026): https://docs.djangoproject.com/en/6.1/ref/settings/#allowed-hosts
- Django system checks run by `check --deploy`, including `security.W018` and `security.W020` (6.1, checked November 2026): https://docs.djangoproject.com/en/6.1/ref/checks/#security
- Django `django-admin` `check --deploy` and `shell --command` (6.1, checked November 2026): https://docs.djangoproject.com/en/6.1/ref/django-admin/#cmdoption-check-deploy
- Django installation, `python -m pip install Django` (6.1.3, checked November 2026): https://github.com/django/django/blob/6.1.3/docs/topics/install.txt
- PyPI entry for Django (6.1.3, checked November 2026): https://pypi.org/pypi/Django/6.1.3/json
- argon2-cffi: https://argon2-cffi.readthedocs.io/en/stable/
- argon2-cffi PasswordHasher, hash and verify mismatch example (25.1.0, checked October 2026): https://github.com/hynek/argon2-cffi/blob/25.1.0/README.md#L11-L28
- argon2-cffi installation, install name `argon2-cffi` (25.1.0, checked November 2026): https://argon2-cffi.readthedocs.io/en/25.1.0/installation.html
- PyPI entry for argon2-cffi, import line `from argon2 import PasswordHasher` (25.1.0, checked November 2026): https://pypi.org/pypi/argon2-cffi/25.1.0/json
- Python bcrypt hashpw, gensalt and checkpw example (commit 2b4ba9ac84df972e8e81311d09559af8dc82ef33, checked October 2026): https://github.com/pyca/bcrypt/blob/2b4ba9ac84df972e8e81311d09559af8dc82ef33/README.rst#L62-L76
- Werkzeug serving (`ssl_context="adhoc"` requires cryptography): https://werkzeug.palletsprojects.com/en/stable/serving/
- PyPI entry for Flask, with the `from flask import Flask` example (3.1.3, checked November 2026): https://pypi.org/pypi/Flask/3.1.3/json
- Flask installation, `pip install Flask` (3.1.3, checked November 2026): https://github.com/pallets/flask/blob/3.1.3/docs/installation.rst
- PyPI entry for cryptography, with `pip install cryptography` (50.0.2, checked November 2026): https://pypi.org/pypi/cryptography/50.0.2/json
- FastAPI security reference: https://fastapi.tiangolo.com/reference/security/ ; `OpenIdConnect` source (stub warning): https://github.com/fastapi/fastapi/blob/31bbb380748ccead62fc0f42dbf4273f11dadccf/fastapi/security/open_id_connect_url.py
- `http.server` binds with `bind=None` and `AI_PASSIVE`, the wildcard address (pinned tag v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/http/server.py#L1027-L1042
- `python -m http.server`'s `-b/--bind` has no default value, and its help says "default: all interfaces" (pinned tag v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/http/server.py#L1089-L1091
- Python 3.14 secrets.token_urlsafe (series documentation, checked October 2026): https://docs.python.org/3.14/library/secrets.html
- CPython token_urlsafe input bytes and Base64 output (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L89-L101
- CPython secrets default entropy and token_bytes fallback (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/secrets.py#L31-L45
- CPython secrets default may change in maintenance releases (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L123-L128
- Python 3.14 os.getenv environment loading (series documentation, checked October 2026): https://docs.python.org/3.14/library/os.html#os.getenv
- PyOTP one-time passwords and MFA (v2.9.0, checked October 2026): https://github.com/pyauth/pyotp/blob/v2.9.0/README.rst#L4-L5
- qrcode enrolment image generation (v8.2, checked October 2026): https://github.com/lincolnloop/python-qrcode/blob/v8.2/README.rst#L41-L44
- django-otp Django authentication integration (1.6.1, checked October 2026): https://pypi.org/project/django-otp/1.6.1/
- Requests REQUESTS_CA_BUNDLE trust roots (v2.32.3, checked October 2026): https://github.com/psf/requests/blob/v2.32.3/docs/user/advanced.rst#L238-L239
- slowapi Starlette/FastAPI scope (v0.1.10, checked October 2026): https://github.com/laurentS/slowapi/blob/v0.1.10/README.md#L1-L3
- slowapi limit decorator, endpoint request argument and WebSocket limitation (v0.1.10, checked October 2026): https://github.com/laurentS/slowapi/blob/v0.1.10/README.md#L24-L50
- HTTPX environment-variable default and trust_env (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/docs/environment_variables.md#L3-L7
- HTTPX environment guide variable list, which omits SSL_CERT_FILE (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/docs/environment_variables.md#L9-L53
- HTTPX SSL guide, verify=False example (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/docs/advanced/ssl.md#L12-L17
- HTTPX SSL guide, conflicting SSL_CERT_FILE statement (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/docs/advanced/ssl.md#L72-L86
- HTTPX SSL context selection with verify=True and trust_env=True (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/httpx/_config.py#L23-L40
- HTTPX sync transport passes verify and trust_env to create_ssl_context (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/default.py#L133-L154
- HTTPX async transport passes verify and trust_env to create_ssl_context (0.28.1, checked October 2026): https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/default.py#L278-L298
- CPython ssl get_default_verify_paths (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L390-L405
- CPython ssl load_default_certs (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L542-L548
- CPython ssl Windows-only import of enum_certificates and enum_crls (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L257-L258
- CPython ssl Windows CA and ROOT store names (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L439-L439
- CPython ssl _load_windows_store_certs purpose filter and warnings (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L529-L540
- CPython ssl create_default_context conditional default-CA load (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L730-L736
- CPython ssl _create_unverified_context (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L744-L754
- CPython ssl documentation for default verify paths and OpenSSL environment keys (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L436-L448
- CPython ssl documentation for default CAs and silent failure (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1720-L1727
- CPython ssl set_default_verify_paths calls OpenSSL SSL_CTX_set_default_verify_paths (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L5169-L5188
- CPython ssl default CA paths and environment-variable names from OpenSSL (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6432-L6474
- CPython ssl Windows enhanced key usage trust value (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6612-L6665
- CPython ssl Windows system store locations collected read-only (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6667-L6714
- CPython ssl enum_certificates returns certificate, encoding and trust (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6716-L6814
- CPython ssl clinic enum_certificates and enum_crls method-table macros, defined only under _MSC_VER and empty otherwise (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L3227-L3400
- CPython ssl clinic header wrappers, including those for the CA-loading, default-path and system-store methods and functions, which delegate to the _ssl.c implementations (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L1-L3401
- CPython ssl Windows store helpers, enum_certificates and enum_crls compiled only under _MSC_VER (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6584-L6903
- CPython ssl module method table entries for enum_certificates and enum_crls (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6913-L6914
- CPython ssl include of _ssl/debughelpers.c (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L456-L456
- CPython ssl includes of _ssl/misc.c and _ssl/cert.c (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L1900-L1901
- CPython ssl include of _ssl/distrusted_spki.h (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3408-L3408
- CPython ssl _distrusted_spki list of 8 SHA-256 digests commented as compromised eMudhra intermediates (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L23-L73
- CPython ssl distrusted_spki.h comment: last line of defence, and how to block another key (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L1-L17
- CPython ssl SHA-256 of a certificate's SubjectPublicKeyInfo compared with the _distrusted_spki list (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3410-L3439
- CPython ssl verify callback rejecting a listed key with X509_V_ERR_CERT_REJECTED (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3441-L3466
- CPython ssl verify callback passed to SSL_CTX_set_verify (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3492-L3492
- CPython ssl _set_verify_mode passes the verify callback for every verify mode (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3468-L3494
- CPython ssl new client and server contexts call _set_verify_mode (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3610-L3623
- CPython ssl verify_mode setter calls _set_verify_mode (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4081-L4095
- CPython ssl check_hostname setter calls _set_verify_mode with CERT_REQUIRED when it turns on hostname checking for a CERT_NONE context (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4475-L4492
- CPython ssl documentation for CERT_NONE: validation errors do not abort a client socket's handshake, and a server does not request a client certificate (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L498-L507
- CPython ssl server post-handshake authentication passes the current verify callback back to SSL_set_verify (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L998-L1016
- CPython ssl SSLCertVerificationError chosen for an OpenSSL certificate verify failure (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L758-L768
- CPython ssl verify_code and verify_message taken from OpenSSL's verify result (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L549-L585
- CPython ssl verify_code and verify_message set on SSLCertVerificationError (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L651-L658
- CPython ssl _ssl/cert.c certificate objects, with no CA-loading, default-path or system-store code (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/cert.c#L1-L252
- CPython ssl _ssl/misc.c memory BIO conversion, with no CA-loading, default-path or system-store code (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/misc.c#L1-L34
- CPython ssl _ssl/debughelpers.c message and keylog callbacks, with no CA-loading, default-path or system-store code (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/debughelpers.c#L1-L249
- CPython Windows build OpenSSL source library openssl-3.5.9 in get_externals.bat (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L57-L57
- CPython Windows build OpenSSL binaries openssl-bin-3.5.9 in get_externals.bat (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L82-L82
- CPython macOS installer build OpenSSL 3.5.9 and its tarball URL (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Mac/BuildScript/build-installer.py#L249-L252
- CPython Windows build OpenSSL source library openssl-3.5.10 in get_externals.bat (v3.15.3, checked January 2027): https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L57-L57
- CPython Windows build OpenSSL binaries openssl-bin-3.5.10 in get_externals.bat (v3.15.3, checked January 2027): https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L82-L82
- CPython macOS installer build OpenSSL 3.5.10 and its tarball URL (v3.15.3, checked January 2027): https://github.com/python/cpython/blob/v3.15.3/Mac/BuildScript/build-installer.py#L249-L252
- CPython ssl SSLContext.set_groups documentation, a string in OpenSSL's group-list format (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1759-L1770
- CPython ssl set_groups passes the string to SSL_CTX_set1_groups_list (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3845-L3861
- CPython ssl SSLContext.get_groups documentation, groups implemented for key agreement (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1701-L1718
- CPython ssl get_groups uses SSL_CTX_get0_implemented_groups and needs OpenSSL 3.5 (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3863-L3924
- CPython ssl SSLSocket.group documentation, the key agreement group or None (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1321-L1326
- CPython ssl SSLSocket.group reads SSL_get0_group_name and needs OpenSSL 3.2 (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L2225-L2252
- CPython ssl documentation client socket example with the default context, a connection to port 443 and server_hostname (v3.15.2, checked December 2026): https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L81-L93
- OpenSSL default CA file and directory environment overrides (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L51
- OpenSSL security-sensitive environment variables excluded for set-user-ID or set-group-ID executables (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L9-L13
- OpenSSL SSL_CERT_FILE and SSL_CERT_DIR security-sensitive classification, with the openssl-rehash exception for SSL_CERT_DIR (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L289-L298
- OpenSSL TLS_DEFAULT_GROUP_LIST built-in default groups and key-share markers, including X25519MLKEM768 and X25519 (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L210-L215
- OpenSSL group-list key-share and unknown-group prefix characters (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L1267-L1274
- OpenSSL ssl_load_groups applying TLS_DEFAULT_GROUP_LIST to SSL_CTX via SSL_CTX_set1_groups_list (openssl-4.1.1, checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L389-L395
- OpenSSL default CA file and directory environment overrides (openssl-3.5.9, checked November 2026): https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L49
- OpenSSL environment usually not consulted for set-user-ID or set-group-ID executables (openssl-3.5.9, checked November 2026): https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L9-L12
- OpenSSL SSL_CERT_DIR and SSL_CERT_FILE entry, with no security-sensitive designation (openssl-3.5.9, checked November 2026): https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L168-L173
- Requests verify=False disables certificate verification (v2.32.3, checked October 2026): https://github.com/psf/requests/blob/v2.32.3/docs/user/advanced.rst#L241-L243
- Render web-service listener and TLS termination (checked October 2026): https://render.com/docs/web-services
- Heroku HTTP routing, including IPv6 unsupported in the Cedar generation (checked October 2026): https://devcenter.heroku.com/articles/http-routing
- Heroku web-process port assignment (checked October 2026): https://devcenter.heroku.com/articles/runtime-principles
- Heroku Node.js deployment, web process must bind to PORT or the dyno does not start (checked October 2026): https://devcenter.heroku.com/articles/deploying-nodejs
- Heroku dynos, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/dynos
- Heroku Procfile, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/procfile
- Heroku Gunicorn deployment, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/python-gunicorn
- Heroku Getting Started with Python, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/getting-started-with-python
- Heroku Getting Started with Node.js, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/getting-started-with-nodejs
- Heroku Node.js best practices, one of the pages behind this guide's Cedar listener assessment (checked October 2026): https://devcenter.heroku.com/articles/node-best-practices
- Heroku Fir Private Spaces networking and listener recommendation (checked October 2026): https://devcenter.heroku.com/articles/generations. The article states: "Fir utilizes IPv6 as the default and recommended connection protocol for networking within Heroku Private Spaces." It warns: "If you designed your application, its dependencies, or connected services within a space assuming only IPv4 connectivity, they don’t bind properly on Fir." It recommends: "Ensure IPv6 compatibility by correctly binding to an IPv6 listener or the dual-stack address listener in your app’s language (typically ::) to leverage Fir’s networking configuration." This guide's assessment: these sentences concern networking within Heroku Private Spaces; they do not establish Cedar's listener address or a deployed application's listener configuration.
- Fly TCP passthrough (checked October 2026; commit 2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9): https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L93-L97
- Fly TLS termination (checked October 2026; commit 2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9): https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L174-L176
- Fly public service binding (checked October 2026; commit 2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9): https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L33-L42
- Fly IPv4 and IPv6 wildcard qualification (checked October 2026; commit 2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9): https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L92-L92
- Railway target ports (checked December 2026): https://docs.railway.com/networking/domains/working-with-domains#target-ports
- Railway web-server listener and injected port (checked December 2026): https://docs.railway.com/networking/troubleshooting/application-failed-to-respond#application-not-listening-on-the-correct-host-or-port
- Railway edge-proxy TLS termination and internal forwarding (checked December 2026): https://docs.railway.com/networking/edge-networking#request-flow


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- django: Django documentation (6.1)
- python: Python http.server documentation (3.14.4)
- python-pin: Python http.server source (v3.15.2)
- stdlib-docs: Python standard library documentation (3.14)
- cpython-ssl: CPython ssl source and documentation (v3.15.2)
- cpython-secrets: CPython secrets documentation and source (v3.15.2)
- cpython-build: CPython build files (v3.15.3)
- gunicorn: Gunicorn documentation (unknown)
- uvicorn: Uvicorn source (5ac6265a01ff6dcadb0e4250152c3deaf8a168a9)
- fastapi: FastAPI documentation (unknown)
- oidc-stub: FastAPI OpenIdConnect source (31bbb380748ccead62fc0f42dbf4273f11dadccf)
- bcrypt-api: Python bcrypt API example (2b4ba9ac84df972e8e81311d09559af8dc82ef33)
- werkzeug: Werkzeug documentation (unknown)
- argon: argon2-cffi documentation (unknown)
- pyotp: PyOTP (v2.9.0)
- qrcode: qrcode (v8.2)
- django-otp: django-otp (1.6.1)
- requests: Requests (v2.32.3)
- slowapi: slowapi source (v0.1.10)
- httpx: HTTPX source and documentation (0.28.1)
- openssl: OpenSSL source and documentation (openssl-4.1.1)
- openssl-359: OpenSSL documentation (openssl-3.5.9)
- argon-api: argon2-cffi API example (25.1.0)
- render: Render documentation (unknown)
- heroku: Heroku documentation (unknown)
- fly-pinned: Fly.io pinned documentation (2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9)
- railway: Railway documentation (unknown)

Claims (full source mapping in the JSON block below):

- bind (REASONED; gunicorn, uvicorn, render, heroku, fly-pinned, railway): Guide advice: loopback behind same-host TLS proxies, no extra managed listeners, wildcard only for authenticated TLS ingress, direct or private; app auth required. Railway: 0.0.0.0 on injected PORT, edge TLS; Fly w/o handlers: TCP passthrough; Heroku web processes must bind PORT, IPv6/dual-stack advised for Fir Private Spaces; checked pages state no Cedar address (guide's view, not proof any address works).
- flask-tls (REASONED; werkzeug): Flask development server binds 127.0.0.1:8443 with cert/key ssl_context; adhoc requires cryptography and remains development-only.
- gunicorn-tls (REASONED; gunicorn): Gunicorn binds 0.0.0.0:8443 with --certfile and --keyfile for direct TLS.
- uvicorn-tls (REASONED; uvicorn): Uvicorn binds 0.0.0.0:8443 with --ssl-certfile and --ssl-keyfile for direct TLS.
- django-redirect (REASONED; django): Set SECURE_SSL_REDIRECT=True.
- django-proxy (REASONED; django): Guide advice: set SECURE_PROXY_SSL_HEADER only behind a trusted proxy that strips and replaces X-Forwarded-Proto; prevent direct bypass.
- django-cookies (REASONED; django): Set SESSION_COOKIE_SECURE and CSRF_COOKIE_SECURE true.
- django-hsts (REASONED; django): Guide advice: begin HSTS at 3600 seconds and include-subdomains false; raise duration and scope only after valid HTTPS is confirmed.
- deploy-check (REASONED; django): The Django deployment checklist says to run manage.py check --deploy. Guide advice: fix its findings.
- django-debug (REASONED; django): Set DEBUG = False in production; Django 6.1 says never to deploy with DEBUG on, as debug pages leak source excerpts, local variables and settings. check --deploy reports security.W018 when DEBUG is True.
- django-hosts (REASONED; django): Set ALLOWED_HOSTS to the site's host names; it guards against HTTP Host header attacks, a wildcard leaves Host validation to you, and with DEBUG False an empty list returns 400 for every request. check --deploy reports security.W020 when it is empty.
- verify-django-settings (REASONED; django): Guide advice: manage.py shell -c printing DEBUG, whether a wildcard is in ALLOWED_HOSTS and its length must print False False and 1 or more; anything else, including errors or no output, is not a pass. check --deploy naming W018 or W020 is exposed, but its silence alone is not a pass.
- password (REASONED; django, argon, argon-api, bcrypt-api): Keep Django's built-in hashing; do not replace it with custom code (guide advice). For Flask/FastAPI apps implementing local password accounts, this guide advises account storage and argon2-cffi or bcrypt under authentication.md's constraints; argon2-cffi 25.1.0's PasswordHasher.verify raises VerifyMismatchError on mismatch, and these APIs do not establish framework user-store capabilities.
- secrets (REASONED; django, stdlib-docs, cpython-secrets): Generate secrets.token_urlsafe(32) and load secrets from the environment (guide advice); 32 counts random input bytes and is this guide's example choice, not a universal size. CPython v3.15.2 uses DEFAULT_ENTROPY (32 bytes) when omitted or None, but that default may change, including in maintenance releases.
- credential-extraction (REASONED; fastapi): FastAPI security helpers extract credentials and declare schemes; presence/scheme checks do not verify signature, issuer, audience or expiry.
- oidc (REASONED; fastapi, oidc-stub): OpenIdConnect is a stub and does not use its discovery URL; validate extracted tokens with an OIDC library and authorize separately.
- login-limit (REASONED; fastapi, slowapi): Rate-limiting login routes and a proxy-level limit are this guide's advice. slowapi v0.1.10 documents limits for Starlette/FastAPI HTTP endpoints; endpoints using its limit decorator must take an explicit request argument, and WebSocket endpoints are not supported.
- mfa (REASONED; django, pyotp, qrcode, django-otp): Use pyotp and qrcode, django-otp for Django, or linked MFA guidance.
- client-validation (REASONED; python, requests, httpx, cpython-ssl): Never ship requests/httpx verify=False or ssl._create_unverified_context; HTTPX documents verify=False and CPython defines _create_unverified_context. The prohibition is this guide's advice.
- client-ca (REASONED; cpython-ssl, openssl, openssl-359): ssl gives OpenSSL default paths/env vars; verifying create_default_context w/o CA tries defaults (may fail silently), after _MSC_VER win32 CA/ROOT stores; ssl.py, _ssl.c, clinic header, 3 read _ssl/ includes lack macOS store code. 3.15.2: 8 listed eMudhra CA keys fail cert verification, any CA source. SSL_CERT_FILE/DIR use inferred per cited OpenSSL; linked OpenSSL, stores, deployment unverified.
- build-openssl (REASONED; cpython-build): The Windows build script and the macOS installer script of CPython name OpenSSL 3.5.10 at v3.15.3, and 3.5.9 at v3.15.2. Which release an installed Python links still needs a look at ssl.OPENSSL_VERSION.
- client-ca-httpx (REASONED; httpx): HTTPX 0.28.1's transport passes verify and trust_env to create_ssl_context, which reads SSL_CERT_FILE when verify=True and trust_env=True; its SSL guide contradicts that source. Its environment guide says environment variables are used by default but does not list SSL_CERT_FILE.
- client-ca-advice (REASONED; requests, httpx, cpython-ssl, openssl, openssl-359): REQUESTS_CA_BUNDLE selects a requests CA. openssl-4.1.1 honours SSL_CERT_FILE/SSL_CERT_DIR for its default CA file/directory except in set-user-ID/set-group-ID executables (openssl-3.5.9 docs: whole environment usually not consulted). This guide's advice: use the exports for requests, the stated HTTPX path and CPython's qualified default-path call, or an explicit context for other configurations.
- post-quantum-tls (REASONED; openssl, cpython-ssl): Guide advice: hybrid key exchange is recommended, not required; check ssl.OPENSSL_VERSION and its advisories. Inferred: ssl contexts with default groups inherit the linked OpenSSL's; openssl-4.1.1 TLS_DEFAULT_GROUP_LIST marks X25519MLKEM768 and X25519 for default key shares when available (ssl_load_groups). Python 3.15 added SSLContext.set_groups, SSLContext.get_groups and SSLSocket.group.
- verify-tls-group (REASONED; cpython-ssl): Guide advice: on Python 3.15 or later built against OpenSSL 3.2 or later, print SSLSocket.group() for one verified connection. Hybrid meets the recommendation; pure ML-KEM is approved; classical is exposed from OpenSSL 3.5 or later, else inconclusive. A missing or unrecognized group or an error is inconclusive.
- http-server-bind (REASONED; python-pin): As of Python 3.15.2, http.server binds every interface by default; explicitly bind 127.0.0.1:8000.
- http-server-files (REASONED; python): http.server serves the current directory and follows symlinks outside it; it is unsuitable for production. Share only a non-private directory through an SSH tunnel.
- verify-tls (REASONED; gunicorn, uvicorn): Public HTTPS must succeed without -k; certificate, chain, hostname and trust failures need investigation.
- verify-auth (REASONED; django, fastapi): A real protected route denies no credentials with 401/403 and accepts valid file-supplied credentials with 2xx; logs or direct probing distinguish app from proxy enforcement.
- verify-bind (REASONED; gunicorn, uvicorn): Guide advice: inspect every listener for loopback behind a same-host proxy or the required managed-ingress address and port.

````json
{
  "schema": 1,
  "checked": "2026-11-06",
  "documentation_checked": "2026-09",
  "body_sha256": "93ebcb635ba0c0acc1917fca038b9ae828037749833dc01af19de8ba510684f8",
  "components": {
    "django": {
      "name": "Django documentation",
      "basis": "6.1",
      "sources": {
        "s7289e1c111ae": "https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/",
        "sdad568b908d4": "https://docs.djangoproject.com/en/6.1/ref/settings/#debug",
        "sb6ca09be0c98": "https://docs.djangoproject.com/en/6.1/ref/settings/#allowed-hosts",
        "s2f10535d1755": "https://docs.djangoproject.com/en/6.1/ref/checks/#security",
        "s70ca478a857d": "https://docs.djangoproject.com/en/6.1/ref/django-admin/#cmdoption-check-deploy"
      }
    },
    "python": {
      "name": "Python http.server documentation",
      "basis": "3.14.4",
      "sources": {
        "s8fae94406709": "https://docs.python.org/3/library/http.server.html"
      }
    },
    "python-pin": {
      "name": "Python http.server source",
      "basis": "v3.15.2",
      "sources": {
        "sf8151eeb64a7": "https://github.com/python/cpython/blob/v3.15.2/Lib/http/server.py#L1027-L1042",
        "see862f587453": "https://github.com/python/cpython/blob/v3.15.2/Lib/http/server.py#L1089-L1091"
      }
    },
    "stdlib-docs": {
      "name": "Python standard library documentation",
      "basis": "3.14",
      "sources": {
        "s971d128efc65": "https://docs.python.org/3.14/library/secrets.html",
        "sdad376a711c3": "https://docs.python.org/3.14/library/os.html#os.getenv"
      }
    },
    "cpython-ssl": {
      "name": "CPython ssl source and documentation",
      "basis": "v3.15.2",
      "sources": {
        "s5f1b7e99d569": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L390-L405",
        "sfcfcd327ad57": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L542-L548",
        "s7eb7a583e8b8": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L730-L736",
        "s76ea500827f3": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L744-L754",
        "s26b3c0228ffd": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L436-L448",
        "sed768294c137": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1720-L1727",
        "sfad275a876b1": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L5169-L5188",
        "s8236fd0d5888": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6432-L6474",
        "sc812f9f87acf": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L257-L258",
        "s8034e58f7048": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L439-L439",
        "s29635b424db1": "https://github.com/python/cpython/blob/v3.15.2/Lib/ssl.py#L529-L540",
        "s83fa77d68593": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6612-L6665",
        "s3e5704815fbe": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6667-L6714",
        "se9aec283d15c": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6716-L6814",
        "s1980227f5e4a": "https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L3227-L3400",
        "s161f7e2af3d1": "https://github.com/python/cpython/blob/v3.15.2/Modules/clinic/_ssl.c.h#L1-L3401",
        "s3235914f35e6": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6584-L6903",
        "sa3c267cc37c5": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L6913-L6914",
        "s041eccabcd09": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L456-L456",
        "s07ccf76a6951": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L1900-L1901",
        "scf598ffdaded": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3408-L3408",
        "s51470f0fda7d": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3410-L3439",
        "s33f1ab56f63f": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3441-L3466",
        "sc17e153e537b": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3492-L3492",
        "sf6ca2dbda9cc": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L23-L73",
        "sb47595238996": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/distrusted_spki.h#L1-L17",
        "s51d8bac7feb7": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3468-L3494",
        "s5a5a97ee2eda": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3610-L3623",
        "s37f2044b5f18": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4081-L4095",
        "s17ea2799acb4": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L4475-L4492",
        "sbf688387ade6": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L498-L507",
        "s49772da431ce": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L998-L1016",
        "s9a0f544ad4b0": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L758-L768",
        "s53e4e4b32618": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L549-L585",
        "s6a0838f24304": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L651-L658",
        "sad3d9c212826": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/cert.c#L1-L252",
        "sd1ed766c1e59": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/misc.c#L1-L34",
        "s4949661e3376": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl/debughelpers.c#L1-L249",
        "sa16a660a0b23": "https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L57-L57",
        "s8037de871f69": "https://github.com/python/cpython/blob/v3.15.2/PCbuild/get_externals.bat#L82-L82",
        "s4e2092f89921": "https://github.com/python/cpython/blob/v3.15.2/Mac/BuildScript/build-installer.py#L249-L252",
        "sf5e9d7262f93": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1759-L1770",
        "s9a34e0f29e96": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3845-L3861",
        "sa7d43cc9b86c": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1701-L1718",
        "s47405532ae5f": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L3863-L3924",
        "sba1f75505158": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L1321-L1326",
        "s53a071c8a71d": "https://github.com/python/cpython/blob/v3.15.2/Modules/_ssl.c#L2225-L2252",
        "s56d83395d859": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/ssl.rst#L81-L93"
      }
    },
    "cpython-secrets": {
      "name": "CPython secrets documentation and source",
      "basis": "v3.15.2",
      "sources": {
        "s1fa804043cd0": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L89-L101",
        "s7bf27e5535c1": "https://github.com/python/cpython/blob/v3.15.2/Lib/secrets.py#L31-L45",
        "s176664415c8b": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/secrets.rst#L123-L128"
      }
    },
    "cpython-build": {
      "name": "CPython build files",
      "basis": "v3.15.3",
      "sources": {
        "se4ea90b493ac": "https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L57-L57",
        "sbb2b78e123db": "https://github.com/python/cpython/blob/v3.15.3/PCbuild/get_externals.bat#L82-L82",
        "s10d4302a98bf": "https://github.com/python/cpython/blob/v3.15.3/Mac/BuildScript/build-installer.py#L249-L252"
      }
    },
    "gunicorn": {
      "name": "Gunicorn documentation",
      "basis": "unknown",
      "sources": {
        "s72daf362300c": "https://gunicorn.org/reference/settings/"
      }
    },
    "uvicorn": {
      "name": "Uvicorn source",
      "basis": "5ac6265a01ff6dcadb0e4250152c3deaf8a168a9",
      "sources": {
        "s02429a4a09d9": "https://github.com/Kludex/uvicorn/blob/5ac6265a01ff6dcadb0e4250152c3deaf8a168a9/docs/settings.md"
      }
    },
    "fastapi": {
      "name": "FastAPI documentation",
      "basis": "unknown",
      "sources": {
        "s077aff608a5c": "https://fastapi.tiangolo.com/reference/security/"
      }
    },
    "oidc-stub": {
      "name": "FastAPI OpenIdConnect source",
      "basis": "31bbb380748ccead62fc0f42dbf4273f11dadccf",
      "sources": {
        "s876e3d51e7ac": "https://github.com/fastapi/fastapi/blob/31bbb380748ccead62fc0f42dbf4273f11dadccf/fastapi/security/open_id_connect_url.py"
      }
    },
    "bcrypt-api": {
      "name": "Python bcrypt API example",
      "basis": "2b4ba9ac84df972e8e81311d09559af8dc82ef33",
      "sources": {
        "s340a2923b6da": "https://github.com/pyca/bcrypt/blob/2b4ba9ac84df972e8e81311d09559af8dc82ef33/README.rst#L62-L76"
      }
    },
    "werkzeug": {
      "name": "Werkzeug documentation",
      "basis": "unknown",
      "sources": {
        "sd5066c63a3ca": "https://werkzeug.palletsprojects.com/en/stable/serving/"
      }
    },
    "argon": {
      "name": "argon2-cffi documentation",
      "basis": "unknown",
      "sources": {
        "s685ac81e6157": "https://argon2-cffi.readthedocs.io/en/stable/"
      }
    },
    "pyotp": {
      "name": "PyOTP",
      "basis": "v2.9.0",
      "sources": {
        "sc118b8ed3bdd": "https://github.com/pyauth/pyotp/blob/v2.9.0/README.rst#L4-L5"
      }
    },
    "qrcode": {
      "name": "qrcode",
      "basis": "v8.2",
      "sources": {
        "s8247ddfed3d3": "https://github.com/lincolnloop/python-qrcode/blob/v8.2/README.rst#L41-L44"
      }
    },
    "django-otp": {
      "name": "django-otp",
      "basis": "1.6.1",
      "sources": {
        "sa5c0f7097219": "https://pypi.org/project/django-otp/1.6.1/"
      }
    },
    "requests": {
      "name": "Requests",
      "basis": "v2.32.3",
      "sources": {
        "s21c6be6f6df4": "https://github.com/psf/requests/blob/v2.32.3/docs/user/advanced.rst#L238-L239",
        "s17c5a0a7ffb2": "https://github.com/psf/requests/blob/v2.32.3/docs/user/advanced.rst#L241-L243"
      }
    },
    "slowapi": {
      "name": "slowapi source",
      "basis": "v0.1.10",
      "sources": {
        "sf150aa58aa31": "https://github.com/laurentS/slowapi/blob/v0.1.10/README.md#L1-L3",
        "s4ca3e1e80817": "https://github.com/laurentS/slowapi/blob/v0.1.10/README.md#L24-L50"
      }
    },
    "httpx": {
      "name": "HTTPX source and documentation",
      "basis": "0.28.1",
      "sources": {
        "s52608d6c5e47": "https://github.com/encode/httpx/blob/0.28.1/docs/environment_variables.md#L3-L7",
        "sd33b79237122": "https://github.com/encode/httpx/blob/0.28.1/docs/environment_variables.md#L9-L53",
        "s928d85a8d13e": "https://github.com/encode/httpx/blob/0.28.1/docs/advanced/ssl.md#L12-L17",
        "s3734fbccdf40": "https://github.com/encode/httpx/blob/0.28.1/docs/advanced/ssl.md#L72-L86",
        "s30dd14bf172e": "https://github.com/encode/httpx/blob/0.28.1/httpx/_config.py#L23-L40",
        "s4a1f3b43f184": "https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/default.py#L133-L154",
        "sc5a61a9b2f64": "https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/default.py#L278-L298"
      }
    },
    "openssl": {
      "name": "OpenSSL source and documentation",
      "basis": "openssl-4.1.1",
      "sources": {
        "se4e145b146a0": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L51",
        "s9c9a00a1492f": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L9-L13",
        "sfd179530546d": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man7/openssl-env.pod#L289-L298",
        "s776c419faa9c": "https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L210-L215",
        "s7fac5cf8a42a": "https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L1267-L1274",
        "s104fca07fac8": "https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L389-L395"
      }
    },
    "openssl-359": {
      "name": "OpenSSL documentation",
      "basis": "openssl-3.5.9",
      "sources": {
        "s5408e859b283": "https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man3/SSL_CTX_load_verify_locations.pod#L39-L49",
        "sa9824d577783": "https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L9-L12",
        "scfb918b988fe": "https://github.com/openssl/openssl/blob/openssl-3.5.9/doc/man7/openssl-env.pod#L168-L173"
      }
    },
    "argon-api": {
      "name": "argon2-cffi API example",
      "basis": "25.1.0",
      "sources": {
        "s193f86db0a79": "https://github.com/hynek/argon2-cffi/blob/25.1.0/README.md#L11-L28"
      }
    },
    "render": {
      "name": "Render documentation",
      "basis": "unknown",
      "sources": {
        "s1820ac471b6c": "https://render.com/docs/web-services"
      }
    },
    "heroku": {
      "name": "Heroku documentation",
      "basis": "unknown",
      "sources": {
        "s370d4beec29a": "https://devcenter.heroku.com/articles/runtime-principles",
        "s211f5fe76042": "https://devcenter.heroku.com/articles/generations",
        "s0c5bf300cef4": "https://devcenter.heroku.com/articles/http-routing",
        "s110a083f7129": "https://devcenter.heroku.com/articles/deploying-nodejs",
        "s41677c652b96": "https://devcenter.heroku.com/articles/dynos",
        "s9f4dec283014": "https://devcenter.heroku.com/articles/procfile",
        "s8a2465cbd6c2": "https://devcenter.heroku.com/articles/python-gunicorn",
        "sb941efbc6dd5": "https://devcenter.heroku.com/articles/getting-started-with-python",
        "sa2690945ce1c": "https://devcenter.heroku.com/articles/getting-started-with-nodejs",
        "s3563a06d3934": "https://devcenter.heroku.com/articles/node-best-practices"
      }
    },
    "fly-pinned": {
      "name": "Fly.io pinned documentation",
      "basis": "2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9",
      "sources": {
        "s62fec91543a1": "https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L33-L42",
        "s61c1e50d2c11": "https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/app-services.mdx#L92-L92",
        "s254c8c8a5edd": "https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L93-L97",
        "s32999aa4c58c": "https://github.com/superfly/docs/blob/2f68a40e09bb6ef4c4ac6f90c15c1cf5a176d7e9/networking/services.mdx#L174-L176"
      }
    },
    "railway": {
      "name": "Railway documentation",
      "basis": "unknown",
      "sources": {
        "s397bbff71230": "https://docs.railway.com/networking/domains/working-with-domains#target-ports",
        "sa8c4556ecf68": "https://docs.railway.com/networking/troubleshooting/application-failed-to-respond#application-not-listening-on-the-correct-host-or-port",
        "se63e97db3dad": "https://docs.railway.com/networking/edge-networking#request-flow"
      }
    }
  },
  "claims": {
    "bind": {"text": "Guide advice: loopback behind same-host TLS proxies, no extra managed listeners, wildcard only for authenticated TLS ingress, direct or private; app auth required. Railway: 0.0.0.0 on injected PORT, edge TLS; Fly w/o handlers: TCP passthrough; Heroku web processes must bind PORT, IPv6/dual-stack advised for Fir Private Spaces; checked pages state no Cedar address (guide's view, not proof any address works).", "components": ["gunicorn", "uvicorn", "render", "heroku", "fly-pinned", "railway"], "sources": ["gunicorn:s72daf362300c", "uvicorn:s02429a4a09d9", "render:s1820ac471b6c", "heroku:s370d4beec29a", "heroku:s211f5fe76042", "heroku:s0c5bf300cef4", "heroku:s110a083f7129", "heroku:s41677c652b96", "heroku:s9f4dec283014", "heroku:s8a2465cbd6c2", "heroku:sb941efbc6dd5", "heroku:sa2690945ce1c", "heroku:s3563a06d3934", "fly-pinned:s62fec91543a1", "fly-pinned:s61c1e50d2c11", "fly-pinned:s254c8c8a5edd", "fly-pinned:s32999aa4c58c", "railway:s397bbff71230", "railway:sa8c4556ecf68", "railway:se63e97db3dad"], "status": "REASONED"},
    "flask-tls": {"text": "Flask development server binds 127.0.0.1:8443 with cert/key ssl_context; adhoc requires cryptography and remains development-only.", "components": ["werkzeug"], "sources": ["werkzeug:sd5066c63a3ca"], "status": "REASONED"},
    "gunicorn-tls": {"text": "Gunicorn binds 0.0.0.0:8443 with --certfile and --keyfile for direct TLS.", "components": ["gunicorn"], "sources": ["gunicorn:s72daf362300c"], "status": "REASONED"},
    "uvicorn-tls": {"text": "Uvicorn binds 0.0.0.0:8443 with --ssl-certfile and --ssl-keyfile for direct TLS.", "components": ["uvicorn"], "sources": ["uvicorn:s02429a4a09d9"], "status": "REASONED"},
    "django-redirect": {"text": "Set SECURE_SSL_REDIRECT=True.", "components": ["django"], "sources": ["django:s7289e1c111ae"], "status": "REASONED"},
    "django-proxy": {"text": "Guide advice: set SECURE_PROXY_SSL_HEADER only behind a trusted proxy that strips and replaces X-Forwarded-Proto; prevent direct bypass.", "components": ["django"], "sources": ["django:s7289e1c111ae"], "status": "REASONED"},
    "django-cookies": {"text": "Set SESSION_COOKIE_SECURE and CSRF_COOKIE_SECURE true.", "components": ["django"], "sources": ["django:s7289e1c111ae"], "status": "REASONED"},
    "django-hsts": {"text": "Guide advice: begin HSTS at 3600 seconds and include-subdomains false; raise duration and scope only after valid HTTPS is confirmed.", "components": ["django"], "sources": ["django:s7289e1c111ae"], "status": "REASONED"},
    "deploy-check": {"text": "The Django deployment checklist says to run manage.py check --deploy. Guide advice: fix its findings.", "components": ["django"], "sources": ["django:s7289e1c111ae"], "status": "REASONED"},
    "django-debug": {"text": "Set DEBUG = False in production; Django 6.1 says never to deploy with DEBUG on, as debug pages leak source excerpts, local variables and settings. check --deploy reports security.W018 when DEBUG is True.", "components": ["django"], "sources": ["django:s7289e1c111ae", "django:sdad568b908d4", "django:s2f10535d1755"], "status": "REASONED"},
    "django-hosts": {"text": "Set ALLOWED_HOSTS to the site's host names; it guards against HTTP Host header attacks, a wildcard leaves Host validation to you, and with DEBUG False an empty list returns 400 for every request. check --deploy reports security.W020 when it is empty.", "components": ["django"], "sources": ["django:s7289e1c111ae", "django:sb6ca09be0c98", "django:sdad568b908d4", "django:s2f10535d1755"], "status": "REASONED"},
    "verify-django-settings": {"text": "Guide advice: manage.py shell -c printing DEBUG, whether a wildcard is in ALLOWED_HOSTS and its length must print False False and 1 or more; anything else, including errors or no output, is not a pass. check --deploy naming W018 or W020 is exposed, but its silence alone is not a pass.", "components": ["django"], "sources": ["django:s70ca478a857d", "django:sb6ca09be0c98", "django:sdad568b908d4", "django:s2f10535d1755"], "status": "REASONED"},
    "password": {"text": "Keep Django's built-in hashing; do not replace it with custom code (guide advice). For Flask/FastAPI apps implementing local password accounts, this guide advises account storage and argon2-cffi or bcrypt under authentication.md's constraints; argon2-cffi 25.1.0's PasswordHasher.verify raises VerifyMismatchError on mismatch, and these APIs do not establish framework user-store capabilities.", "components": ["django", "argon", "argon-api", "bcrypt-api"], "sources": ["django:s7289e1c111ae", "argon:s685ac81e6157", "argon-api:s193f86db0a79", "bcrypt-api:s340a2923b6da"], "status": "REASONED"},
    "secrets": {"text": "Generate secrets.token_urlsafe(32) and load secrets from the environment (guide advice); 32 counts random input bytes and is this guide's example choice, not a universal size. CPython v3.15.2 uses DEFAULT_ENTROPY (32 bytes) when omitted or None, but that default may change, including in maintenance releases.", "components": ["django", "stdlib-docs", "cpython-secrets"], "sources": ["django:s7289e1c111ae", "stdlib-docs:s971d128efc65", "stdlib-docs:sdad376a711c3", "cpython-secrets:s1fa804043cd0", "cpython-secrets:s7bf27e5535c1", "cpython-secrets:s176664415c8b"], "status": "REASONED"},
    "credential-extraction": {"text": "FastAPI security helpers extract credentials and declare schemes; presence/scheme checks do not verify signature, issuer, audience or expiry.", "components": ["fastapi"], "sources": ["fastapi:s077aff608a5c"], "status": "REASONED"},
    "oidc": {"text": "OpenIdConnect is a stub and does not use its discovery URL; validate extracted tokens with an OIDC library and authorize separately.", "components": ["fastapi", "oidc-stub"], "sources": ["fastapi:s077aff608a5c", "oidc-stub:s876e3d51e7ac"], "status": "REASONED"},
    "login-limit": {"text": "Rate-limiting login routes and a proxy-level limit are this guide's advice. slowapi v0.1.10 documents limits for Starlette/FastAPI HTTP endpoints; endpoints using its limit decorator must take an explicit request argument, and WebSocket endpoints are not supported.", "components": ["fastapi", "slowapi"], "sources": ["fastapi:s077aff608a5c", "slowapi:sf150aa58aa31", "slowapi:s4ca3e1e80817"], "status": "REASONED"},
    "mfa": {"text": "Use pyotp and qrcode, django-otp for Django, or linked MFA guidance.", "components": ["django", "pyotp", "qrcode", "django-otp"], "sources": ["django:s7289e1c111ae", "pyotp:sc118b8ed3bdd", "qrcode:s8247ddfed3d3", "django-otp:sa5c0f7097219"], "status": "REASONED"},
    "client-validation": {"text": "Never ship requests/httpx verify=False or ssl._create_unverified_context; HTTPX documents verify=False and CPython defines _create_unverified_context. The prohibition is this guide's advice.", "components": ["python", "requests", "httpx", "cpython-ssl"], "sources": ["python:s8fae94406709", "requests:s17c5a0a7ffb2", "httpx:s928d85a8d13e", "cpython-ssl:s76ea500827f3"], "status": "REASONED"},
    "client-ca": {"text": "ssl gives OpenSSL default paths/env vars; verifying create_default_context w/o CA tries defaults (may fail silently), after _MSC_VER win32 CA/ROOT stores; ssl.py, _ssl.c, clinic header, 3 read _ssl/ includes lack macOS store code. 3.15.2: 8 listed eMudhra CA keys fail cert verification, any CA source. SSL_CERT_FILE/DIR use inferred per cited OpenSSL; linked OpenSSL, stores, deployment unverified.", "components": ["cpython-ssl", "openssl", "openssl-359"], "sources": ["cpython-ssl:s5f1b7e99d569", "cpython-ssl:sfcfcd327ad57", "cpython-ssl:s7eb7a583e8b8", "cpython-ssl:s26b3c0228ffd", "cpython-ssl:sed768294c137", "cpython-ssl:sfad275a876b1", "cpython-ssl:s8236fd0d5888", "cpython-ssl:sc812f9f87acf", "cpython-ssl:s8034e58f7048", "cpython-ssl:s29635b424db1", "cpython-ssl:s83fa77d68593", "cpython-ssl:s3e5704815fbe", "cpython-ssl:se9aec283d15c", "cpython-ssl:s1980227f5e4a", "cpython-ssl:s161f7e2af3d1", "cpython-ssl:s3235914f35e6", "cpython-ssl:sa3c267cc37c5", "cpython-ssl:s041eccabcd09", "cpython-ssl:s07ccf76a6951", "cpython-ssl:scf598ffdaded", "cpython-ssl:s51470f0fda7d", "cpython-ssl:s33f1ab56f63f", "cpython-ssl:sc17e153e537b", "cpython-ssl:sf6ca2dbda9cc", "cpython-ssl:sb47595238996", "cpython-ssl:s51d8bac7feb7", "cpython-ssl:s5a5a97ee2eda", "cpython-ssl:s37f2044b5f18", "cpython-ssl:s17ea2799acb4", "cpython-ssl:sbf688387ade6", "cpython-ssl:s49772da431ce", "cpython-ssl:s9a0f544ad4b0", "cpython-ssl:s53e4e4b32618", "cpython-ssl:s6a0838f24304", "cpython-ssl:sad3d9c212826", "cpython-ssl:sd1ed766c1e59", "cpython-ssl:s4949661e3376", "cpython-ssl:sa16a660a0b23", "cpython-ssl:s8037de871f69", "cpython-ssl:s4e2092f89921", "openssl:se4e145b146a0", "openssl:s9c9a00a1492f", "openssl:sfd179530546d", "openssl-359:s5408e859b283", "openssl-359:sa9824d577783", "openssl-359:scfb918b988fe"], "status": "REASONED"},
    "build-openssl": {"text": "The Windows build script and the macOS installer script of CPython name OpenSSL 3.5.10 at v3.15.3, and 3.5.9 at v3.15.2. Which release an installed Python links still needs a look at ssl.OPENSSL_VERSION.", "components": ["cpython-build"], "sources": ["cpython-build:se4ea90b493ac", "cpython-build:sbb2b78e123db", "cpython-build:s10d4302a98bf"], "status": "REASONED"},
    "client-ca-httpx": {"text": "HTTPX 0.28.1's transport passes verify and trust_env to create_ssl_context, which reads SSL_CERT_FILE when verify=True and trust_env=True; its SSL guide contradicts that source. Its environment guide says environment variables are used by default but does not list SSL_CERT_FILE.", "components": ["httpx"], "sources": ["httpx:s52608d6c5e47", "httpx:sd33b79237122", "httpx:s3734fbccdf40", "httpx:s30dd14bf172e", "httpx:s4a1f3b43f184", "httpx:sc5a61a9b2f64"], "status": "REASONED"},
    "client-ca-advice": {"text": "REQUESTS_CA_BUNDLE selects a requests CA. openssl-4.1.1 honours SSL_CERT_FILE/SSL_CERT_DIR for its default CA file/directory except in set-user-ID/set-group-ID executables (openssl-3.5.9 docs: whole environment usually not consulted). This guide's advice: use the exports for requests, the stated HTTPX path and CPython's qualified default-path call, or an explicit context for other configurations.", "components": ["requests", "httpx", "cpython-ssl", "openssl", "openssl-359"], "sources": ["requests:s21c6be6f6df4", "httpx:s3734fbccdf40", "httpx:s30dd14bf172e", "httpx:s4a1f3b43f184", "httpx:sc5a61a9b2f64", "cpython-ssl:sfcfcd327ad57", "cpython-ssl:s7eb7a583e8b8", "cpython-ssl:sfad275a876b1", "openssl:se4e145b146a0", "openssl:s9c9a00a1492f", "openssl:sfd179530546d", "openssl-359:s5408e859b283", "openssl-359:sa9824d577783"], "status": "REASONED"},
    "post-quantum-tls": {"text": "Guide advice: hybrid key exchange is recommended, not required; check ssl.OPENSSL_VERSION and its advisories. Inferred: ssl contexts with default groups inherit the linked OpenSSL's; openssl-4.1.1 TLS_DEFAULT_GROUP_LIST marks X25519MLKEM768 and X25519 for default key shares when available (ssl_load_groups). Python 3.15 added SSLContext.set_groups, SSLContext.get_groups and SSLSocket.group.", "components": ["openssl", "cpython-ssl"], "sources": ["openssl:s776c419faa9c", "openssl:s7fac5cf8a42a", "openssl:s104fca07fac8", "cpython-ssl:sf5e9d7262f93", "cpython-ssl:s9a34e0f29e96", "cpython-ssl:sa7d43cc9b86c", "cpython-ssl:s47405532ae5f", "cpython-ssl:sba1f75505158", "cpython-ssl:s53a071c8a71d"], "status": "REASONED"},
    "verify-tls-group": {"text": "Guide advice: on Python 3.15 or later built against OpenSSL 3.2 or later, print SSLSocket.group() for one verified connection. Hybrid meets the recommendation; pure ML-KEM is approved; classical is exposed from OpenSSL 3.5 or later, else inconclusive. A missing or unrecognized group or an error is inconclusive.", "components": ["cpython-ssl"], "sources": ["cpython-ssl:sba1f75505158", "cpython-ssl:s53a071c8a71d", "cpython-ssl:s56d83395d859"], "status": "REASONED"},
    "http-server-bind": {"text": "As of Python 3.15.2, http.server binds every interface by default; explicitly bind 127.0.0.1:8000.", "components": ["python-pin"], "sources": ["python-pin:sf8151eeb64a7", "python-pin:see862f587453"], "status": "REASONED"},
    "http-server-files": {"text": "http.server serves the current directory and follows symlinks outside it; it is unsuitable for production. Share only a non-private directory through an SSH tunnel.", "components": ["python"], "sources": ["python:s8fae94406709"], "status": "REASONED"},
    "verify-tls": {"text": "Public HTTPS must succeed without -k; certificate, chain, hostname and trust failures need investigation.", "components": ["gunicorn", "uvicorn"], "sources": ["gunicorn:s72daf362300c", "uvicorn:s02429a4a09d9"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "A real protected route denies no credentials with 401/403 and accepts valid file-supplied credentials with 2xx; logs or direct probing distinguish app from proxy enforcement.", "components": ["django", "fastapi"], "sources": ["django:s7289e1c111ae", "fastapi:s077aff608a5c"], "status": "REASONED", "verify": [1]},
    "verify-bind": {"text": "Guide advice: inspect every listener for loopback behind a same-host proxy or the required managed-ingress address and port.", "components": ["gunicorn", "uvicorn"], "sources": ["gunicorn:s72daf362300c", "uvicorn:s02429a4a09d9"], "status": "REASONED", "verify": [1]}
  }
}
````
<!-- version-basis:end -->
