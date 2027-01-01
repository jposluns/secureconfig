# Ruby on Rails and Puma: TLS and authentication

Ruby on Rails is a Ruby framework for building web apps, and Puma is a web server that runs them. This guide helps your AI assistant deploy them securely, including Puma bound privately behind a TLS reverse proxy, Rails told about that proxy, authentication, and certificate checks in outbound calls.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/ruby.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Rails documentation 8.0, Action Pack 7.1, and Puma defaults v8.0.2; 5 further sources are pinned to a commit and 3 carry no recorded version. Metadata reviewed 2026-09-26; documentation checked September 2026. The guide records 26 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Puma's default bind is `tcp://[::]:9292` when the host has a non-loopback IPv6 address, otherwise `tcp://0.0.0.0:9292` (as of v8.0.2): every interface, plain HTTP. Rails encrypts its session cookie but still sends it in clear unless HTTPS is enforced. Preferred layout: bind Puma to loopback and terminate TLS in a reverse proxy ([nginx.md](nginx.md), [caddy.md](caddy.md), [apache.md](apache.md)) or behind [cloudflare.md](cloudflare.md), with a certificate from [free-certificates.md](free-certificates.md). Puma can also terminate TLS itself, shown below.

## 1. Bind Puma privately

```ruby
# config/puma.rb
bind "tcp://127.0.0.1:3000"
# or: bind "unix:///var/run/puma.sock"
# Puma terminating TLS itself (only when no proxy is in front):
# bind "ssl://0.0.0.0:8443?key=/etc/ssl/private/server.key&cert=/etc/ssl/certs/server.crt"
```

Install the `puma` gem with `gem install puma`, the install line in the [v8.0.5 README](https://github.com/puma/puma/blob/v8.0.5/README.md); [RubyGems' puma 8.0.5 page](https://rubygems.org/gems/puma/versions/8.0.5) shows `gem install puma -v 8.0.5` and the Gemfile line `gem 'puma', '>= 8.0.5'`, as the page displays it. Release 8.0.5 is the newest 8.0 release as of 2026-11-30; the defaults above are recorded at v8.0.2. That README says Puma is the default server for Rails, included in the generated Gemfile, and that Puma looks for `config/puma.rb` when no configuration file is specified.

`bind` accepts only `tcp://`, `unix://`, and `ssl://` URIs. The `ssl://` query string also takes `ca=` and `verify_mode=` for client certificates ([machine-auth.md](machine-auth.md)).

## 2. Rails behind the proxy

```ruby
# config/environments/production.rb
config.force_ssl = true      # ActionDispatch::SSL: HTTPS redirect, HSTS per config.ssl_options (default hsts: { subdomains: true } from load_defaults 5.0)
config.assume_ssl = true     # Rails 7.1+: the proxy terminated TLS and forwards plain HTTP
config.hosts << "app.example.com"   # Host header allowlist (DNS rebinding)
config.session_store :cookie_store, key: "_app_session", secure: true, httponly: true, same_site: :lax, expire_after: 14.days
```

The [Rails 8.0 getting started guide](https://guides.rubyonrails.org/v8.0/getting_started.html) shows no install line for Rails: it points to its Install Ruby on Rails guide and creates an app with `rails new store`. This guide reasons that these settings, documented in the Rails 8.0 configuring guide in Sources, come with the app's own `rails` gem, so the file needs no `require` line.

In Rails 8.0, `config.action_dispatch.trusted_proxies` already covers the loopback and private ranges (`127.0.0.0/8`, `::1`, `fc00::/7`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), so a same-host proxy needs nothing more. A proxy on a public address must be listed as an enumerable, for example `config.action_dispatch.trusted_proxies = [IPAddr.new("203.0.113.10")]`; a single value is not supported, and the enumerable replaces the default list, so also list any loopback or private proxy you still rely on. Without any proxy, `X-Forwarded-For` is client-controlled, so do not trust `request.remote_ip` for rate limits or allowlists. `config.action_dispatch.cookies_same_site_protection` defaults to `:lax` from `load_defaults 6.1`.

## 3. Authentication

Follow [authentication.md](authentication.md). Rails specifics:

- Rails 8.0 and later: `bin/rails generate authentication` adds "all of the relevant models, controllers, views, routes, and migrations needed for basic authentication and password reset functionality" (including `app/models/user.rb` and `app/models/session.rb`), built on `has_secure_password`. Prefer it to hand-rolled login code.
- `has_secure_password` needs `gem "bcrypt", "~> 3.1.7"` and a `password_digest` column; `user.authenticate(password)` returns the user or `false`. It validates presence and the 72-byte bcrypt limit; add your own minimum length.
- Rate-limit login in the controller (needs an `ActiveSupport::Cache` store; defaults to `config.action_controller.cache_store`):

```ruby
class SessionsController < ApplicationController
  rate_limit to: 10, within: 3.minutes, only: :create
end
```

`rate_limit` is part of Action Controller, as the Rails 8.0 `ActionController::RateLimiting` API page in Sources shows. This guide reasons that, like the section 2 settings, it comes with the app's `rails` gem and that `ApplicationController` is the app's own base class, so this snippet needs no install line or `require` line.

- For path-level throttles and blocklists, [Rack::Attack](https://github.com/rack/rack-attack) (`gem "rack-attack"`, configured in `config/initializers/rack_attack.rb`; its railtie adds the middleware in Rails).
- Secrets live in `config/credentials.yml.enc`, edited with `bin/rails credentials:edit`; the decryption key is `config/master.key` (Rails adds it to `.gitignore`) or `ENV["RAILS_MASTER_KEY"]`, which takes precedence. Set `config.require_master_key = true` so a deployment without the key refuses to boot instead of running half-configured.
- MFA: Rails has no built-in second factor. Add TOTP in the app or front it with an identity layer; options in [mfa.md](mfa.md). OIDC login follows [oidc-integration.md](oidc-integration.md).

Sidekiq's Web UI is a common blind spot. Mounted the usual way it has no authentication of its own:

```ruby
# config/routes.rb -- unsafe as written
require "sidekiq/web"
mount Sidekiq::Web => "/sidekiq"
```

This snippet and the Basic Auth one below use the `sidekiq` gem, loaded by their `require "sidekiq/web"` line. Install it with `bundle add sidekiq`, the install line in the [v8.1.7 README](https://github.com/sidekiq/sidekiq/blob/v8.1.7/README.md); [RubyGems' sidekiq 8.1.7 page](https://rubygems.org/gems/sidekiq/versions/8.1.7) shows `gem install sidekiq` and the Gemfile line `gem 'sidekiq', '>= 8.1.7'`, as the page displays it. Release 8.1.7 is the latest Sidekiq release as of 2026-11-30.

Anyone who reaches `/sidekiq` can read the arguments of the jobs it lists, which routinely carry tokens, email addresses, and record IDs, and can retry, kill, or clear queues. Gate the mount; these route snippets go inside your `Rails.application.routes.draw` block. With Devise, wrap it in an `authenticate` constraint so only a signed-in admin reaches it:

```ruby
authenticate :user, ->(u) { u.admin? } do
  mount Sidekiq::Web => "/sidekiq"
end
```

The `authenticate` block comes from the `devise` gem, which this snippet needs as well as `sidekiq`; keep the `require "sidekiq/web"` line from the snippet above. Install Devise with `bundle add devise`, the install line in the [v5.0.4 README](https://github.com/heartcombo/devise/blob/v5.0.4/README.md), whose next step is `rails generate devise:install`. [RubyGems' devise 5.0.4 page](https://rubygems.org/gems/devise/versions/5.0.4) shows `gem install devise` and the Gemfile line `gem 'devise', '>= 5.0.4'`, as the page displays it; 5.0.4 is the latest Devise release as of 2026-11-30.

Without Devise, put HTTP Basic Auth in front of the Rack app, a separate credential kept out of source and compared in constant time (the SHA256 digests give `secure_compare` equal-length inputs, and `&` avoids a short-circuit that would leak which half matched):

```ruby
# config/initializers/sidekiq.rb
require "sidekiq/web"
Sidekiq::Web.use(Rack::Auth::Basic) do |user, password|
  ActiveSupport::SecurityUtils.secure_compare(
    ::Digest::SHA256.hexdigest(user), ::Digest::SHA256.hexdigest(ENV.fetch("SIDEKIQ_USER"))) &
    ActiveSupport::SecurityUtils.secure_compare(
      ::Digest::SHA256.hexdigest(password), ::Digest::SHA256.hexdigest(ENV.fetch("SIDEKIQ_PASSWORD")))
end
```

This initializer loads the `sidekiq` gem's Web UI with its own `require "sidekiq/web"` line. This guide reasons that `ActiveSupport::SecurityUtils` comes with Rails' Active Support, so it needs no install line of its own.

Never mount it bare, and keep it off the public internet even behind auth.

## 4. Client-side TLS discipline

```ruby
Net::HTTP.start("api.example.com", 443,
                use_ssl: true,                                  # verify_mode defaults to OpenSSL::SSL::VERIFY_PEER
                ca_file: "/etc/ssl/certs/internal-ca.pem") do |http|   # internal CA; or set SSL_CERT_FILE in the environment
  http.request(Net::HTTP::Get.new("/"))
end
```

This guide reasons that `Net::HTTP` comes with Ruby, so this snippet needs no install line, and that the snippet needs `require "net/http"` above it unless your app has already loaded it.

`Net::HTTP.start` takes `use_ssl`, `ca_file`, `verify_mode`, and the other SSL settings in its options hash and applies them when it opens the connection. Assigning `http.ca_file` inside the block comes after the handshake and does not affect it; to set attributes on an instance, use `Net::HTTP.new` and set them before calling `start`.

Never set `verify_mode = OpenSSL::SSL::VERIFY_NONE`. Ruby's default SSL context loads the system store through `set_default_paths`, and OpenSSL reads `SSL_CERT_FILE` and `SSL_CERT_DIR` to locate that store, so an internal CA goes there (see [self-signed.md](self-signed.md)) rather than into a disabled check.

## Verify

REASONED: following block; Puma binds, Rails HTTPS/cookies/login, Sidekiq denial and master-key tracking. No application deployment or run outcome is recorded here; these checks are reasoned from the cited Puma, Rails and Sidekiq sources. The four curls take the application's host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains; the anonymous-login curl also takes, as the line's second value, a path in your app that must ask for a login, replacing an earlier fixed `/dashboard` that an app need not have. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the current form of this block. Stub runs with the network and host commands replaced ran its guard but no deployment on an earlier form, which lowercased the host with `tr` and checked `tr`'s exit status before refusing reserved names; earlier QA reports record stub runs of forms before that one, and no exposed/fixed deployment run of any form is recorded. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and its host part refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. Stub runs on 2026-11-01 of the form before the path change, with stub curl and ss and no network, also ran no deployment. In bash, the host part refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probes. Under dash, stub runs of that form refused every host name in the host part with 2 and the bash message before its probes, and the block exited 3, as the earlier form did there for every host, which it reported inconclusive at its `tr` step. Stub runs on 2026-11-29 of the form before its non-ASCII refusal, in bash, with stub curl, ss and git and no network, also ran no deployment. With the login path answering 200 the block exited 1, and with 302 it exited 0; the previous form, whose fixed `/dashboard` answered 404 in those runs, exited 3 in both. That form exited 2 with curl, grep, awk or git absent from PATH, where the previous form exited 3, and 2 for a path left as the placeholder, a path without a leading `/` or a one-value `set --` line. A login-path request failing with curl exit 7 gave 3 in both forms. With the login path answering 404 that form exited 3, where the previous form, its `/dashboard` answering 302, exited 0, and with `ss` absent from PATH both forms exited 2. The current form's host part also refuses a host name that holds a non-ASCII character with status 2 before its probes; no stub run of that refusal is recorded here. The `/sidekiq` part reports a finding only for a 200 whose body, after every header block, has a line whose first title element text is the Sidekiq Web UI title as Sidekiq v8.1.7 builds it; it compares that text on each body line, so it does not parse the document head. Its layout fills the title element with `environment_title_prefix` and then `Sidekiq::NAME` (https://github.com/sidekiq/sidekiq/blob/v8.1.7/web/views/layout.html.erb#L4). That prefix is the upcased environment name in square brackets and a space, and nothing in production (https://github.com/sidekiq/sidekiq/blob/v8.1.7/lib/sidekiq/web/helpers.rb#L437-L441), and `NAME` is `Sidekiq` (https://github.com/sidekiq/sidekiq/blob/v8.1.7/lib/sidekiq.rb#L43). Stub runs on 2026-12-17 of the current form, in bash, with stub curl, ss and git and no network, also ran no deployment, and their dashboard pages were written for the runs, not taken from a running Sidekiq. A canned production dashboard titled `Sidekiq` and a development one with a bracketed `DEVELOPMENT` prefix each exited 1, as in the form before. Pages answering 200 that only echo `/sidekiq` in their text, a login form or a `set-cookie` header each exited 3, where the form before exited 1. A 404 echoing the path and a 302 login redirect exited 0, and a 200 with an empty body and a curl exit 7 exited 3, in both forms. When `awk` is missing at a 200 from `/sidekiq`, the block prints `awk is not installed here; not reading the /sidekiq page, which may be the exposed dashboard: install awk and rerun this block, since exit 2 ranks below 3 (inconclusive)` and keeps the exit 2 rule below; with a canned production dashboard and `awk` absent from PATH, a stub run of the current form exited 2. When `ss` or `awk` is missing, the block prints `ss or awk is not installed here; not listing sockets`, and when `git` is missing it prints `git is not installed here; not checking config/master.key`; in either case the block exits 2 only if no other part found something or was inconclusive.

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input or found a tool it needs missing), which outranks 0
  (                                     # a nested subshell, so this part's set -- and exit leave the block's status above untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST' 'REPLACE_WITH_A_LOGIN_PROTECTED_PATH'   # 1: the public host name your Rails app is served on (a name in config.hosts), no scheme, user name, port, path, query, fragment, percent sign or trailing dot; 2: a path in your app, starting with /, that must ask for a login; replace each inside its quotes, keeping them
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
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the login-protected path, value 2, a path that its own case requires to start with / and checks for a fragment, white space and control characters, and that goes only into the probe URL right after the host name, where its own leading / ends the host name, never in a host name
    case "$2" in
      *REPLACE_WITH_*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute a path in your app that must ask for a login (starting with /, no fragment, space or control character) as the second value on the set -- line above; not probing"; exit 2 ;;
      /*) ;;
      *) echo "the second value on the set -- line above must be a path starting with /; not probing"; exit 2 ;;
    esac
    shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
    case "$1" in
      example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -u nocasematch   # every match below compares letter case exactly again
    command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
    command -v grep >/dev/null || { echo "grep is not installed here; not probing"; exit 2; }
    set -- "$1" "$2" "$(if curl -q -g -s -o /dev/null -w '%{http_code}\n' "https://$1$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"              # the host, the path, curl's exit status, then the HTTP code
    printf '%s\n' "$4"                                          # 302 to login, or 401
    case "$3:$4" in                                             # from here the 2nd value is this part's status so far, ranked as above
      0:302|0:401) set -- "$1" 0 ;;
      0:2??) echo "FINDING: $2 answered $4 with no credentials"; set -- "$1" 1 ;;
      0:*) echo "HTTP $4 from $2 is neither a 302 to login, a 401 nor a 2xx finding; inconclusive"; set -- "$1" 3 ;;
      *) echo "curl exit $3: the $2 request failed; inconclusive"; set -- "$1" 3 ;;
    esac
    curl -q -g -sI "http://$1/" ||                              # 301 to https:// (force_ssl)
      { echo "curl exit $?: the redirect request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
    set -- "$1" "$2" "$(if curl -q -g -sI "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"               # curl's exit status, then the headers
    if printf '%s' "$4" | grep -iE 'strict-transport|set-cookie'; then :; else   # HSTS; secure; httponly; samesite=lax
      case "$?" in 1) ;; *) echo "grep could not filter the HTTPS headers; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 "$3" "$4" ;; esac
    fi
    [ "$3" = 0 ] || { echo "curl exit $3: the HTTPS request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
    set -- "$1" "$2" "$(if curl -q -g -sS -i -w '\n%{http_code}' "https://$1/sidekiq"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"               # curl's exit status, then the response and its HTTP code
    set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"          # this part's status, curl's exit status, the response, then the HTTP code
    printf '%s\n' "$4"
    # if you run Sidekiq Web, read the headers, not just the code: Basic Auth answers 401 with a
    # WWW-Authenticate: Basic header; the Devise constraint answers 302 with a Location pointing at your
    # login path (a bare 404 is inconclusive, it also means nothing is mounted there). A 200 that returns
    # the Sidekiq dashboard is the exposure. Then confirm an authorized request does reach it.
    # The dashboard is told apart by title element text in the body, never by the headers or a page that only echoes /sidekiq:
    # Sidekiq v8.1.7 fills the layout's title element with environment_title_prefix and then Sidekiq::NAME (web/views/layout.html.erb line 4,
    # https://github.com/sidekiq/sidekiq/blob/v8.1.7/web/views/layout.html.erb#L4), where the prefix is the environment name upcased
    # in square brackets and then a space, and nothing in production (lib/sidekiq/web/helpers.rb lines 437 to 441,
    # https://github.com/sidekiq/sidekiq/blob/v8.1.7/lib/sidekiq/web/helpers.rb#L437-L441), and NAME is "Sidekiq" (lib/sidekiq.rb line 43,
    # https://github.com/sidekiq/sidekiq/blob/v8.1.7/lib/sidekiq.rb#L43); awk skips every header block and does not parse the document head: on each body line it compares the first title element text
    # with Sidekiq exactly, or with an opening square bracket (octal 133) at its start and a closing one (octal 135), a space and Sidekiq at its end
    case "$3:$5" in
      0:200)
        if ! command -v awk >/dev/null; then
          echo "awk is not installed here; not reading the /sidekiq page, which may be the exposed dashboard: install awk and rerun this block, since exit 2 ranks below 3 (inconclusive)"; case "$2" in 0) set -- "$1" 2 ;; esac
        elif printf '%s' "$4" | awk 'BEGIN { h = 1; o = "\133"; c = "\135 Sidekiq" }; h { if ($0 == "" || $0 == "\r") { h = 0; b = 1 }; next }; b { b = 0; if (index($0, "HTTP/") == 1) { h = 1; next } }; { t = index($0, "<title>"); if (t) { s = substr($0, t + 7); e = index(s, "</title>"); if (e) { s = substr(s, 1, e - 1); if (s == "Sidekiq" || (index(s, o) == 1 && length(s) >= 10 && substr(s, length(s) - 8) == c)) f = 1 } } }; END { exit !f }'; then   # one line, so the guard check reads this awk program as one quoted word
          echo "FINDING: /sidekiq answered 200 with the Sidekiq Web UI page title in its body, so the dashboard is exposed"; set -- "$1" 1
        else
          case "$?" in
            1) echo "HTTP 200 from /sidekiq with a body whose title is not the Sidekiq Web UI's; read it yourself; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
            *) echo "awk could not read the /sidekiq page; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
          esac
        fi ;;
      0:*) ;;
      *) echo "curl exit $3: the /sidekiq request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  if command -v ss >/dev/null && command -v awk >/dev/null; then
    set -- "$1" "$(if ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the block's status so far, then the listeners
    set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"                                    # status, the listener table, then ss's exit status
    printf '%s' "$2"   # read every listener; puma/ruby: 127.0.0.1:3000 only (the check also counts any 127.x.x.x, [::1] or [::ffff:127.x.x.x] address on 3000 as loopback)
    [ "$3" = 0 ] || { echo "ss -tlnp failed; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"; }
    if printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:3000$/ && $4 !~ /^127\./ && index($4, "[::1]") != 1 && index($4, "::ffff:127.") != 2 { found = 1 } END { exit !found }'; then
      echo "FINDING: a listener on port 3000 is bound to a non-loopback address"; set -- 1 "$2" "$3"
    else
      case "$?" in 1) ;; *) echo "awk could not read the listener list; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
    fi
  else
    echo "ss or awk is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  if ! command -v git >/dev/null; then                        # a guard: the master.key check needs git
    echo "git is not installed here; not checking config/master.key"
    case "$1" in 0) set -- 2 ;; esac
  elif [ -f config/application.rb ]; then
    set -- "$1" "$(if git ls-files config/master.key; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # git prints nothing
    set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"                                  # status, git's output, then git's exit status
    if [ "$3" != 0 ]; then
      echo "git ls-files exit $3 (run this in the app's repository); inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"
    elif [ -n "$2" ]; then
      printf '%s' "$2"; echo "FINDING: config/master.key is tracked by git"; set -- 1 "$2" "$3"
    else
      echo "config/master.key is not tracked by git"
    fi
  else                                                        # a guard: git ls-files resolves the path against this directory
    echo "no config/application.rb here: run this block from the Rails app's root directory, where git ls-files looks for config/master.key; not checking"
    case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; the redirect and HTTPS headers, a /sidekiq answer other than 200, and listeners on ports other than 3000 (every listener, if ss or awk is missing) are not classified, so judge them yourself"
  exit "$1"
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Puma README (binding): https://github.com/puma/puma/blob/aef89221e4d729c3133c723844382331ba3bbbd9/README.md
- Puma DSL (`bind`, `ssl_bind`, default bind): https://github.com/puma/puma/blob/d70de8b4e926f1f5fa0269dc46cdfadf52562628/lib/puma/dsl.rb
- Puma default TCP port `9292` (`tcp_port: 9292`, L174) and default bind host (L369-L384): `::` when a non-loopback IPv6 interface exists, else `0.0.0.0` (pinned tag v8.0.2): https://github.com/puma/puma/blob/v8.0.2/lib/puma/configuration.rb#L369-L384 and https://github.com/puma/puma/blob/v8.0.2/lib/puma/configuration.rb#L174
- Puma `UNSPECIFIED_IPV4 = "0.0.0.0"` and `UNSPECIFIED_IPV6 = "::"` (pinned tag v8.0.2): https://github.com/puma/puma/blob/v8.0.2/lib/puma/const.rb#L214-L215
- Puma README, `gem install puma`, the Rails default server and `config/puma.rb` lookup (v8.0.5, checked November 2026): https://github.com/puma/puma/blob/v8.0.5/README.md
- RubyGems page for puma, with `gem install puma -v 8.0.5` and its Gemfile line (8.0.5, checked November 2026): https://rubygems.org/gems/puma/versions/8.0.5
- Rails 8.0 configuring guide (`force_ssl`, `assume_ssl`, `ssl_options`, `hosts`, `session_store`, `cookies_same_site_protection`, `require_master_key`; checked November 2026): https://guides.rubyonrails.org/v8.0/configuring.html
- Rails 8.0 getting started guide (no Rails install line, `rails new store`; checked November 2026): https://guides.rubyonrails.org/v8.0/getting_started.html
- Action Pack 7.1 changelog (`ActionDispatch::AssumeSSL`): https://github.com/rails/rails/blob/ffcbf6f205363f8c2fb3e9834bc86690dd59f1cb/actionpack/CHANGELOG.md
- Rails 8.0 API, `ActionDispatch::RemoteIp` (default trusted proxies, an enumerable replacing them, spoofing warning; page shows v8.0.5.2, checked November 2026): https://api.rubyonrails.org/v8.0/classes/ActionDispatch/RemoteIp.html
- Rails 8.0 API, `ActionDispatch::Session::CookieStore` options (page shows v8.0.5.2, checked November 2026): https://api.rubyonrails.org/v8.0/classes/ActionDispatch/Session/CookieStore.html
- Rails 8.0 security guide (authentication generator, `has_secure_password`, credentials; checked November 2026): https://guides.rubyonrails.org/v8.0/security.html
- Rails 8.0 API, `has_secure_password` (page shows v8.0.5.2, checked November 2026): https://api.rubyonrails.org/v8.0/classes/ActiveModel/SecurePassword/ClassMethods.html
- Rails 8.0 API, `ActionController::RateLimiting` (page shows v8.0.5.2, checked November 2026): https://api.rubyonrails.org/v8.0/classes/ActionController/RateLimiting/ClassMethods.html
- `bin/rails credentials:help` text (`master.key`, `RAILS_MASTER_KEY`): https://github.com/rails/rails/blob/e4cd6ae6f1f0a847958b3aa846c9fd8a3014922a/railties/lib/rails/commands/credentials/USAGE
- Rack::Attack README: https://github.com/rack/rack-attack
- Sidekiq Web UI security (the mount, the Devise `authenticate` constraint, and `Rack::Auth::Basic`): https://github.com/sidekiq/sidekiq/wiki/Monitoring
- Sidekiq README, `bundle add sidekiq` (v8.1.7, checked November 2026): https://github.com/sidekiq/sidekiq/blob/v8.1.7/README.md
- RubyGems page for sidekiq, with `gem install sidekiq` and its Gemfile line (8.1.7, checked November 2026): https://rubygems.org/gems/sidekiq/versions/8.1.7
- Devise README, `bundle add devise` (v5.0.4, checked November 2026): https://github.com/heartcombo/devise/blob/v5.0.4/README.md
- RubyGems page for devise, with `gem install devise` and its Gemfile line (5.0.4, checked November 2026): https://rubygems.org/gems/devise/versions/5.0.4
- Net::HTTP source (`verify_mode`, `ca_file`, `VERIFY_PEER` default): https://github.com/ruby/net-http/blob/39cf5f648a9e5e25312909a2dc26681edaa2402c/lib/net/http.rb
- Ruby OpenSSL `SSLContext` defaults (`DEFAULT_CERT_STORE.set_default_paths`, `VERIFY_PEER`): https://github.com/ruby/openssl/blob/a77ed4b9908e179cea8f018f7e245535301746a8/lib/openssl/ssl.rb
- OpenSSL environment variables (`SSL_CERT_FILE`, `SSL_CERT_DIR`): https://docs.openssl.org/master/man7/openssl-env/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- rails: Rails documentation (8.0)
- assume: Action Pack (7.1)
- puma: Puma defaults (v8.0.2)
- puma-readme: Puma README (aef89221e4d729c3133c723844382331ba3bbbd9)
- puma-dsl: Puma DSL (d70de8b4e926f1f5fa0269dc46cdfadf52562628)
- credentials: Rails credentials source (e4cd6ae6f1f0a847958b3aa846c9fd8a3014922a)
- rack: Rack::Attack (unknown)
- sidekiq: Sidekiq Web (unknown)
- net-http: Net::HTTP source (39cf5f648a9e5e25312909a2dc26681edaa2402c)
- openssl-ruby: Ruby OpenSSL source (a77ed4b9908e179cea8f018f7e245535301746a8)
- openssl: OpenSSL documentation (unknown)

Claims (full source mapping in the JSON block below):

- puma-default (REASONED; puma): Puma v8.0.2 defaults plaintext 9292 on :: when non-loopback IPv6 exists, otherwise 0.0.0.0.
- puma-private (REASONED; puma-readme, puma-dsl): Guide advice: bind loopback TCP 3000 or Unix socket with proxy TLS. bind accepts tcp, unix and ssl URIs only.
- puma-tls (REASONED; puma-dsl): Native ssl bind example uses 8443 with key/cert; ca and verify_mode configure client certificates.
- force-ssl (REASONED; rails): force_ssl enables HTTPS redirect and HSTS; ssl_options defaults hsts subdomains true from load_defaults 5.0. Encrypted cookies still need HTTPS.
- assume-ssl (REASONED; rails, assume): Rails 7.1+ assume_ssl says the proxy terminated TLS before forwarding HTTP.
- hosts (REASONED; rails): Add the application hostname to config.hosts for Host allowlisting.
- session (REASONED; rails): CookieStore example selects Secure, HttpOnly, SameSite=Lax and 14-day expiry.
- trusted-proxies (REASONED; rails): Rails 8.0 defaults trust loopback and private ranges; public proxies require an enumerable, which replaces the defaults. Without a proxy, client-controlled X-Forwarded-For makes remote_ip unsuitable for allowlists/rate limits.
- same-site-default (REASONED; rails): cookies_same_site_protection defaults lax from load_defaults 6.1.
- auth-generator (REASONED; rails): Rails 8.0+ authentication generator supplies users, sessions and password reset using has_secure_password.
- passwords (REASONED; rails): has_secure_password needs bcrypt ~&gt; 3.1.7 and password_digest; authenticate returns user/false, validates presence and 72-byte limit, and needs an app minimum length.
- rate-limit (REASONED; rails): Controller rate_limit allows ten attempts per three minutes for create; needs ActiveSupport::Cache, defaulting to action_controller.cache_store.
- rack-attack (REASONED; rack): Rack::Attack supplies path throttles/blocklists. The rack-attack README says to configure its initializer; Rails railtie installs middleware.
- credentials (REASONED; credentials, rails): Edit encrypted credentials with credentials:edit; RAILS_MASTER_KEY overrides master.key, which Rails gitignores.
- require-key (REASONED; rails): require_master_key=true refuses boot without the decryption key.
- mfa (REASONED; rails): Rails has no built-in second factor. Guide advice: add TOTP or an identity layer and use linked MFA/OIDC guidance.
- sidekiq-open (REASONED; sidekiq): Bare /sidekiq mount has no auth; reachable users can read job arguments and retry, kill or clear queues.
- sidekiq-devise (REASONED; sidekiq): Devise authenticate constraint requires a signed-in admin. Guide advice: keep Sidekiq off the public internet even with auth.
- sidekiq-basic (REASONED; sidekiq): Otherwise add Rack Basic auth with credentials outside source, equal-length SHA256 secure_compare inputs and non-short-circuit &amp;.
- client-tls (REASONED; net-http): Net::HTTP.start use_ssl defaults VERIFY_PEER. Guide advice: supply ca_file before handshake, not inside the opened block. Guide advice: never use VERIFY_NONE.
- client-store (REASONED; openssl-ruby, openssl): Ruby SSLContext loads system trust through set_default_paths; SSL_CERT_FILE and SSL_CERT_DIR select an internal CA store.
- verify-bind (REASONED; puma-readme, puma-dsl): Guide advice: inventory every listener; Puma should bind only 127.0.0.1:3000.
- verify-https (REASONED; rails): HTTP should redirect 301 to HTTPS; inspect HSTS and Secure/HttpOnly/SameSite=Lax cookies.
- verify-dashboard (REASONED; rails): Anonymous request to a login-protected path you name should return login 302 or 401.
- verify-sidekiq (REASONED; sidekiq): Basic needs 401 plus WWW-Authenticate, Devise login 302; bare 404 is inconclusive, dashboard 200 is exposure. Require authorized success.
- verify-key (REASONED; credentials): git ls-files config/master.key should print nothing.

````json
{
  "schema": 1,
  "checked": "2026-09-26",
  "documentation_checked": "2026-09",
  "body_sha256": "a1dee40981ba06bcf7ae1dcca17a62f7b689a74d5d51716599c615e00cda6f62",
  "components": {
    "rails": {
      "name": "Rails documentation",
      "basis": "8.0",
      "sources": {
        "s00f36f8d75f1": "https://api.rubyonrails.org/v8.0/classes/ActionController/RateLimiting/ClassMethods.html",
        "s6cbba674b688": "https://api.rubyonrails.org/v8.0/classes/ActionDispatch/RemoteIp.html",
        "s846f1c2f2071": "https://api.rubyonrails.org/v8.0/classes/ActionDispatch/Session/CookieStore.html",
        "s19d9852264a5": "https://api.rubyonrails.org/v8.0/classes/ActiveModel/SecurePassword/ClassMethods.html",
        "s2b47533468de": "https://guides.rubyonrails.org/v8.0/configuring.html",
        "se49408b6142e": "https://guides.rubyonrails.org/v8.0/security.html"
      }
    },
    "assume": {
      "name": "Action Pack",
      "basis": "7.1",
      "sources": {
        "sf720dd92b2e7": "https://github.com/rails/rails/blob/ffcbf6f205363f8c2fb3e9834bc86690dd59f1cb/actionpack/CHANGELOG.md"
      }
    },
    "puma": {
      "name": "Puma defaults",
      "basis": "v8.0.2",
      "sources": {
        "s9687194339f3": "https://github.com/puma/puma/blob/v8.0.2/lib/puma/configuration.rb#L369-L384",
        "s8e2a34b121ba": "https://github.com/puma/puma/blob/v8.0.2/lib/puma/configuration.rb#L174",
        "s1d9011be835b": "https://github.com/puma/puma/blob/v8.0.2/lib/puma/const.rb#L214-L215"
      }
    },
    "puma-readme": {
      "name": "Puma README",
      "basis": "aef89221e4d729c3133c723844382331ba3bbbd9",
      "sources": {
        "se5323687b58f": "https://github.com/puma/puma/blob/aef89221e4d729c3133c723844382331ba3bbbd9/README.md"
      }
    },
    "puma-dsl": {
      "name": "Puma DSL",
      "basis": "d70de8b4e926f1f5fa0269dc46cdfadf52562628",
      "sources": {
        "s8d510226544c": "https://github.com/puma/puma/blob/d70de8b4e926f1f5fa0269dc46cdfadf52562628/lib/puma/dsl.rb"
      }
    },
    "credentials": {
      "name": "Rails credentials source",
      "basis": "e4cd6ae6f1f0a847958b3aa846c9fd8a3014922a",
      "sources": {
        "saab0a90edc0c": "https://github.com/rails/rails/blob/e4cd6ae6f1f0a847958b3aa846c9fd8a3014922a/railties/lib/rails/commands/credentials/USAGE"
      }
    },
    "rack": {
      "name": "Rack::Attack",
      "basis": "unknown",
      "sources": {
        "s1e5ca83efb79": "https://github.com/rack/rack-attack"
      }
    },
    "sidekiq": {
      "name": "Sidekiq Web",
      "basis": "unknown",
      "sources": {
        "s106d0b1ced6e": "https://github.com/sidekiq/sidekiq/wiki/Monitoring"
      }
    },
    "net-http": {
      "name": "Net::HTTP source",
      "basis": "39cf5f648a9e5e25312909a2dc26681edaa2402c",
      "sources": {
        "sbcafa3e06a73": "https://github.com/ruby/net-http/blob/39cf5f648a9e5e25312909a2dc26681edaa2402c/lib/net/http.rb"
      }
    },
    "openssl-ruby": {
      "name": "Ruby OpenSSL source",
      "basis": "a77ed4b9908e179cea8f018f7e245535301746a8",
      "sources": {
        "sf0192683941c": "https://github.com/ruby/openssl/blob/a77ed4b9908e179cea8f018f7e245535301746a8/lib/openssl/ssl.rb"
      }
    },
    "openssl": {
      "name": "OpenSSL documentation",
      "basis": "unknown",
      "sources": {
        "se3858048f9d6": "https://docs.openssl.org/master/man7/openssl-env/"
      }
    }
  },
  "claims": {
    "puma-default": {"text": "Puma v8.0.2 defaults plaintext 9292 on :: when non-loopback IPv6 exists, otherwise 0.0.0.0.", "components": ["puma"], "sources": ["puma:s9687194339f3", "puma:s8e2a34b121ba", "puma:s1d9011be835b"], "status": "REASONED"},
    "puma-private": {"text": "Guide advice: bind loopback TCP 3000 or Unix socket with proxy TLS. bind accepts tcp, unix and ssl URIs only.", "components": ["puma-readme", "puma-dsl"], "sources": ["puma-readme:se5323687b58f", "puma-dsl:s8d510226544c"], "status": "REASONED"},
    "puma-tls": {"text": "Native ssl bind example uses 8443 with key/cert; ca and verify_mode configure client certificates.", "components": ["puma-dsl"], "sources": ["puma-dsl:s8d510226544c"], "status": "REASONED"},
    "force-ssl": {"text": "force_ssl enables HTTPS redirect and HSTS; ssl_options defaults hsts subdomains true from load_defaults 5.0. Encrypted cookies still need HTTPS.", "components": ["rails"], "sources": ["rails:s2b47533468de", "rails:s846f1c2f2071"], "status": "REASONED"},
    "assume-ssl": {"text": "Rails 7.1+ assume_ssl says the proxy terminated TLS before forwarding HTTP.", "components": ["rails", "assume"], "sources": ["rails:s2b47533468de", "assume:sf720dd92b2e7"], "status": "REASONED"},
    "hosts": {"text": "Add the application hostname to config.hosts for Host allowlisting.", "components": ["rails"], "sources": ["rails:s2b47533468de"], "status": "REASONED"},
    "session": {"text": "CookieStore example selects Secure, HttpOnly, SameSite=Lax and 14-day expiry.", "components": ["rails"], "sources": ["rails:s846f1c2f2071", "rails:s2b47533468de"], "status": "REASONED"},
    "trusted-proxies": {"text": "Rails 8.0 defaults trust loopback and private ranges; public proxies require an enumerable, which replaces the defaults. Without a proxy, client-controlled X-Forwarded-For makes remote_ip unsuitable for allowlists/rate limits.", "components": ["rails"], "sources": ["rails:s6cbba674b688"], "status": "REASONED"},
    "same-site-default": {"text": "cookies_same_site_protection defaults lax from load_defaults 6.1.", "components": ["rails"], "sources": ["rails:s2b47533468de"], "status": "REASONED"},
    "auth-generator": {"text": "Rails 8.0+ authentication generator supplies users, sessions and password reset using has_secure_password.", "components": ["rails"], "sources": ["rails:se49408b6142e"], "status": "REASONED"},
    "passwords": {"text": "has_secure_password needs bcrypt ~> 3.1.7 and password_digest; authenticate returns user/false, validates presence and 72-byte limit, and needs an app minimum length.", "components": ["rails"], "sources": ["rails:s19d9852264a5"], "status": "REASONED"},
    "rate-limit": {"text": "Controller rate_limit allows ten attempts per three minutes for create; needs ActiveSupport::Cache, defaulting to action_controller.cache_store.", "components": ["rails"], "sources": ["rails:s00f36f8d75f1"], "status": "REASONED"},
    "rack-attack": {"text": "Rack::Attack supplies path throttles/blocklists. The rack-attack README says to configure its initializer; Rails railtie installs middleware.", "components": ["rack"], "sources": ["rack:s1e5ca83efb79"], "status": "REASONED"},
    "credentials": {"text": "Edit encrypted credentials with credentials:edit; RAILS_MASTER_KEY overrides master.key, which Rails gitignores.", "components": ["credentials", "rails"], "sources": ["credentials:saab0a90edc0c", "rails:se49408b6142e"], "status": "REASONED"},
    "require-key": {"text": "require_master_key=true refuses boot without the decryption key.", "components": ["rails"], "sources": ["rails:s2b47533468de"], "status": "REASONED"},
    "mfa": {"text": "Rails has no built-in second factor. Guide advice: add TOTP or an identity layer and use linked MFA/OIDC guidance.", "components": ["rails"], "sources": ["rails:se49408b6142e"], "status": "REASONED"},
    "sidekiq-open": {"text": "Bare /sidekiq mount has no auth; reachable users can read job arguments and retry, kill or clear queues.", "components": ["sidekiq"], "sources": ["sidekiq:s106d0b1ced6e"], "status": "REASONED"},
    "sidekiq-devise": {"text": "Devise authenticate constraint requires a signed-in admin. Guide advice: keep Sidekiq off the public internet even with auth.", "components": ["sidekiq"], "sources": ["sidekiq:s106d0b1ced6e"], "status": "REASONED"},
    "sidekiq-basic": {"text": "Otherwise add Rack Basic auth with credentials outside source, equal-length SHA256 secure_compare inputs and non-short-circuit &.", "components": ["sidekiq"], "sources": ["sidekiq:s106d0b1ced6e"], "status": "REASONED"},
    "client-tls": {"text": "Net::HTTP.start use_ssl defaults VERIFY_PEER. Guide advice: supply ca_file before handshake, not inside the opened block. Guide advice: never use VERIFY_NONE.", "components": ["net-http"], "sources": ["net-http:sbcafa3e06a73"], "status": "REASONED"},
    "client-store": {"text": "Ruby SSLContext loads system trust through set_default_paths; SSL_CERT_FILE and SSL_CERT_DIR select an internal CA store.", "components": ["openssl-ruby", "openssl"], "sources": ["openssl-ruby:sf0192683941c", "openssl:se3858048f9d6"], "status": "REASONED"},
    "verify-bind": {"text": "Guide advice: inventory every listener; Puma should bind only 127.0.0.1:3000.", "components": ["puma-readme", "puma-dsl"], "sources": ["puma-readme:se5323687b58f", "puma-dsl:s8d510226544c"], "status": "REASONED", "verify": [1]},
    "verify-https": {"text": "HTTP should redirect 301 to HTTPS; inspect HSTS and Secure/HttpOnly/SameSite=Lax cookies.", "components": ["rails"], "sources": ["rails:s2b47533468de", "rails:s846f1c2f2071"], "status": "REASONED", "verify": [1]},
    "verify-dashboard": {"text": "Anonymous request to a login-protected path you name should return login 302 or 401.", "components": ["rails"], "sources": ["rails:se49408b6142e"], "status": "REASONED", "verify": [1]},
    "verify-sidekiq": {"text": "Basic needs 401 plus WWW-Authenticate, Devise login 302; bare 404 is inconclusive, dashboard 200 is exposure. Require authorized success.", "components": ["sidekiq"], "sources": ["sidekiq:s106d0b1ced6e"], "status": "REASONED", "verify": [1]},
    "verify-key": {"text": "git ls-files config/master.key should print nothing.", "components": ["credentials"], "sources": ["credentials:saab0a90edc0c"], "status": "REASONED", "verify": [1]}
  }
}
````
<!-- version-basis:end -->
