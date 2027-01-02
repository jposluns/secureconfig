# Firebase and Supabase: the rules are the security

Firebase and Supabase are hosted app backends whose database, storage, sign-in and functions are called directly from client code. This guide helps your AI assistant configure each securely, including Firebase Security Rules or Supabase row-level security with grants, separately authorized functions and storage, and server keys kept off clients.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/firebase-supabase.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Firebase documentation (no recorded version), PostgreSQL invoker-view minimum 15, curl curl-8_14_1, ShellCheck v0.11.0, and Supabase Auth server v2.201.0; 2 further sources carry no recorded version. Metadata reviewed 2026-10-19; documentation checked September 2026. The guide records 127 claims: 9 demonstrated by a check that ran; 118 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October or December 2026 were checked then.

**If you used an earlier form of our Firestore rule for `users`, our SQL for `public.profiles` or our view step,** see what to change now: [Firestore rules](#1-set-ownership-rules-in-all-three-products), [profiles](#1-restrict-the-data-api-grants-and-rows), [views](#3-check-views-and-privileged-functions).

These platforms handle TLS for you on their hosted endpoints; the exposure works differently.
Client SDKs talk to the backend using keys that ship in your frontend code and are **public by
design**: the Firebase API key and Supabase publishable or legacy `anon` key. Client data access
needs Firebase Security Rules or Postgres row-level security (RLS) alongside grants, IAM,
endpoint authorization, and App Check where applicable. AI-generated apps repeatedly ship with
that layer open because "it worked in testing". On Supabase the gate also depends on how exposed
views and functions execute, not only on the table policies.

Documentation was checked in September 2026. Defaults below describe the documentation at the
time of writing; inspect the effective settings of each project. Live behavior has not been
demonstrated in this authoring environment. The Verify section records the missing prerequisites
and the vendor documentation supporting the REASONED checks.

## Firebase

**Nothing in this part was run on a real Firebase project.** Its steps rest on the vendor's pages. So try
each step on a test project first, and only then on the project that your users use. If the rules of the live project are open now, do not wait for that: save the deployed rules, then close all three products there at once. Replace the whole ruleset of every Firestore database, bucket and Realtime Database instance with one that holds only denials. In Firestore and Storage that is `allow read, write: if false;` inside a full ruleset, as the deny-all Storage example in step 1 shows. For Firestore that is `rules_version = '2'; service cloud.firestore { match /databases/{database}/documents { match /{document=**} { allow read, write: if false; } } }` ([Firestore rules](https://firebase.google.com/docs/firestore/security/get-started)). In the Realtime Database it is `false` for `.read` and `.write`. Keep no other `allow` or child rule. A Firestore change can take up to 10 minutes, so wait that long, then try a signed-out read of something that exists in each. It must be refused: with [`PERMISSION_DENIED`](https://firebase.google.com/docs/firestore/use-rest-api) from Firestore and from the [Realtime Database](https://firebase.google.com/docs/database/security/core-syntax), and with [`storage/unauthorized`](https://firebase.google.com/docs/storage/web/handle-errors) from the Storage SDK. A network error or an empty answer is no proof. Download URLs already given out and functions that use the Admin SDK stay open: see step 1, on download URLs, and step 2. Your app's reads and writes then stop until your own rules are in (not run). If strangers could write, look for documents, database entries and files that they added or changed, and set changed values right, by this guide's reasoning.

### 1. Set ownership rules in all three products

Every Firestore, Realtime Database, and Storage instance needs explicit security rules. Never
deploy the all-open rule (`allow read, write: if true;` or `".read": true, ".write": true`);
it exposes the entire datastore to anyone with your public config. Require authentication and
scope by user: `request.auth != null` establishes authentication, not authorization to another
user's data. See [Firebase Security Rules](https://firebase.google.com/docs/rules) and
[ownership examples](https://firebase.google.com/docs/rules/basics).

Do not assume a new instance denies access. Creating a Firestore database offers a **test mode**
that lets anyone read and overwrite your data alongside locked production mode. Firestore
production mode and RTDB locked mode deny client reads and writes. Test-mode templates open
the data to anyone. For RTDB, Firebase documents a limited trial period, after which untouched
test rules deny all requests, and an expiration date in the console's setup flow. The pages cited
here give no length for that period, and expiry does not protect data during the trial. Inspect
the actual expiry and replace the template before using sensitive data. See
[Firestore starting modes](https://firebase.google.com/docs/firestore/quickstart) and
[RTDB starting modes](https://firebase.google.com/docs/database/web/start).

**Save the deployed rules before you deploy any ruleset of this step.** A new ruleset replaces the one
in use. On a live app the Firestore rules below close every other collection, the Realtime
Database rules close every path outside `users`, and the Storage
deny-all further down shuts out every client until you deploy the next ruleset. So merge these rules
into your own. Rules that you deploy with the Firebase CLI overwrite those in the console. A Firestore
change can take up to 10 minutes to reach every listener, so wait that long before you test. See
[deploying rules](https://firebase.google.com/docs/firestore/security/get-started).

For Firestore, this ruleset lets each owner reach their own data and set only the named fields of
their user document. Put your own field names in place of `display_name` in both lists. **Leave out
every field that gives rights, such as a role, a plan or an admin flag:**

```text
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /users/{userId} {
      allow read, delete: if request.auth != null && request.auth.uid == userId;
      allow create: if request.auth != null && request.auth.uid == userId
        && request.resource.data.keys().hasOnly(['display_name']);
      allow update: if request.auth != null && request.auth.uid == userId
        && request.resource.data.diff(resource.data).affectedKeys().hasOnly(['display_name']);

      match /{collection}/{document=**} {
        allow read, write: if request.auth != null && request.auth.uid == userId;
      }
    }
  }
}
```

Without the two field lists, an owner could write every field of their own document and so raise
their own rights. The inner match gives the owner every document below it, so keep roles and plans
out of those too. See
[rules for single fields](https://firebase.google.com/docs/firestore/security/rules-fields).

If clients could write these fields before, through open rules or an earlier form of this ruleset, which let
owners write every field, look for role, plan or admin values that you did not set, and correct them:
the new rules leave such values in place.

The field lists do not stop delete and create. This rule lets an owner delete their user document and
create it again, and a field that only your server sets there, such as a suspension, is then gone. Keep
such limits in a collection that clients cannot write, and grant `delete` only to an app that needs it.

Version 2 matters: there the recursive wildcard matches zero or more path items. So do not shorten
the inner match to `/users/{userId}/{document=**}`. In version 2 that also matches the user document
itself, and its grant would open every field again. Unmatched paths remain denied. Remove overlapping
permissive rules; a matching denial does not override another matching grant. See
[Firestore rule structure](https://firebase.google.com/docs/firestore/security/rules-structure).

RTDB uses a separate JSON rules engine. Put ownership checks under `users.$uid`:

```json
{
  "rules": {
    ".read": false,
    ".write": false,
    "users": {
      "$uid": {
        ".read": "auth !== null && auth.uid === $uid",
        ".write": "auth !== null && auth.uid === $uid"
      }
    }
  }
}
```

This rule lets an owner write every field below their own node, so keep no role, plan or suspension there.
If your app reads such a value there now, move it, and first look for values that users changed themselves.

Remove any root or ancestor `.read` or `.write` grant that would authorize everyone.
RTDB child rules cannot revoke a parent grant. Read individual authorized user paths; RTDB rules
do not filter a parent read into its permitted children. See
[RTDB rule syntax and cascading](https://firebase.google.com/docs/database/security/core-syntax).

Storage has its own rules; Firestore rules do **not** secure uploaded objects. Firebase's basic
rules documentation describes authenticated Storage access in its default-rules prose while
showing a deny-all Storage ruleset. Establish deny-all explicitly instead of relying on a
starting-mode label:

```text
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    match /{allPaths=**} {
      allow read, write: if false;
    }
  }
}
```

Then replace that ruleset with deliberate ownership access, for example:

```text
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    match /users/{userId}/{allPaths=**} {
      allow read, write: if request.auth != null && request.auth.uid == userId;
    }
  }
}
```

This authorizes objects beneath the caller's UID path. Other paths remain denied unless another
rule grants access. See [basic rules](https://firebase.google.com/docs/rules/basics) and
[Storage rule structure](https://firebase.google.com/docs/storage/security/core-syntax).

A distributed Storage download URL is a bearer credential: it does not expire, and anyone
holding it can access the object. Tightening ownership Rules does not revoke that URL. For
sensitive objects, revoke previously distributed download tokens in the Firebase console and
use authenticated SDK direct downloads such as `getBlob()` or `getBytes()` so Rules govern
access. See [Admin shareable URLs](https://firebase.google.com/docs/storage/admin/start),
[download-token revocation](https://firebase.google.com/docs/reference/kotlin/com/google/firebase/storage/StorageReference),
and [SDK direct downloads](https://firebase.google.com/docs/storage/web/download-files).

Inspect the deployed rules for every Firestore database, bucket, and RTDB instance; keep
production locked-by-default, open specific paths deliberately, and test with the Rules
Playground and emulator before deploying. Keep local and deployed rule definitions in sync.
See [getting started with rules](https://firebase.google.com/docs/firestore/security/get-started)
and [Storage rule management](https://firebase.google.com/docs/storage/security/get-started).

### 2. Authorize Functions before privileged work

Server-side credentials, including service accounts for the Admin SDK, bypass client Security
Rules; they stay on servers only, handled per [secrets.md](secrets.md). After such a key leaked, work through [the list at the end of this step](#after-a-leaked-service-account-key). It ends the key, closes the app, ends all sessions and looks for what the key's holder changed. IAM and the server's own
authorization checks therefore matter. A function using the Admin SDK must not treat successful
SDK access as evidence that its caller was entitled to the data. See
[Firestore server access](https://firebase.google.com/docs/firestore/security/rules-structure).

Callable authentication is optional: the callable protocol validates a supplied ID token, but
does not require the caller to supply one. In second-generation `onCall` handlers, reject missing
`request.auth` before privileged work and derive identity from `request.auth.uid`. Treat
`request.data` as untrusted input, including any UID, role, document path, or ownership claim.
First-generation handlers use `context.auth` instead. See the
[callable protocol](https://firebase.google.com/docs/functions/callable-reference),
[second-generation handlers](https://firebase.google.com/docs/functions/callable), and
[first-generation handlers](https://firebase.google.com/docs/functions/1st-gen/callable-1st).

This second-generation example identifies the authenticated caller and also enforces App Check:

```javascript
const { onCall, HttpsError } = require("firebase-functions/v2/https");

exports.whoAmI = onCall({ enforceAppCheck: true }, (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "Sign in first.");
  }
  return { uid: request.auth.uid };
});
```

Before extending it to read or change protected resources, authorize that UID for the requested
operation and validate the submitted data. App Check does not replace those checks.
The enforcement option requires `firebase-functions` 4.0.0 or newer. See
[callable App Check enforcement](https://firebase.google.com/docs/app-check/cloud-functions).

An `onRequest` HTTP handler does not inherit callable authentication. For end-user endpoints,
extract the bearer ID token, validate it with the Admin SDK's `verifyIdToken()`, reject missing or
invalid tokens, and authorize the verified UID. For IAM-controlled endpoints, restrict invocation
with `invoker: "private"` or an explicit invoker list and configure the intended principals.
Firebase user ID tokens and IAM invocation credentials serve different checks. See
[ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens),
[HTTP handlers](https://firebase.google.com/docs/functions/http-events), and
[`HttpsOptions.invoker`](https://firebase.google.com/docs/reference/functions/2nd-gen/node/firebase-functions.https.httpsoptions).

#### After a leaked service-account key

Work through the four stages in order. Start again at A at most twice. After that, keep the app closed and ask Firebase support. None of the steps was run. If your project has [tenants](https://docs.cloud.google.com/identity-platform/docs/multi-tenancy-managing-tenants), do each point for each tenant. You cannot see changed passwords, links already made or tokens that still run. So "found nothing" does not mean that nothing happened, and no list can prove that the key's holder is out.

**A. Now.** If you come back here from C or D, keep your first copies and notes: save only what you newly find.

1. **End the key.**
   - [Delete the key](https://docs.cloud.google.com/iam/docs/keys-create-delete). Then disable its service account: the **Service accounts** page of the Google Cloud console lists it. Until they run out or the account is disabled, tokens made from the key [work on](https://docs.cloud.google.com/iam/docs/keys-disable-enable).
   - That stops every program that uses the account. Work with a login that the key could not use or change.
   - Give your programs a new account and leave the old one off. [Signed URLs](https://docs.cloud.google.com/storage/docs/access-control/signed-urls) made with the old one last up to 7 days. By this guide's reasoning, they could work again once it is on.
   - For the Admin SDK calls below, use a new account with the role [Firebase Authentication Admin](https://firebase.google.com/docs/projects/iam/roles-predefined-product).
   - **Take the role Service Account Token Creator from all your service accounts until D is clean**, and note what you took. Look on the project and on the **Permissions** tab of each service account. By this guide's reasoning, a token could otherwise make the next one without end.
   - Do the same with a custom role that has [`iam.serviceAccounts.signBlob` or `iam.serviceAccounts.signJwt`](https://firebase.google.com/docs/auth/admin/create-custom-tokens). By this guide's reasoning, `iam.serviceAccounts.getAccessToken` counts too.
   - If the leaked account had such a role on another account, it could [act as that one](https://docs.cloud.google.com/iam/docs/create-short-lived-credentials-direct). By this guide's reasoning, the role on the project means every account. Disable each such account that you made. The tokens of others run out in B.
   - **Taking the role stops an app, often a function, that signs URLs or [custom tokens](https://firebase.google.com/docs/auth/admin/create-custom-tokens) through it.** The error is `Permission iam.serviceAccounts.signBlob is required`. By this guide's reasoning, an extension can stop too.
   - If such an app must run, give its new account the role only on the account in whose name it signs (guide reasoning).
2. **Close the app until D is clean**, or at least its admin functions.
   - Taking the website down is not enough: the holder can call the project directly.
   - Deploy rules that refuse everything, as the [start of this part](#firebase) shows, for each Firestore database, bucket and Realtime Database instance. Wait as it says, then check as a signed-in test user: a read must be refused.
   - Rules do not bind servers and functions. Take down those that act for users. Keep their source at hand.
   - **End all sessions once now**, as point 8 says.
   - If you cannot close the app, the holder can act as any user, admins too, until the second wait is over. A [custom token](https://firebase.google.com/docs/auth/admin/create-custom-tokens) can skip the second factor and carry claims that no list shows.
3. **Replace other secrets.** Treat documents, database entries, files, user records and function settings as read. By this guide's reasoning, so are the secrets in Secret Manager that the leaked account, or one that it could act as, may read. Replace every key, password and token of other services that was stored there.
4. **Remove what was added.** Save each thing before you delete or change it.
   - First tell entries apart. Yours: your team knows who made it. Foreign: the [Admin Activity log](https://docs.cloud.google.com/logging/docs/audit) names the leaked account, or another one that the holder could use, as the caller. Google makes entries too. If you are unsure, change nothing and ask.
   - That log is always on, but not kept for ever. Open it in the Logs Explorer under the log name `activity`, and go back to the day of the leak.
   - Service accounts: `gcloud iam service-accounts list --project=REPLACE_WITH_PROJECT_ID` ([vendor](https://docs.cloud.google.com/iam/docs/service-accounts-list-edit)). Disable foreign ones.
   - Leave on, unless it is the leaked one: Google's defaults [for functions](https://firebase.google.com/docs/functions/manage-functions), whose address has `-compute` before the at sign and the host `developer.gserviceaccount.com`, or has the host `appspot.gserviceaccount.com`. By this guide's assessment, names that start with `firebase-adminsdk-`, or with `ext-` for an extension of yours, are Firebase's own.
   - Keys of each account: `gcloud iam service-accounts keys list --iam-account=REPLACE_WITH_SERVICE_ACCOUNT_EMAIL` ([vendor](https://docs.cloud.google.com/iam/docs/keys-list-get)). It can also show keys that Google made for its own use.
   - Delete foreign keys. Disable the account of such a key too, unless it is one to leave on.
   - HMAC keys for Cloud Storage: `gcloud storage hmac list` ([vendor](https://docs.cloud.google.com/storage/docs/authentication/managing-hmackeys)). The console shows them in its **Settings**, under **Interoperability**. Set a foreign one to inactive, wait 3 minutes, then delete it.
   - Role grants: the [IAM page](https://docs.cloud.google.com/iam/docs/granting-changing-revoking-access) of the console, which also shows inherited ones. Remove foreign ones. Leave those that show only with **Include Google-provided role grants**.
   - Access to a single bucket, function or service account: look at the **Permissions** tab of each, and in the log. By this guide's assessment, `allUsers` on a bucket opens it to everyone. Undo what is foreign.
   - Then enable the Cloud Asset Inventory API and search the allow policies: `gcloud asset search-all-iam-policies --scope=projects/REPLACE_WITH_PROJECT_ID` ([vendor](https://docs.cloud.google.com/asset-inventory/docs/search-allow-policies)). By this guide's reading of [its list of types](https://docs.cloud.google.com/asset-inventory/docs/asset-types), that covers single service accounts (not tested).
   - API keys: `gcloud services api-keys list` ([vendor](https://docs.cloud.google.com/docs/authentication/api-keys)). One that is bound to a service account works like a long-lived token. [Delete](https://docs.cloud.google.com/sdk/gcloud/reference/services/api-keys/delete) foreign ones. Keep the key in your app's Firebase config: by this guide's reasoning, the app fails without it.
   - Functions: [delete](https://firebase.google.com/docs/functions/manage-functions) foreign and changed ones. Yours come back at the end of D. By this guide's reasoning, an extension that you installed has functions of its own.
   - Machines, services, scheduled jobs: `gcloud asset search-all-resources --scope=projects/REPLACE_WITH_PROJECT_ID` ([vendor](https://docs.cloud.google.com/asset-inventory/docs/search-resources)). Delete foreign ones. Compare yours with your source, and undo changes. Both searches can run hours or days behind, so an empty result is no proof.
   - Website on Firebase Hosting or App Hosting: by this guide's assessment, a key with [deploy rights](https://firebase.google.com/docs/projects/iam/roles-predefined-product) could change it. If it differs from your source, or you cannot tell, put your own version back. Deploy nothing else yet. Hosting can [roll back](https://firebase.google.com/docs/hosting/manage-hosting-resources) to a release from before the leak.
   - Rules: they must still be those of point 2.
   - Documents, database entries and files that the holder added: delete them. Revoke the download tokens of private files, as [step 1](#1-set-ownership-rules-in-all-three-products) says.
   - [Users](https://firebase.google.com/docs/auth/admin/manage-users): delete those that the holder made. Where anyone can sign up, an unknown user is not foreign for that alone: look first at those with a role.
   - In the logs, `SignUp` is an Admin Activity entry. An import, `UploadAccount`, and a change, `SetAccountInfo`, are [Data Access entries](https://docs.cloud.google.com/identity-platform/docs/audit-logging), off by default.
5. **Look for added ways to sign in**, also those that your app does not use.
   - SAML and OIDC: `listProviderConfigs`, then `deleteProviderConfig` for foreign ones ([vendor](https://docs.cloud.google.com/identity-platform/docs/managing-providers-programmatically)). Compare the addresses in your own ones.
   - Tenants: compare `listTenants` with your own, and remove foreign ones with `deleteTenant` ([vendor](https://docs.cloud.google.com/identity-platform/docs/multi-tenancy-managing-tenants)). This also needs rights such as [`identitytoolkit.tenants.list`](https://docs.cloud.google.com/identity-platform/docs/audit-logging).
   - Console: compare the sign-in methods, allowed domains, mail templates and mail server settings. Turn sign-in by email link off if your app does not need it.
6. **Set values right, for all users.** Send no mail before D.
   - Compare email addresses, phone numbers, verified and disabled flags with your own record, such as an account export from before the leak, admins first. Without one, ask at least each admin. Correct them with [`updateUser`](https://firebase.google.com/docs/auth/admin/manage-users).
   - Do the same with [custom claims](https://firebase.google.com/docs/auth/admin/custom-claims) and [second factors](https://firebase.google.com/docs/auth/admin/manage-mfa-users).
   - Unlink sign-in providers that the user did not add, with [`providersToUnlink`](https://firebase.google.com/docs/reference/admin/node/firebase-admin.auth.updaterequest).
   - Compare documents and database entries with a backup from before the leak, such as a [Firestore backup](https://firebase.google.com/docs/firestore/backups). If you have none, check at least each role and plan by hand.
7. **Set a random password for each user with the [`password` provider](https://firebase.google.com/docs/reference/js/auth.emailauthprovider)**, admins first, with `updateUser`.
   - Write down the one for each new admin account.
   - By this guide's reasoning, the holder can have given one to a user who signs in another way, such as with Google. Unlink it there.
   - Users of email links show that provider too: do not unlink those.
8. **End all sessions**: [revoke the refresh tokens](https://firebase.google.com/docs/auth/admin/manage-sessions) of all users. Check that `tokensValidAfterTime` is new for each. By this guide's reasoning, anonymous users then lose their account.

**B. Wait 2 hours** after point 8, with the app closed.

- By this guide's reasoning, the lives add up: 1 hour for a token of an account that you missed, and 1 more for a [custom token](https://firebase.google.com/docs/auth/admin/create-custom-tokens) made in its last minute.
- Wait 13 hours if your organization allows [12-hour tokens](https://docs.cloud.google.com/iam/docs/create-short-lived-credentials-direct) (`constraints/iam.allowServiceAccountCredentialLifetimeExtension`).

**C. Once more.** Do points 4 to 8 again.

- A new key, account, grant, function, provider, setting or other resource, or a changed website or service: the holder still has a way in. Start again at A.
- A new or changed user, document, database entry or file: set it right and go on.
- If you found no way in, make a new account for each admin, with an address that was never in the project. Give it the admin claim or role. If your rules or code name an admin by address or ID, put the new one into your source now. Take the claim or role from the old account, and end its sessions. Move what belongs to the old account to the new one: save it first, then change the old user ID in rows and documents, and upload files again under the new path. By this guide's reasoning, a link that the holder made could still open the old one. After a restart, keep the new account if nothing in it changed.

Then **wait 1 more hour**, still closed. An [ID token](https://firebase.google.com/docs/auth/admin/manage-sessions) renewed just before C lives that long. [Session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies) can last 2 weeks: check them for revocation, or wait that long too.

**D. Look again.**

- First note who is disabled already, from all pages of [`listUsers`](https://firebase.google.com/docs/auth/admin/manage-users). After a restart, keep the first such note.
- Then disable every user but the new admin accounts (`updateUser`, `disabled: true`).
- Leave them disabled until a point below, also after a restart. Test with a new admin account.
- Look at each last sign-in after C in [`firebase auth:export`](https://firebase.google.com/docs/cli/auth). Tell the user the time and ask if it was them, but not by mail.
  - Theirs: go on.
  - Not theirs: note the user and start again at A.
  - Unclear, or no answer: note the user and go on.
- Do points 4 to 8 a third time. Judge what you find as in C.
- Wait once more as long as after C, still closed. Then look at the sign-ins again. If a disabled user signed in after point 8, keep the app closed and ask Firebase support.
- Check that no unknown user has a role.
- Enable the users, but not the old admin accounts, nor those disabled before or noted for a sign-in. Write to the noted ones at an address from your own record. Once you reach one, do points 6 to 8 for them, then enable them.
- Only now have users set a password by [reset email](https://firebase.google.com/docs/auth/web/manage-users).
- Leave disabled service accounts off, and give their programs new ones.
- Delete the account that you made for the Admin SDK calls, with its keys. If you need points 6 to 8 later, make a new one for that time. Give back the roles, but Token Creator only on single accounts, [never on the project](https://firebase.google.com/docs/auth/admin/create-custom-tokens).
- Last, deploy the website, [the rules](https://firebase.google.com/docs/rules/manage-deploy) and the functions from your own source. If you have only a copy of the project, read each line first and put back only what you know. Then start your own servers. That opens the app.

**What no step ends or shows:**

- A reset or sign-in [link](https://firebase.google.com/docs/auth/admin/email-action-links) that the holder made. The page names no life for it. Whoever finds their password changed, or a sign-in that is not theirs, needs points 6 to 8 again.
- A changed address or phone number that you have no record of: a reset, link or code then goes to the holder.
- A signed URL made in the name of an account that you left on, for up to 7 days.
- A user that the holder made and that looks like any other.
- A resource of a kind that none of these searches shows.
- A copy of data that the holder took.

### 3. Enforce App Check and restrict public API keys

Register each app with its appropriate App Check provider, deploy compatible clients, and inspect
request metrics before enabling enforcement. Registration alone does not enforce anything.
Once a product is enforced, it rejects every unverified request, so a client without App Check
stops working there. In the App Check console, enable enforcement separately for Firestore,
Realtime Database, Storage, and every other listed product you use, such as Authentication;
configure `enforceAppCheck: true` separately on each protected callable. See
[provider registration and client rollout](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider)
and [per-product enforcement](https://firebase.google.com/docs/app-check/enable-enforcement).

In Google Cloud Console > APIs & Services > Credentials, restrict the public Web API key to the
intended HTTP referrers. Use Android application restrictions for Android keys and iOS application
restrictions for iOS keys. A key supports one application-restriction type, so use separate keys
for different types. Apply API restrictions as well. See
[application and API restrictions](https://docs.cloud.google.com/api-keys/docs/add-restrictions-api-keys).

Build the API allowlist from Firebase's full product table. For example, Authentication uses
`identitytoolkit.googleapis.com` and `securetoken.googleapis.com`, while App Check uses
`firebaseappcheck.googleapis.com`; those three are not a complete list for every Firebase app.
Retest each product after changing restrictions. Keep unrelated, especially billable, APIs on
separate restricted keys. See
[Firebase API-key restrictions and the product table](https://firebase.google.com/docs/projects/api-keys).

The public Firebase config, including `databaseURL`, identifies resources; it grants no
authorization. Hiding or changing it does not repair open rules. See
[Firebase configuration objects](https://firebase.google.com/docs/web/learn-more).

### 4. Limit sign-in methods and keep emulators private

Disable unused sign-in providers in Firebase Authentication, including Anonymous when the app
does not need it. Anonymous authentication is opt-in, but an anonymous account still has an
authenticated UID and satisfies an authentication-only Rules check. See
[anonymous authentication](https://firebase.google.com/docs/auth/web/anonymous-auth). Accounts made while a provider was open stay: go through the list of users. A deletion cannot be taken back. So first save the accounts with [`firebase auth:export`](https://firebase.google.com/docs/cli/auth) (not run), and back up the data of those users. A function of yours [can run on a deletion](https://firebase.google.com/docs/auth/admin/manage-users) and remove data, so check for one. Then remove each account that should not be there. Keep the ones that you made by hand, and remove anonymous ones only where you have just switched that sign-in off and need none of them.

Enable **Email enumeration protection** under Authentication Settings > User account management >
User actions. At the time of writing, it is enabled by default only for projects created on or
after September 15, 2023. It changes sign-in errors and account-discovery behavior; update clients
that rely on the old responses. Signup can still return `EMAIL_EXISTS`, so this is not complete
protection against discovering registered addresses. See
[email enumeration protection](https://docs.cloud.google.com/identity-platform/docs/admin/email-enumeration-protection).

Emulators listen on localhost by default. Keep their listeners, UI, and hub private: no public
ports, reverse-proxy routes, or public tunnels. A private listener is especially important because
Firestore, RTDB, and Storage emulators run with **open data security** when Rules configuration is
missing. Merge these entries into `firebase.json`, with the referenced files containing the
intended rules:

```json
{
  "firestore": {
    "rules": "firestore.rules"
  },
  "database": {
    "rules": "database.rules.json"
  },
  "storage": {
    "rules": "storage.rules"
  }
}
```

Inspect existing emulator host overrides and restore localhost-only binding where necessary.
See [emulator configuration](https://firebase.google.com/docs/emulator-suite/install_and_configure)
and [the documented localhost default](https://firebase.google.com/docs/emulator-suite/use_hosting).

## Supabase

**Nothing in this part was run on a real Supabase project.** The SQL runs that this guide names used a
plain PostgreSQL 17 (17.12 in the runs of 29 December 2026) with roles made by hand. So try each step on a test project first, and only then
on the project that your users use. Whether the Supabase SQL editor runs a paste as one transaction was
not tried either: keep `begin;` and `commit;` where a block has them.

**If a table of the live project is open now, do not wait for the test project.** Do these points for each such table:

1. Save what the [query of step 1](#1-restrict-the-data-api-grants-and-rows) prints, with your table's name in place of `profiles` everywhere in it. Write that name as the paragraph before the query says.
2. Run `alter table public.REPLACE_WITH_TABLE enable row level security;` and `revoke all privileges on table public.REPLACE_WITH_TABLE from public, anon, authenticated;` there. Signed-out and signed-in clients then lose that table until your grants and policies are in, unless another role made a grant, which stays (not run).
3. Only if the `revoke` fails with error `2BP01`, or if point 4 shows a grant: a role has passed that grant on.
   - [The query that shows who made each grant](#check-that-all-of-it-is-in-force) names that role.
   - Run the `revoke grant option ... cascade` below that query for this role, and the two statements of point 2 again. For a `column` line, also run the statements given there.
   - Put your table's name in place of `profiles` in that query and that `revoke` too. This repair order was not run.
4. Run the [check query of step 1](#check-that-all-of-it-is-in-force), with your table's name in place of `profiles`. It must show no line that starts with `table grant` or `column grant`. If one shows, go back to point 3. A grant on a single column can stay, and the test in point 5 does not show it (not run).
5. Ask for one row of that table, signed out with the publishable or `anon` key and again as a signed-in user. Both requests must be refused, with code `42501` for the missing grant. An empty answer is no proof (not run).
6. A view or a `SECURITY DEFINER` function over that table stays open after point 2: revoke those as step 3 below does (not run).
7. If strangers could write to the table, look for rows that they added or changed, and files if it pointed to any. Set changed values right, by this guide's reasoning.

Two Dashboard settings guard the hosted direct-Postgres endpoint and the database pooler, and both
cut clients off when you apply them. **Network Restrictions** closes existing shared pooler
connections, blocks new connections from other addresses, and ends direct database access from
Edge Functions. **It does not end the other open connections**: direct ones and those to the dedicated
pooler stay open until they are closed separately. So a stranger who is connected that way stays
connected. To end such a session, set a new password for its role and then end its sessions with
`pg_terminate_backend` (not run on Supabase). Your own programs that use this role need the new password too. If your direct database address resolves to IPv6 and you have no IPv4 add-on,
allow both IPv4 and IPv6 ranges. **Enforce SSL on incoming connections** closes direct connections
without SSL and every shared pooler connection. Network Restrictions does not cover the HTTPS APIs,
such as the Data API, Storage and Auth, which enforce SSL on their own.

With that planned, restrict the allowed client IP ranges, enable SSL enforcement, and keep the
`postgres` and other database-role passwords secret. See
[Network Restrictions](https://supabase.com/docs/guides/platform/network-restrictions),
[SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement), and
[database roles and passwords](https://supabase.com/docs/guides/database/postgres/roles).

### 1. Restrict the Data API, grants, and rows

Enable RLS on **every** table exposed through the API, then write policies for intended access.
An API-exposed table without RLS is readable or writable by a role only when that role also has
the corresponding grants. Projects retaining Supabase's automatic grants can therefore expose
new tables to the public `anon` key. At the time of writing, Supabase documents a transition
towards opt-in grants; do not assume identical defaults across projects. Review grants and RLS
separately. Dashboard Table Editor creation enables RLS; SQL-created tables require explicit
enablement. In the Data API settings, disable **Automatically expose new tables**, which revokes the
privileges that the Data API uses. That applies to new objects only: existing tables keep their
grants, and every role can still call a new function. After each migration, run the list query in
Verify step 2. See [Data API security](https://supabase.com/docs/guides/api/securing-your-api).

**Read this before you run a block of this step.** The blocks are for an existing `public.profiles`
table whose `user_id` column contains the owner's Auth UUID. Each one takes the grants that the table's
owner made, column grants too, away from `public`, `anon` and `authenticated`, and gives back only what it
names. A grant that another role made stays, as the check below the write block shows. **On a running app
all other client access from the owner's grants ends at once**: signed-out reads and every write that the
block does not name.

First save what is there now. This query changes nothing. It prints the statements that bring the
present grants and policies back. It saves only the grants that the table's owner made: a grant that
another role made is not saved here, and the blocks leave it in place (see
[the query that shows who made each grant](#check-that-all-of-it-is-in-force)). Run it as the table's owner, and keep the output of the first run.
It writes the names of roles, policies and columns with [`quote_ident`](https://www.postgresql.org/docs/17/functions-string.html), which puts a name in quotes where SQL
needs them, such as one with a capital letter or a hyphen. If your table's name has a capital letter or a hyphen, put it in double quotes where you replace `profiles`, as in `public."Profile"`, but not in `tablename = '...'`, where it stands as it is stored:

```sql
select 1 as step, 'alter table public.profiles disable row level security;' as statement
from pg_class
where oid = 'public.profiles'::regclass and not relrowsecurity
union all
select 2, 'grant ' || a.privilege_type || ' on table public.profiles to '
  || case when a.grantee = 0 then 'public' else a.grantee::regrole::text end
  || case when a.is_grantable then ' with grant option;' else ';' end
from pg_class c cross join lateral aclexplode(c.relacl) a
where c.oid = 'public.profiles'::regclass
  and (a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole))
  and a.grantor = (select relowner from pg_class where oid = 'public.profiles'::regclass)
union all
select 3, 'grant ' || a.privilege_type || ' (' || quote_ident(t.attname)
  || ') on table public.profiles to '
  || case when a.grantee = 0 then 'public' else a.grantee::regrole::text end
  || case when a.is_grantable then ' with grant option;' else ';' end
from pg_attribute t cross join lateral aclexplode(t.attacl) a
where t.attrelid = 'public.profiles'::regclass and t.attnum > 0 and not t.attisdropped
  and (a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole))
  and a.grantor = (select relowner from pg_class where oid = 'public.profiles'::regclass)
union all
select 4, 'drop policy if exists ' || quote_ident(p.policyname) || ' on public.profiles; create policy '
  || quote_ident(p.policyname) || ' on public.profiles as ' || p.permissive || ' for ' || p.cmd || ' to '
  || (select string_agg(quote_ident(r::text), ', ') from unnest(p.roles) r)
  || case when p.qual is null then '' else ' using (' || p.qual || ')' end
  || case when p.with_check is null then '' else ' with check (' || p.with_check || ')' end || ';'
from pg_policies p
where p.schemaname = 'public' and p.tablename = 'profiles'
order by step, statement;
```

Then run **one** of the two blocks: this one if clients only read their own rows, or the write block
further down if they also write. Each is one transaction, so nothing is ever half done. If a statement
fails, or the session ends before `commit;`, the table keeps its old access, however open that was.
A `revoke` fails with error `2BP01` where a role that it takes from has passed that grant on; [the query that shows who made each grant](#check-that-all-of-it-is-in-force) names that role; then run the `revoke grant option ... cascade` below that query for this role, and the block again. For another table, put its name in place of `profiles` in that query and that `revoke` too. This repair order was not run. If
your paste stopped before `commit;`, send `rollback;` and start again.

```sql
begin;

alter table public.profiles enable row level security;
-- this also removes write grants: if you use the write block, run that one again, not this one
revoke all privileges on table public.profiles from public, anon, authenticated;
grant select on table public.profiles to authenticated;

drop policy if exists "own rows" on public.profiles;
drop policy if exists "insert own rows" on public.profiles;
drop policy if exists "update own rows" on public.profiles;
drop policy if exists "delete own rows" on public.profiles;
create policy "own rows"
on public.profiles for select
to authenticated
using ((select auth.uid()) = user_id);

commit;
```

**A second run** of either block gives the same end state again, and it replaces the policies of the
same names. So a second run of this read-only block after the write block takes the writes away.
This guide does not know whether the Supabase SQL editor runs a pasted block as one transaction by
itself, so keep `begin;` and `commit;`. After either block, run the saving query again and compare: it
must show only the grants that the block names, and no policy that you do not know. **It does not show a
grant that another role made.** Only the check query below the write block does, so judge by that one: it
has the expected answer for each block.

**The way back** for either block is this one, with the saved lines in place of the comment. Without
them it leaves the table closed to clients, unless another role made a grant. First run the saving query
again and keep that output under another name. Paste only the `statement` column, without the `step` number. A saved line that disables row level security opens the
table to every role that holds a grant, so leave that line out if you can:

```sql
begin;

drop policy if exists "own rows" on public.profiles;
drop policy if exists "insert own rows" on public.profiles;
drop policy if exists "update own rows" on public.profiles;
drop policy if exists "delete own rows" on public.profiles;
revoke all privileges on table public.profiles from public, anon, authenticated;
-- put the statement column of the saved lines here, in the order printed, without the step number

commit;
```

The way back also brings the old exposure back. See
[`REVOKE`](https://www.postgresql.org/docs/current/sql-revoke.html),
[transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html),
[`DROP POLICY`](https://www.postgresql.org/docs/17/sql-droppolicy.html) and
[`pg_policies`](https://www.postgresql.org/docs/17/view-pg-policies.html).

Review existing policies and inherited or column-level grants as well; adding a narrow policy
does not cancel an existing broad permissive policy. See
[Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security) and
[PostgreSQL policy combination](https://www.postgresql.org/docs/current/sql-createpolicy.html).

Write separate policies per operation (`select`, `insert`, `update`, `delete`). No policy means
no row access once RLS is on for ordinary roles subject to RLS, which is the correct starting
point. Policies grant intended access; they are not required to make an RLS-enabled table closed.
Table owners normally bypass RLS, and superusers and `BYPASSRLS` roles bypass it. `TRUNCATE` is
outside RLS, so do not grant it to client roles. See
[PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Install only the write policies and matching grants the app intentionally needs. For an app that
permits owners to create, update, and delete their profiles, run this block instead of the read-only
one, after the saving query above. It holds the read part too, so a second run keeps the writes. In
place of `display_name`, name the columns that a user may set:

```sql
begin;

alter table public.profiles enable row level security;
revoke all privileges on table public.profiles from public, anon, authenticated;
grant select, delete on table public.profiles to authenticated;
grant insert (user_id, display_name), update (display_name)
  on table public.profiles to authenticated;

drop policy if exists "own rows" on public.profiles;
create policy "own rows"
on public.profiles for select
to authenticated
using ((select auth.uid()) = user_id);

drop policy if exists "insert own rows" on public.profiles;
create policy "insert own rows"
on public.profiles for insert
to authenticated
with check ((select auth.uid()) = user_id);

drop policy if exists "update own rows" on public.profiles;
create policy "update own rows"
on public.profiles for update
to authenticated
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

drop policy if exists "delete own rows" on public.profiles;
create policy "delete own rows"
on public.profiles for delete
to authenticated
using ((select auth.uid()) = user_id);

commit;
```

**Role, plan and admin columns stay out of both lists, or live in another table.** The policies check
whose row it is, not which column changes. With a write grant on the whole table, users can raise
their own rights in their own row. Taking one column away afterwards does not help, because the grant
on the table stays. An insert or update that names a column outside the lists is refused, so list
every column that your app sends. By this guide's assessment, an upsert that sends `user_id` also needs
`UPDATE` on that column, so such a save is refused (not run).

**Column grants do not stop delete and insert.** An owner who may delete their row and insert one can
do both, and each column that they may not set comes back as its default. A limit that you keep there,
such as blocked or plan ended, is then gone. Keep such limits in another table that clients cannot
write, and grant `delete` only to an app that needs it. An app that has no such need leaves out both:
`delete` in the grant and the policy "delete own rows".

If clients could write these fields before, through row level security that was off, a grant on the whole
table or an earlier form of this block, look for role, plan or admin values that you did not set, correct
them, and run this form. See
[`GRANT`](https://www.postgresql.org/docs/17/sql-grant.html).

On 29 December 2026 the saving query, both table blocks and the way back ran on plain PostgreSQL 17.12,
not on Supabase, as a role that is no superuser, with old grants and policies present. Each block ran a
second time and, broken off by an error or a lost session, left the table as it was. The way back with
the saved lines restored them, and without them left no API role any right. An owner's update of a role
column was refused, and with the earlier write block it succeeded. A row deleted and inserted again came
back with the defaults. The broken-off arms ran before the read-only block got its last
three `drop policy` lines, and the saving query its limit to the owner's grants. A later run ran the present
read-only block a second time.
The `quote_ident` calls of the saving query came after all these runs. With them it ran on 30 December 2026 (UTC) on plain PostgreSQL 17.12, with made-up names of a role, policies and a column that hold a hyphen, capitals and a quote. After each table block, the way back with the saved lines gave the same output of the saving query, the same policies, and the same rows of [the query that shows who made each grant](#check-that-all-of-it-is-in-force) as before. Where the grant option of the other role was revoked first, the grants that it had made did not come back.

#### Check that all of it is in force

This query only reads. Run it after `commit;`, as the table's owner.
It lists whether row level security is on, every policy on the table, and every table and column grant of
`public`, `anon` and `authenticated`. It ran on 29 December 2026 on PostgreSQL 17.12 in a container without
a network, with made-up rows, and never on Supabase itself. Each fault planted in those runs showed. A
column grant that another role had made did not show in the first form of the query, which is why it reads
`pg_attribute`:

```sql
select 1 as step, 'run as the table''s owner: '
  || case when pg_has_role(c.relowner, 'USAGE') then 'yes' else 'NO' end as found
from pg_class c
where c.oid = 'public.profiles'::regclass
union all
select 2, 'row level security: ' || case when c.relrowsecurity then 'on' else 'OFF' end
from pg_class c
where c.oid = 'public.profiles'::regclass
union all
select 3, 'table grant: ' || a.privilege_type || ' to '
  || case when a.grantee = 0 then 'public' else a.grantee::regrole::text end
  || case when a.is_grantable then ' WITH GRANT OPTION' else '' end
from pg_class c cross join lateral aclexplode(c.relacl) a
where c.oid = 'public.profiles'::regclass
  and (a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole))
union all
select 4, 'column grant: ' || a.privilege_type || ' (' || t.attname || ') to '
  || case when a.grantee = 0 then 'public' else a.grantee::regrole::text end
  || case when a.is_grantable then ' WITH GRANT OPTION' else '' end
from pg_attribute t cross join lateral aclexplode(t.attacl) a
where t.attrelid = 'public.profiles'::regclass and t.attnum > 0 and not t.attisdropped
  and (a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole))
union all
select 5, 'policy: ' || p.policyname || ', ' || p.permissive || ', ' || p.cmd || ', to '
  || (select string_agg(r::text, ' + ') from unnest(p.roles) r)
  || ', using ' || coalesce(p.qual, 'none') || ', with check ' || coalesce(p.with_check, 'none')
from pg_policies p
where p.schemaname = 'public' and p.tablename = 'profiles'
order by step, found;
```

After the **read-only block**, exactly these four lines must come back:

```text
1 | run as the table's owner: yes
2 | row level security: on
3 | table grant: SELECT to authenticated
5 | policy: own rows, PERMISSIVE, SELECT, to authenticated, using (( SELECT auth.uid() AS uid) = user_id), with check none
```

After the **write block**, exactly these eleven, with your own columns in place of `display_name`:

```text
1 | run as the table's owner: yes
2 | row level security: on
3 | table grant: DELETE to authenticated
3 | table grant: SELECT to authenticated
4 | column grant: INSERT (display_name) to authenticated
4 | column grant: INSERT (user_id) to authenticated
4 | column grant: UPDATE (display_name) to authenticated
5 | policy: delete own rows, PERMISSIVE, DELETE, to authenticated, using (( SELECT auth.uid() AS uid) = user_id), with check none
5 | policy: insert own rows, PERMISSIVE, INSERT, to authenticated, using none, with check (( SELECT auth.uid() AS uid) = user_id)
5 | policy: own rows, PERMISSIVE, SELECT, to authenticated, using (( SELECT auth.uid() AS uid) = user_id), with check none
5 | policy: update own rows, PERMISSIVE, UPDATE, to authenticated, using (( SELECT auth.uid() AS uid) = user_id), with check (( SELECT auth.uid() AS uid) = user_id)
```

In those runs each block gave exactly these lines, compared as whole lines with the order set aside. PostgreSQL prints a policy's condition in its
own way, so blanks, brackets and `AS uid` may differ, and so may the order of the lines within a step.
The comparison itself may not: `auth.uid()` equal to `user_id`, with no `or` and nothing else beside it.
If you left `delete` out of the grant and dropped its policy, both `DELETE` lines must be missing.

**Any other line, a missing line, `OFF`, `NO` or `WITH GRANT OPTION` means that the block is not in force
as printed here.** `NO` means that you ran it as another role, so run it again as the owner. A further
policy or grant is one that you must know and want. The query does not
show rights that `anon` or `authenticated` get through another role, or the rights of `service_role` and of
the owner. It does not replace the requests under [Verify](#verify). See
[`pg_class`](https://www.postgresql.org/docs/17/catalog-pg-class.html),
[`pg_policies`](https://www.postgresql.org/docs/17/view-pg-policies.html) and
[privilege inquiry functions](https://www.postgresql.org/docs/current/functions-info.html).

A line that is still there after the block can come from another role that was given a grant option: in the
runs, neither block removed what such a role had granted. The query below shows it, where `granted_by` is
who made each grant, and the line with `may_grant` `yes` and the owner in `granted_by` names the role that
was given the option.

```sql
select 'table' as where_it_is, a.privilege_type,
  case when a.grantee = 0 then 'public' else a.grantee::regrole::text end as granted_to,
  a.grantor::regrole::text as granted_by,
  case when a.is_grantable then 'yes' else 'no' end as may_grant
from pg_class c cross join lateral aclexplode(c.relacl) a
where c.oid = 'public.profiles'::regclass
  and (a.is_grantable or a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole)
    or a.grantor <> c.relowner)
union all
select 'column ' || t.attname, a.privilege_type,
  case when a.grantee = 0 then 'public' else a.grantee::regrole::text end,
  a.grantor::regrole::text,
  case when a.is_grantable then 'yes' else 'no' end
from pg_attribute t cross join lateral aclexplode(t.attacl) a
where t.attrelid = 'public.profiles'::regclass and t.attnum > 0 and not t.attisdropped
  and (a.is_grantable or a.grantee = 0 or a.grantee in ('anon'::regrole, 'authenticated'::regrole)
    or a.grantor <> (select relowner from pg_class where oid = 'public.profiles'::regclass))
order by 1, 2, 3, 4;
```

**Keep the output of this query before you take such a grant away:** the way back above does not restore a
grant that another role made. Nor does it give that role its grant option again. `cascade` below also takes away
what that role granted to any other role, such as `service_role` or one for reports, and a server that uses it then
loses its access. So the query lists every grant that the table's owner did not make. That last condition came
after the runs of 29 December 2026. On 31 December 2026 (UTC) this form ran twice on PostgreSQL 17, not Supabase, and listed the grants
that a role with a grant option had made. Then, run as the owner, `revoke grant option for all privileges on table public.profiles from
REPLACE_WITH_THAT_ROLE cascade;` removed the table grants that the role had made. A grant on a single column can stay: in our
runs it did, where the role's grant option was on the whole table. For each such `column` line, run as the owner, in one transaction, `begin;`, then
`grant update (display_name) on table public.profiles to REPLACE_WITH_THAT_ROLE with grant option;` and then
`revoke update (display_name) on table public.profiles from REPLACE_WITH_THAT_ROLE cascade;` and `commit;`, with the privilege and the column of the line.
The revoke also takes away a grant that the owner made to that role on that column. These two ran on 31 December 2026 (UTC) on
PostgreSQL 17.12, also between `begin;` and `commit;`. Then run the query again: no line may show that role in `granted_by`. If one does, this guide has no further
tested step, so treat that access as still open.

The UPDATE policy checks both the existing row and its proposed replacement, preventing a caller
from taking another user's row or changing ownership away from themselves. For roles subject
to RLS, UPDATE also needs applicable SELECT (or ALL) policies when it reads table columns,
for example in WHERE, RETURNING, or a SET expression. Data API updates that filter on existing
rows therefore need the SELECT policy too. See
[PostgreSQL CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html) and
[operation-specific RLS policies](https://supabase.com/docs/guides/database/postgres/row-level-security).
On 29 December 2026, on PostgreSQL 17.12 with the write block, a signed-in user's change of `user_id` was
refused with `42501: permission denied for table profiles`, and by the row security policy when a grant on
that column was added for the test. Their update of another user's row reported `UPDATE 0`, their delete
of it `DELETE 0`, and an insert with another user's id was refused by the policy.

`public` is exposed by default. Restrict **Exposed schemas** to the schemas intended for client
access, or use a dedicated `api` schema and keep internal tables and helpers outside it. Grant
schema usage and object privileges deliberately; changing schemas is not a substitute for RLS.
See [custom API schemas](https://supabase.com/docs/guides/api/using-custom-schemas).

If the application does not use the Data API, turn **Enable Data API** off in the Dashboard's
Data API integration settings. This closes its generated REST endpoints regardless of table
policies. It does not disable every other Supabase service. See
[disabling the Data API](https://supabase.com/docs/guides/api/securing-your-api).

### 2. Separate client keys, server keys, and JWT signing keys

Use `sb_publishable_...` keys in clients. With no signed-in session, a publishable key uses the
`anon` role; with a signed-in user's session, requests use `authenticated`.
Keep `sb_secret_...` keys only in trusted backends: they resolve to `service_role`, which has
`BYPASSRLS`. The legacy `service_role` key likewise bypasses RLS; it is a server-only secret that
must never reach the client bundle or the repository. Browser rejection of a secret key does
not make a leaked key safe: another client can use it. After a leak, end the key as this step says, then
work through [the list at the end of this step](#after-a-leaked-server-key). See
[API keys](https://supabase.com/docs/guides/getting-started/api-keys).

Creating replacement publishable and secret keys does **not** disable legacy keys. Supabase's pages
give early 2027 for the deprecation of the legacy `anon` and `service_role` keys (checked December
2026), so plan the move now. A client that still sends a legacy key stops working when you
deactivate it. Migrate every consumer, confirm it uses the replacement, then explicitly deactivate
the legacy keys in Settings > API Keys. That step can be reversed there, so it does not finish off
a leaked key. For a compromised secret key, replace it in the trusted consumers and
delete the compromised key. Fix the exposure as well as retiring the credential. Once the key is dead,
work through [the list after a leaked server key](#after-a-leaked-server-key). It also ends the sessions of all users. See
[key migration](https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys).

**After a leak of a legacy key**, deactivation is not enough. Both legacy keys are also JSON Web
Tokens signed by the legacy JWT secret, and trust in them ends only when that secret is revoked.
The rotation and revocation end more than the leaked key, so read this first:

- Both legacy keys end together, the public `anon` key too. Supabase requires both to be disabled
  before the revocation, so move every client off them first.
- User access tokens signed with that secret end, so active users whose token was not renewed are
  signed out.
- **Do not count on it to end Storage signed URLs.** Supabase's page on JWT signing keys says both: it
  names some pre-signed URLs among what the legacy secret signs, and it says that Storage signs them
  with a separate key. The Storage page says that they stay valid until they expire. To end them sooner,
  rotate and then revoke the [URL signing key](https://supabase.com/docs/guides/storage/security/signing-keys),
  as point 4 of [the list](#after-a-leaked-server-key) says (not run).
- Your own code or Edge Functions that check every token against that secret can break as soon as
  you rotate.

Then open the JWT signing keys page. Use **Migrate JWT secret** if the project has not done so, and
**Rotate keys**. Deactivate both legacy keys, then revoke the legacy secret, which is now listed as
previously used. With a token life of 1 hour, Supabase advises waiting at least 1 hour and 15
minutes before the revocation, so that active users stay signed in. In an active incident, do not
wait for that: the leaked key stays trusted until the revocation, so revoke as soon as you can and
accept the sign-outs. Supabase throttles most changes of a key's state for about 5 minutes, so the
revocation may have to wait that long after the rotation. A revoked
key can be moved back to standby, so never do that with a leaked one. This guide has not tried any
of this live, nor whether the gateway still accepts a deactivated legacy key as a Bearer token.
Once the legacy secret is revoked, work through [the list after a leaked server key](#after-a-leaked-server-key).
See [JWT signing keys](https://supabase.com/docs/guides/auth/signing-keys).

**After either kind of leak, once the key is dead,** work through [the list at the end of this step](#after-a-leaked-server-key).
Ending the key does not end the sessions that its holder made, and it does not undo what they changed.
Supabase's [page on sessions](https://supabase.com/docs/guides/auth/sessions) says that refresh tokens never
expire, so such a session can go on. An access token already issued works until it expires, by default after
an hour, unless the key that signed it is revoked. The list closes the app, ends the sessions of all users
and looks for changes, three times in all (guide advice, not run).

JWT signing keys have a separate lifecycle. **Rotate keys** changes the key used to sign new
JWTs; the previous key remains trusted until it is revoked. Plan revocation and verifier-cache
propagation explicitly. API-key replacement is not evidence that an old JWT signing key has
lost trust. See [JWT signing keys](https://supabase.com/docs/guides/auth/signing-keys).

#### After a leaked server key

Work through the four stages in order. Start again at A at most twice. After that, keep the app closed and ask Supabase support. None of the steps was run on Supabase. You cannot see a changed password, a link already made or a token that still runs. So "found nothing" does not mean that nothing happened, and no list can prove that the key's holder is out.

Some points name the Auth server v2.201.0. They rest on [its source code](https://github.com/supabase/auth/tree/v2.201.0), which was read and not run. Whether the hosted service does the same was not checked.

**A. Now.** If you come back here from C or D, keep your first copies and notes: save only what you newly find.

1. **End the key**, as said above in this step. While it works, its holder can undo each later point.
2. **Close the app until D is clean**, or at least its admin functions.
   - Taking the website down is not enough: the holder can call the project directly.
   - For each table, do points 1 to 5 at the [start of this part](#supabase). For each view, run the saving query of [step 1](#1-restrict-the-data-api-grants-and-rows) with the view's name and keep its `grant` lines. Then revoke, as [step 3](#3-check-views-and-privileged-functions) says.
   - `SECURITY DEFINER` functions: [Verify step 2](#2-test-views-functions-and-indirect-access) lists them. First write down what `has_function_privilege` returns for `anon`, `authenticated`, `service_role` and each role of your own. Then take `execute` away, as step 3 says.
   - Storage: save its policies as [step 4](#4-authorize-storage-separately) says, then drop them. By this guide's reasoning, clients then reach no private file. A public bucket still serves its files.
   - Realtime: turn **Enable Realtime service** off in [Realtime Settings](https://supabase.com/docs/guides/realtime/settings). That disconnects all clients and rejects new ones. If you leave it on, a connection without a signed-in user can last [24 hours](https://supabase.com/docs/guides/getting-started/api-keys).
   - Your own servers that act for users: take them down. Policies do not bind a server key.
   - Edge Functions that act for users: keep their source at hand. Take them down, or [deploy](https://supabase.com/docs/guides/functions/deploy) a version that refuses every request.
   - **End all sessions once now**, as point 8 says.
   - Sign-in stays reachable. If you cannot close the rest, by this guide's reasoning the holder can act as any user, admins too, until the second wait is over.
3. **Replace other secrets.** Both `service_role` and `sb_secret_...` keys [bypass the policies](https://supabase.com/docs/guides/getting-started/api-keys), so treat rows, files and user records as read. Replace every key, password and token of other services that was stored there. Do the same for Vault secrets and the client secrets of custom sign-in providers: this guide does not know whether the key reads them.
4. **Remove what was added.** Save each thing before you delete or change it.
   - In the schemas `auth` and `storage`, change only what a point here names. Supabase [manages tables such as `auth.users`](https://supabase.com/docs/guides/auth/managing-user-data). That this holds for `storage` too is this guide's assessment.
   - Signed URLs, for download and [upload](https://supabase.com/docs/reference/javascript/storage-from-createsigneduploadurl): on the **URL Signing Keys** page, [rotate the key, then revoke the previous one](https://supabase.com/docs/guides/storage/security/signing-keys). Rotation alone ends none. Your own signed URLs end too. Never move the revoked key back to standby.
   - The CDN can still serve a signed URL that was used before. So [purge its cache](https://supabase.com/docs/guides/storage/security/signing-keys) for those files or buckets.
   - Delete files that the holder added.
   - Buckets made public: find them with [`listBuckets`](https://supabase.com/docs/reference/javascript/storage-listbuckets), and close them with [`updateBucket`](https://supabase.com/docs/reference/javascript/storage-updatebucket) and `public: false`.
   - Users: go through all pages of [`listUsers`](https://supabase.com/docs/reference/javascript/auth-admin-listusers). Where anyone can sign up, an unknown user is not foreign for that alone: look first at those with a role.
   - [Delete](https://supabase.com/docs/reference/javascript/auth-admin-deleteuser) foreign users, [their files first](https://supabase.com/docs/guides/auth/managing-user-data). Rows tied to them with `on delete cascade` go too: [step 6](#6-limit-registration-and-enforce-mfa) lists those tables.
   - By this guide's reasoning, the key cannot make grants, functions or [webhooks](https://supabase.com/docs/guides/database/webhooks), unless a function of yours runs SQL. Still look: the [check query of step 1](#check-that-all-of-it-is-in-force) shows grants and policies, and [Verify step 2](#2-test-views-functions-and-indirect-access) shows functions.
   - A webhook is a trigger on a table: look for triggers that you did not make. This guide has no query for them.
   - Compare the Edge Functions of the project with your source.
   - If a function of yours runs SQL, look also for database roles that can log in and for `cron` jobs that you did not make. Supabase has some of its own: if you are unsure, change nothing and ask its support.
5. **Look for added ways to sign in**, also those that your app does not use.
   - Custom providers: `supabase.auth.admin.customProviders.listProviders()`. [Delete](https://supabase.com/docs/guides/auth/custom-oauth-providers) foreign ones. Compare the addresses in your own ones.
   - SAML connections (single sign-on): in the code of [Auth server v2.201.0](https://github.com/supabase/auth/blob/v2.201.0/internal/api/api.go#L416-L426), a server key can add, change and remove them. Remove foreign ones, and compare the addresses in your own ones. This guide has no checked command: look in the help of the Supabase CLI, or ask Supabase support.
   - OAuth clients: `supabase.auth.admin.oauth.listClients()`, also without the [OAuth server](https://supabase.com/docs/guides/auth/oauth-server/getting-started). Look for a way to delete foreign ones under **Authentication > OAuth Apps**. The page shows no deletion, so ask Supabase support if you find none (not checked). Compare the redirect addresses of your own.
   - Linked identities: read the table `auth.identities` in the [SQL editor](https://supabase.com/docs/guides/auth/managing-user-data). Ask the user about each one that does not fit, admins first.
   - If one is foreign, or nobody answers, note the user and block them at once: set `ban_duration` to [`'876000h'`](https://supabase.com/docs/reference/javascript/auth-admin-updateuserbyid), 100 years, with `updateUserById`. A [ban ends no session](https://supabase.com/docs/guides/auth/managing-user-data): point 8 does.
6. **Set values right, for all users.** Send no mail before D.
   - Compare email addresses, phone numbers, bans, `app_metadata` and `user_metadata` with your own record, such as an export or backup from before the leak, admins first. Without one, ask at least each admin. Correct them with [`updateUserById`](https://supabase.com/docs/reference/javascript/auth-admin-updateuserbyid). Do not delete a user for a changed value.
   - To lift a ban that you did not set, set `ban_duration` to `'none'`. This value was read in the code of [Auth server v2.201.0](https://github.com/supabase/auth/blob/v2.201.0/internal/api/admin.go#L222-L230): try it on a test user first.
   - Second factors: [`listFactors`](https://supabase.com/docs/reference/javascript/auth-admin-listfactors) for each user. [Delete](https://supabase.com/docs/reference/javascript/auth-admin-deletefactor) those that the user does not know. Whoever lost one enrols again after D.
   - Compare roles, plans and other row values with a [backup](https://supabase.com/docs/guides/platform/backups) from before the leak, which holds no Storage files. If you have none, check at least each role and plan by hand.
7. **Set a random password for every user**, admins first, with `updateUserById`, if sign-in with a password is on.
   - Write down the one for each new admin account.
   - By this guide's reasoning, the key could [add a password](https://supabase.com/docs/guides/auth/auth-identity-linking) to any user, whichever way they sign in.
   - A [reset](https://supabase.com/docs/guides/auth/passwords) goes by mail. Users without an address need another way back first, such as a [code by SMS](https://supabase.com/docs/guides/auth/phone-login).
   - [Audit logs](https://supabase.com/docs/guides/auth/audit-logs) list password changes. The page does not say how it lists one made with a server key.
8. **End all sessions**: in the SQL editor, delete every row of the table `auth.sessions`, but not the table itself.
   - A sign-out [removes the sessions](https://supabase.com/docs/guides/auth/sessions) from the database and [destroys their refresh tokens](https://supabase.com/docs/guides/auth/signout). By this guide's reasoning, deleting these rows does the same.
   - In the code of [Auth server v2.201.0](https://github.com/supabase/auth/blob/v2.201.0/internal/models/refresh_token.go#L186-L199), the refresh tokens go with the rows, those of OAuth clients too.
   - [Anonymous users](https://supabase.com/docs/guides/auth/auth-anonymous) lose their account when they are signed out.

**B. Wait 1 hour** after point 8, with the app closed. [Links and codes](https://supabase.com/docs/guides/auth/auth-email-passwordless) that the holder made last that long by default. If **Email OTP expiration** is longer, wait that long.

**C. Once more.** Do points 4 to 8 again.

- A new provider, SAML connection, OAuth client, grant, function, trigger, database role or `cron` job: the holder still has a way in. Start again at A.
- A new or changed user, row or file: set it right and go on.
- If you found no way in, make a new account for each admin, with another address, and give it the role. If your policies or code name an admin by address or ID, put the new one into your source now. Take the role from the old one. Move what belongs to the old account to the new one: save it first, then change the old user ID in rows and documents, and upload files again under the new path. Do not change the table `storage.objects` by SQL. By this guide's reasoning, a linked identity or a passkey that you missed could still open the old one. After a restart, keep the new account if nothing in it changed.

Then **wait 2 more hours**, still closed. By this guide's reasoning, the lives add up. An [access token](https://supabase.com/docs/guides/auth/sessions) renewed just before C lasts 1 hour, and a link asked for in its last minute 1 more. With other settings, wait your JWT expiry plus **Email OTP expiration**.

**D. Look again.**

- First note who is banned already: `select id, banned_until from auth.users where banned_until > now();` (column from Auth server v2.201.0). After a restart, keep the first such note.
- Then block every user but the new admin accounts, as point 5 says, through all pages of `listUsers`. By this guide's reasoning, a way in that you missed then opens no account.
- Keep the bans until a point below, also after a restart. Test with a new admin account.
- Look at each session in `auth.sessions` that was made after C. Its [`ip` column](https://supabase.com/docs/guides/auth/audit-logs) shows the IP address. Tell the user the time and that address and ask if it was them, but not by mail.
  - Theirs: go on.
  - Not theirs: note the user and start again at A.
  - Unclear, or no answer: note the user and go on.
- Do points 4 to 8 a third time. Judge what you find as in C.
- Wait once more as long as after C, still closed. Then look at the sessions again. If a blocked user signed in after point 8, keep the app closed and ask Supabase support.
- Check that no unknown user has a role.
- Lift the bans, as point 6 says. Keep those of the old admin accounts, of users banned before, and of users noted for a sign-in or an identity (see the list below). Write to those noted for a sign-in at an address from your own record. Once you reach one, do points 6 to 8 for them, then lift the ban.
- Read each saved line, and put back only grants and policies that you know. In a policy that names an old admin by address or ID, put the new one in first. Leave out a line that disables row level security: such a table needs policies first, as [step 1](#1-restrict-the-data-api-grants-and-rows) says.
- Give `execute` back only to roles that you wrote down and that need it, as [step 3](#3-check-views-and-privileged-functions) shows.
- Start your own servers, deploy the Edge Functions from your own source and turn Realtime on. That opens the app.
- Set up your own SMTP server. Without one, Supabase [refuses mail](https://supabase.com/docs/guides/auth/auth-smtp) to addresses outside your project's team. If you set it up in the Dashboard, the limit starts at 30 emails per hour: raise it if you need more.
- Only then have users set a password in your app. The link lasts [1 hour](https://supabase.com/docs/guides/auth/auth-email-passwordless) by default.

**What no step ends or shows:**

- A changed address or phone number that you have no record of: a reset, link or code then goes to the holder.
- A linked identity. This guide found no admin method to remove one. The account stays open to the holder until the signed-in user [unlinks it](https://supabase.com/docs/guides/auth/auth-identity-linking), which needs a second identity. Once you reach the blocked user, lift the ban. They unlink at once, and you do points 7 and 8 again for them.
- A passkey that the holder added, if your project has passkeys on. The page on [audit logs](https://supabase.com/docs/guides/auth/audit-logs) names them. This guide has no checked step to find or remove one. By this guide's reasoning, a passkey outlives a new password.
- A user that the holder made and that looks like any other.
- A copy of data that the holder took, or one in a CDN cache that was not purged.

### 3. Check views and privileged functions

A view checks underlying relations with **its owner's** privileges by default and applies the
owner's row-level security policies rather than the caller's. On Supabase a view is typically
created by the `postgres` user, so it can disclose rows hidden by the caller's table policies.
That requires a reachable schema, suitable grants, and a view query and owner privileges that
permit the disclosure; possession of an `anon` key alone does not guarantee it. See
[PostgreSQL view security](https://www.postgresql.org/docs/current/sql-createview.html) and
[Supabase RLS and views](https://supabase.com/docs/guides/database/postgres/row-level-security).

On PostgreSQL 15 and later, make every API-exposed view apply the caller's policies instead. **On a
running app this cuts callers off at once**: a caller without a grant on the tables below the view
loses the view, and other callers lose the rows that their policies hide. A grant or a policy that you
add for the view also opens the table itself through the API. A column grant does not narrow a grant on the whole table. So first take `select` on the table away from `public` and from the role, then grant columns, in one transaction. That revoke also ends column grants already given to them, so name in the `grant` the columns that all views of that role use on the table. Skip this block for a role that has `select` on the table on purpose, as `authenticated` has after step 1. Otherwise name also each column that the app reads from the table itself. A second run of a block of step 1 ends them too, so run this again after it. Save first what is there with the saving query of step 1:

If you granted `select` on the whole table to `anon` or `public` for an earlier form of this step, run this block now. Put your own table, columns and role in place of `public.profiles`, `user_id` and `anon` first. Leave `authenticated` its right on the whole table only if the table's policies show it nothing but its own rows.

```sql
begin;
revoke select on table public.profiles from public, anon;
grant select (user_id) on public.profiles to anon;
commit;
```

A role that read through `public` loses the table, and `anon` keeps only the listed columns. These statements ran on 31 December 2026 (UTC) on plain PostgreSQL 17.12, not on Supabase, also with 2 views on one table and a role that read through `public`. Then add a policy for only the rows that those callers may read.
Keep row level security on, and check that no wider grant on the table is left. Do not convert a view whose rows its callers
may not read in the table itself: move it out of the exposed schemas, or revoke all rights of `public`, `anon` and
`authenticated` on it, as said further down in this step, until that is settled. For a view that exists already, save its options and its query:

```sql
select reloptions, pg_get_viewdef(oid) as view_query
from pg_class
where oid = 'public.REPLACE_WITH_VIEW_NAME'::regclass;
```

Write the setting into the view's own definition, with your own query in place of this one. Put every
other option that the query above printed inside `with ( ... )` too, or it is lost:

```sql
create or replace view public.REPLACE_WITH_VIEW_NAME
with (security_invoker = true)
as select user_id from public.profiles;
```

The reason is the next migration. `CREATE OR REPLACE VIEW` replaces the view's `WITH ( ... )`
parameters along with its query, so a later definition without the setting removes it, and the
owner's policies apply again without a warning. For a view that exists already, set it now and
also add it to the definition in your migrations:

```sql
alter view public.REPLACE_WITH_VIEW_NAME set (security_invoker = true);
```

Each of the two is a single statement, and a second run gives the same result. The way back after the
second one is this line. It also brings back the rows that the setting hid. Take back the grant and the policy that you added on the table for this view too, and give back the table and column grants that you saved:

```sql
alter view public.REPLACE_WITH_VIEW_NAME reset (security_invoker);
```

After the first one, the way back is the same statement with the saved query and options.

After each migration, run both queries in Verify step 2. The settings check sees only the names that
you give it; the list query finds the views, tables and functions that you did not name. The pages
cited here describe this option for views and do not say how a materialized view behaves, so keep a
materialized view out of exposed schemas or give the client roles no grant on it. See
[`CREATE VIEW`](https://www.postgresql.org/docs/current/sql-createview.html),
[`ALTER VIEW`](https://www.postgresql.org/docs/current/sql-alterview.html) and the
[PostgreSQL 15 release notes](https://www.postgresql.org/docs/release/15.0/).

PostgreSQL 14 and earlier have no `security_invoker`, and the PostgreSQL project lists 14 as
unsupported. The way out is an upgrade to Postgres 17, the newest version Supabase's [upgrading page](https://supabase.com/docs/guides/platform/upgrading) documents
when checked in December 2026. That page names these losses, so plan for them before you start. This
list is not complete, so read the page itself too:

- **Data:** take a `pg_dump` first. It does not hold the roles, their passwords or the files in Storage, so save those separately. For a larger database, make sure that the Backups page in the
  Dashboard holds a recent backup.
- **Downtime:** the project goes offline, and the database and its services are unavailable until
  the upgrade ends.
- **Roles with an md5 password:** the upgrade moves only Supabase's own roles to `scram-sha-256`.
  A custom role with an md5 password cannot connect afterwards until you set its password again.
- **Extensions:** deprecated or unsupported extensions must be dropped first, and data that depends
  on them backed up. For Postgres 17 the page names `plcoffee`, `plls`, `plv8`, `timescaledb` and
  `pgjwt`.
- **Replicas and slots:** delete read replicas first and create them again afterwards. Logical
  replication slots must be dropped.
- **Data types:** by that page, `pg_upgrade` does not support databases with `reg*` data types that
  reference system OIDs, or with the `aclitem` data type in a project older than Postgres 16. Change
  that data so that it does not use those types before the upgrade.
- **`pg_cron` history:** `pg_cron` does not clean up historical records, so `cron.job_run_details`
  can be extremely large. The page says to clean unnecessary records from it before an upgrade.
- **Some encrypted values:** a value that a `pgcrypto` PGP function wrote with a cipher that the
  server's OpenSSL lacks fails to decrypt by default. The default cipher is not affected.
- **`ltree` indexes:** in a database with a multibyte encoding such as UTF-8, or with a collation
  provider other than libc, such an index can miss rows until it is rebuilt.
- **GraphQL introspection:** it is off by default from `pg_graphql` 1.6.0 on, so tools that need it
  fail until you enable it.

If the upgrade fails, the page says, the original database comes back online. A new project filled with
`pg_dump` and `pg_restore` by hand is no simple way around the upgrade: it has a Vault root key of its
own and cannot decrypt the old Vault secrets until you copy the old project's root key to it. See
[Vault](https://supabase.com/docs/guides/database/vault).

Then upgrade the project and apply the view settings above. Until then an API-exposed view can
return, and a simple view can write, rows that the caller's table policies hide.

A simple view is automatically updatable, so when you take access to a view away, revoking only
`select` is not enough: `insert`, `update` and `delete` can still write through the owner and
bypass the table's RLS. Revoking from `anon` and `authenticated` alone is not enough either,
because both roles keep any access they inherit from `PUBLIC`. On any supported Postgres release, run `REVOKE` as the view's owner: revoke
ALL from `public`, `anon` and `authenticated`. Then confirm that
`has_table_privilege('anon', 'public.REPLACE_WITH_VIEW_NAME', 'select, insert, update, delete')`
and
`has_any_column_privilege('anon', 'public.REPLACE_WITH_VIEW_NAME', 'select, insert, update')`
both return `f`, and that both do so again with `'authenticated'` in place of `'anon'`. The second
function also sees a grant on a single column, which the first is not documented to report. This
guide ran that column check on 29 December 2026 on plain PostgreSQL 17.12, with the roles made by
hand, not on Supabase. A comma-separated check returns true if any listed privilege
remains, so a result of `t` means another grant or role still gives access. See
[`REVOKE`](https://www.postgresql.org/docs/current/sql-revoke.html) and
[privilege inquiry functions](https://www.postgresql.org/docs/current/functions-info.html).
You can also keep a view in a schema that the API does not expose.

Prefer `SECURITY INVOKER` for functions. A `SECURITY DEFINER` function likewise runs as its owner
and can return rows RLS would hide. Supabase's rule is never to create one in a schema that is listed
under Exposed schemas, because the Data API can call it there with its owner's privileges. So keep
yours in a schema that is not exposed, such as `private` in the example below. See
[Supabase RLS and definer functions](https://supabase.com/docs/guides/database/postgres/row-level-security).

Revoke execution on one that is still in an exposed schema. **This stops every caller at once, also a
policy that calls the function**, so grant execution back to each role whose policies need it:

```sql
revoke execute on function public.REPLACE_WITH_FUNCTION_NAME from public, anon, authenticated;
```

Run it as the function's owner: by this guide's assessment, another role's revoke can end with only a warning. Then check that `has_function_privilege` returns `f` for `anon` and for `authenticated`, unless you granted one of them on purpose. Include the argument types where the function name is overloaded. Where DEFINER is necessary,
write `set search_path = ''` into the definition itself, schema-qualify every referenced relation
and helper, and enforce caller authorization inside the function, including MFA where required. An
empty search path does not supply authorization. This example takes one UUID argument and sets the
privileges in the same transaction; put your own name, body and caller check in, and leave `private`
out of Exposed schemas:

```sql
begin;

create schema if not exists private;

create or replace function private.REPLACE_WITH_FUNCTION_NAME(profile_owner uuid)
returns boolean
language sql
security definer
set search_path = ''
stable
as $$
  select exists (
    select 1 from public.profiles
    where user_id = profile_owner and user_id = (select auth.uid())
  )
$$;

revoke execute on function private.REPLACE_WITH_FUNCTION_NAME(uuid)
  from public, anon, authenticated;
grant usage on schema private to authenticated;
grant execute on function private.REPLACE_WITH_FUNCTION_NAME(uuid)
  to authenticated;

commit;
```

The setting belongs there because `CREATE OR REPLACE FUNCTION` keeps only the owner and the
permissions and assigns every other property anew. A later definition without the line removes the
fixed search path, without a warning. After each migration, run both queries in Verify step 2.
See [database functions](https://supabase.com/docs/guides/database/functions).

For an existing function with one UUID argument, the settings and selective grant take the shape
below; also add the setting to the definition in your migrations. Substitute its actual signature,
and grant execution only after reviewing its body. **An empty search path breaks a body that names a
table or function without its schema**, so qualify those names first. In the grant, name every role
that calls the function, itself or through a policy:

```sql
begin;

alter function public.REPLACE_WITH_FUNCTION_NAME(uuid) set search_path = '';
revoke execute on function public.REPLACE_WITH_FUNCTION_NAME(uuid)
  from public, anon, authenticated;
grant execute on function public.REPLACE_WITH_FUNCTION_NAME(uuid)
  to authenticated;

commit;
```

New PostgreSQL functions normally grant execution to `PUBLIC`. Create privileged functions and
set their privileges in the same transaction. Changing the defaults has a cost: a row-level
security policy that calls a function created afterwards fails until the calling role may execute
it, so grant execute on each helper that your policies call. To change future defaults for
functions created by `postgres`, remove the global PUBLIC grant and any schema-specific API-role
defaults:

```sql
alter default privileges for role postgres
  revoke execute on functions from public;

alter default privileges for role postgres in schema public
  revoke execute on functions from anon, authenticated;
```

Repeat for the actual function-creating roles and relevant schemas. Defaults do not change
existing functions; a schema-scoped revocation cannot cancel a global default grant.
See [default privileges and policy helpers](https://supabase.com/docs/guides/api/securing-your-api),
[`CREATE FUNCTION`](https://www.postgresql.org/docs/current/sql-createfunction.html),
[`ALTER FUNCTION`](https://www.postgresql.org/docs/current/sql-alterfunction.html), and
[`ALTER DEFAULT PRIVILEGES`](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html).

Audit API-callable wrappers around `http`, `net.http_get`, and `net.http_post`. Revoke execution
from `PUBLIC`, `anon`, and `authenticated` on unneeded entry points, using each installed
signature. Where needed, constrain callers, destinations, and transmitted data. The documented
ability to issue outbound requests implies a possible SSRF or data-exfiltration path if an
exposed wrapper accepts attacker-controlled destinations or forwards privileged data; enabling
an extension alone is not proof of an exploitable endpoint. See
[`http`](https://supabase.com/docs/guides/database/extensions/http) and
[`pg_net`](https://supabase.com/docs/guides/database/extensions/pg_net).

Restrict `vault.decrypted_secrets` and every DEFINER function that reads it:

```sql
revoke all privileges on table vault.decrypted_secrets from public, anon, authenticated;
```

The pages cited here do not name this view's owner, and a role that is not the owner revokes only
privileges for which it holds the grant option. This guide does not know whether the `postgres` role
of a Supabase project can revoke here. So do not take the statement's success as proof: check
`has_table_privilege` and `has_any_column_privilege` for both API roles, as in Verify step 2, because
the first does not show a grant on a single column. A result of `t` from either means that
access remains. See [`REVOKE`](https://www.postgresql.org/docs/current/sql-revoke.html).

The run of 29 December 2026 used a made-up view of that name, so Vault itself was not tried.

Keep Vault outside exposed schemas and review indirect access through views and functions.
Vault decrypts values through this view; encryption at rest does not prevent an authorized
query or privileged wrapper from disclosing plaintext through an API. See
[Vault](https://supabase.com/docs/guides/database/vault).

### 4. Authorize Storage separately

Keep sensitive buckets **Private**. Private downloads require authorized access or a deliberately
issued, time-limited signed URL. A **Public** bucket bypasses retrieval checks for anyone with the
asset URL; upload, delete, move, and copy operations still undergo access checks. See
[bucket access models](https://supabase.com/docs/guides/storage/buckets/fundamentals).

Application-table policies do not secure Storage objects. Define policies on `storage.objects`,
constrained by both `bucket_id` and the caller's path or ownership. For a private bucket whose
object names begin with the owner's UUID, use these policies. The block replaces a policy of the same name on that
table, so save the old ones first with `select * from pg_policies where schemaname = 'storage' and tablename = 'objects';`.
That prints rows, not statements. For statements, also run the [saving query of step 1](#1-restrict-the-data-api-grants-and-rows)
with `storage.objects` in place of `public.profiles` everywhere. In its last `where`, put `'storage'` in place of `'public'` and
`'objects'` in place of `'profiles'`. Leave every other `'public'` as it is: there it names a role. Keep only the lines whose
`step` is `4` (not run).
The way back is `drop policy` for each of the two names, then your saved policies.

```sql
begin;
drop policy if exists "read own files" on storage.objects;
create policy "read own files"
on storage.objects for select
to authenticated
using (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

drop policy if exists "upload own files" on storage.objects;
create policy "upload own files"
on storage.objects for insert
to authenticated
with check (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);
commit;
```

See [Storage helpers](https://supabase.com/docs/guides/storage/schema/helper-functions) and
[Storage access control](https://supabase.com/docs/guides/storage/security/access-control).

Upload needs INSERT. Upsert additionally needs SELECT and UPDATE policies. If overwrites are
intended, give UPDATE both `USING` and `WITH CHECK` with the same bucket and owner-path condition;
add DELETE only if intended. Remove broader existing policies that would admit other users.
The example above deliberately does not permit overwrites or deletion.

### 5. Require private Realtime channels

At the time of writing, **Allow public access to channels** is enabled by default. Any change saved
in Realtime Settings disconnects all connected clients, and once public access is off, a client that
does not set `config.private` to `true` is rejected. Without policies on `realtime.messages`, clients
then connect but receive no messages. So keep this order: create the policies below, set
`config.private` on the clients, and only then disable public access in Realtime Settings. A client's
private flag alone does not disable public channels for the project. See
[Realtime settings](https://supabase.com/docs/guides/realtime/settings).

For channels named `user:` followed by the authenticated user's UUID:

```javascript
const channel = supabase.channel('user:REPLACE_WITH_AUTHENTICATED_USER_ID', {
  config: { private: true }
});
```

Authorize receiving and sending separately on `realtime.messages`, checking both the topic and
the message extension. The block replaces a policy of the same name on that
table, so save the old ones first with `select * from pg_policies where schemaname = 'realtime' and tablename = 'messages';`.
That prints rows, not statements. For statements, also run the [saving query of step 1](#1-restrict-the-data-api-grants-and-rows)
with `realtime.messages` in place of `public.profiles` everywhere. In its last `where`, put `'realtime'` in place of `'public'` and
`'messages'` in place of `'profiles'`. Leave every other `'public'` as it is: there it names a role. Keep only the lines whose
`step` is `4` (not run).
The way back is `drop policy` for each of the two names, then your saved policies.

```sql
begin;
drop policy if exists "receive own channel" on realtime.messages;
create policy "receive own channel"
on realtime.messages for select
to authenticated
using (
  (select realtime.topic()) = 'user:' || (select auth.uid())::text
  and extension in ('broadcast', 'presence')
);

drop policy if exists "send own channel" on realtime.messages;
create policy "send own channel"
on realtime.messages for insert
to authenticated
with check (
  (select realtime.topic()) = 'user:' || (select auth.uid())::text
  and extension in ('broadcast', 'presence')
);
commit;
```

These policies govern Broadcast and Presence; replace the ownership expression with an explicit
membership check for shared rooms. See
[Realtime authorization](https://supabase.com/docs/guides/realtime/authorization).

Postgres Changes uses source-table authorization. Private-channel policies are not a universal
Realtime filter. Test that subscription path separately; in particular, the documented DELETE
event limitations differ from normal row reads. See
[Postgres Changes security and limitations](https://supabase.com/docs/guides/realtime/postgres-changes).

### 6. Limit registration and enforce MFA

For invite-only projects, disable **Allow new users to sign up**. Disable **Allow anonymous
sign-ins** and unused providers unless the application deliberately needs them. Anonymous users
hold the `authenticated` role, so every policy written `to authenticated` admits them too. Inspect
the hosted project's settings rather than assuming a universal hosted default. See
[Auth configuration](https://supabase.com/docs/guides/auth/general-configuration) and
[anonymous sign-ins](https://supabase.com/docs/guides/auth/auth-anonymous). Accounts made before you closed this stay: go through the list of users. A [deleted user's access token](https://supabase.com/docs/guides/auth/managing-user-data) works until it expires, and a user who owns files in Storage cannot be deleted: delete those files or give them another owner first. A deletion cannot be taken back, and rows that refer to a user with [`on delete cascade`](https://supabase.com/docs/guides/auth/managing-user-data) go with it. So first save your data, and list those foreign keys with this query, which changes nothing:

```sql
with recursive gone(rel) as (
  select 'auth.users'::regclass
  union
  select c.conrelid::regclass from pg_constraint c join gone on c.confrelid = gone.rel
  where c.contype = 'f' and c.confdeltype = 'c'
)
select c.conrelid::regclass as rows_go_from, c.confrelid::regclass as with_rows_of, c.conname
from pg_constraint c join gone on c.confrelid = gone.rel
where c.contype = 'f' and c.confdeltype = 'c'
order by c.conrelid::regclass::text, c.conname;
```

It lists tables of Auth itself too, and it does not see what a trigger deletes, nor the `set null` and `set default` keys, whose rows stay and lose their owner. In an invite-only project remove each account that you did not invite and did not make yourself. In any other project remove those that should not be there, and remove anonymous users only where you have just switched that sign-in off and need none of them.

For CLI-managed local configuration in `supabase/config.toml`:

```toml
[auth]
enable_signup = false
enable_anonymous_sign_ins = false
```

At the time of writing, the CLI defaults are `true` and `false`, respectively. Editing this local
file is not evidence that hosted settings changed. See
[the CLI configuration reference](https://supabase.com/docs/guides/local-development/cli/config).

Supabase Auth supports MFA, with TOTP on every plan at the time of writing. Enrolment alone
changes nothing about table authorization: enforce it in your policies by requiring the `aal2`
assurance level, so a session that has not completed the second factor cannot read protected
rows. See [mfa.md](mfa.md),
[TOTP availability](https://supabase.com/docs/guides/auth/auth-mfa/totp), and
[MFA enforcement](https://supabase.com/docs/guides/auth/auth-mfa).

Enrol your users first: from the moment this policy lands, every session without a completed second
factor loses access to the table's rows, and so does every user who has not enrolled.

```sql
begin;
drop policy if exists "mfa required" on public.profiles;
create policy "mfa required"
on public.profiles as restrictive
to authenticated
using ((select auth.jwt()->>'aal') = 'aal2')
with check ((select auth.jwt()->>'aal') = 'aal2');
commit;
```

The way back is `drop policy "mfa required" on public.profiles;`, which ends the MFA requirement for that table. Keep the applicable permissive ownership policies alongside this restrictive policy. It narrows
their permissions; it does not grant access itself. Repeat the assurance requirement on other
protected surfaces where needed. See
[restrictive policies](https://www.postgresql.org/docs/current/sql-createpolicy.html). The block replaces a policy of that name on the table.

### 7. Authorize Edge Functions before privileged work

[Edge Functions](https://supabase.com/docs/guides/functions) expose server-side handlers.
At the time of writing, platform JWT verification is configured per function and enabled by
default (`verify_jwt = true`). Deploying with `supabase functions deploy --no-verify-jwt`
disables that check, as commonly needed for external webhooks. The handler MUST then
authenticate and authorize callers itself before protected work, for example by verifying
the provider's webhook signature. See the
[deployment CLI reference](https://supabase.com/docs/reference/cli/supabase-functions-deploy)
and [function authentication](https://supabase.com/docs/guides/functions/auth).

Even with JWT verification enabled, authorize the verified caller for the requested resource
and operation. Passing the platform check alone does not establish user authorization. Supabase's
pages disagree on whether a new API key passes that check. The
[headers page](https://supabase.com/docs/guides/functions/auth-headers) and the
[API keys page](https://supabase.com/docs/guides/getting-started/api-keys) say that it accepts a
publishable or secret key on either header. The
[key migration page](https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys)
says in one place that a key sent as `Authorization: Bearer` is rejected with `Invalid JWT`, and in
another that it is accepted. Rely on neither: authorize the caller in the handler.

The function environment carries privileged secrets, including the legacy
`SUPABASE_SERVICE_ROLE_KEY`, which bypasses RLS. Treat an unauthenticated function with access
to those credentials as a privileged surface. Keep secrets in managed environment variables,
exclude local secret files from source control, and never expose secret values in responses,
logs, or client bundles. If a server key got out that way, end it as
[step 2](#2-separate-client-keys-server-keys-and-jwt-signing-keys) says and work through
[its list](#after-a-leaked-server-key). Secret hygiene and in-function authorization are both required. See
[Edge Function secrets](https://supabase.com/docs/guides/functions/secrets).

## Verify

REASONED: disposable-fixture comparisons require controlled projects and accounts; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. For identity-based requests, exposed access admits unauthorized fixture data; fixed access denies it while the owner control succeeds, per the guide's cited Firebase security rules and Supabase row level security. Use disposable projects and harmless fixtures for exposed/fixed comparisons. The two shell blocks are for Bash; a paste into zsh has not been tried. Do not temporarily
open production data. No disposable cloud project, controlled user accounts, deployed client
bundle, or authorized writable service-fixture environment was supplied during authoring. No disposable Firebase or Supabase project or controlled A/B sessions were available for these comparisons; a live Firebase Emulator Suite stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available.
The live authorization comparisons below are REASONED, not demonstrated, from the cited Firebase and Supabase documentation; local shell and scan observations are scoped at their steps.

### 1. Compare unauthenticated, owner, and unrelated-user access

**REASONED:** No Firebase/Supabase test project or controlled A/B sessions was supplied.
Seed a known row owned by user A and one owned by user B first, so an empty result is not mistaken
for enforcement. Seed equivalent Firebase documents, RTDB nodes, and Storage objects.

REASONED: identity and ownership comparisons need disposable projects and A/B sessions, which were unavailable; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. Open rules or disabled RLS can admit unsigned and unrelated users; fixed rules and policies reject them and retain the intended owner control, per the guide's cited Firebase security rules, Supabase row level security and Supabase multi-factor authentication (aal1, aal2, enforcement policy). With only the public key/config and no signed-in user, reads and writes against protected
tables/paths must be refused or return no rows and change nothing. For `profiles` after a block of step 1, an unsigned request must be refused with `42501`: an empty answer there means that a grant is left, unless you granted `anon` a column for a view in step 3: then only the rows of your policy may come back. Signed in as user A, reading
and writing user B's rows must be refused. An authorized owner read on the same path MUST
succeed, so denial is attributable to access controls rather than a broken request or wrong
endpoint. Require owner-write success only for operations the app intentionally permits after
installing their grants and policies. The read-only Supabase block above permits SELECT only.
With the MFA restriction installed, the positive authenticated test also needs `aal2`.

REASONED: the request matrix needs disposable projects, objects and A/B sessions, which were unavailable; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. For identity-based requests, exposed rules admit unauthorized requests; ownership rules deny them and permit the owner, per the guide's cited Firebase security rules and Supabase row level security. Rules tightening leaves access through an existing download token intact; token revocation denies that access while the authorized SDK direct-download control still succeeds, per Firebase Storage Admin shareable download URLs, Firebase StorageReference download-token revocation and Firebase Storage SDK direct downloads and browser CORS. Compare the following requests against a disposable exposed fixture and its fixed counterpart:

| Surface | Concrete request and expected distinction |
| --- | --- |
| Firestore | **REASONED:** In the Rules Playground or client test harness, get and write `/users/REPLACE_WITH_USER_B_ID` and `/users/REPLACE_WITH_USER_B_ID/items/probe` without authentication, as A, and as B. Open rules admit the first two identities; the ownership rules deny them and admit B, who may write only the listed fields of the user document. Test the user document as well as the nested one, because the ruleset has a match for each. See [Firestore rules](https://firebase.google.com/docs/firestore/security/rules-structure). |
| RTDB | **REASONED:** Read and write `/users/REPLACE_WITH_USER_B_ID/probe` with the same identities. An ancestor grant admits unauthorized requests; the fixed rules deny them and admit B. See [RTDB cascading](https://firebase.google.com/docs/database/security/core-syntax). |
| Firebase Storage | **REASONED:** Read and upload `users/REPLACE_WITH_USER_B_ID/probe.txt` through the Storage client. Open or authentication-only rules admit unauthorized access; ownership rules admit B and reject A and unsigned requests. See [Storage rules](https://firebase.google.com/docs/storage/security/core-syntax). |
| Firebase Storage download tokens | **REASONED:** No disposable object, existing download URL, token-revocation access, or owner session was supplied. Save an existing download URL for `users/REPLACE_WITH_USER_B_ID/probe.txt`. With caching disabled and no session, cookies, or Authorization header, send HTTP GET to that exact URL before and after tightening ownership Rules: both should return the object's bytes. Revoke its download token in the Firebase console, keep the object and Rules unchanged, and repeat GET to the same saved URL: require an HTTP denial with no object bytes. A network or CORS failure is inconclusive. Before and after revocation, B's authenticated `getBytes(ref(storage, 'users/REPLACE_WITH_USER_B_ID/probe.txt'))` must still return the bytes; configure browser CORS for the test origin. See [shareable URLs](https://firebase.google.com/docs/storage/admin/start), [token revocation](https://firebase.google.com/docs/reference/kotlin/com/google/firebase/storage/StorageReference), and [direct downloads](https://firebase.google.com/docs/storage/web/download-files). |
| Supabase tables | **REASONED:** Request `GET /rest/v1/profiles?select=user_id&user_id=eq.REPLACE_WITH_USER_B_ID`. With matching grants and RLS disabled, B's seeded row is exposed. With the fixed grants/policies, A receives no B row, and an unsigned request is refused with `42501` where a block of step 1 is in, unless you granted `anon` a column for a view in step 3; B at the required assurance level receives it. For intentionally enabled writes, use POST to create a disposable profile, PATCH to change it, and DELETE to remove it; inspect persisted state as well as response status. See [select requests](https://supabase.com/docs/reference/javascript/select) and [row-security semantics](https://www.postgresql.org/docs/current/ddl-rowsecurity.html). |
| An owner who tries to raise their own rights | **REASONED:** No disposable project, privilege column or owner session was supplied. As A, on A's own row, send `PATCH /rest/v1/profiles?user_id=eq.REPLACE_WITH_USER_A_ID` with a new value for your role, plan or admin column. Then send a POST that sets that column in a new row of A's own. With a write grant on the whole table, the stored value changes. With grants that name columns, both requests must fail, with code `42501` and the message `permission denied for table`, and the stored value must stay the same. A row policy also refuses with `42501`, so send A's own `user_id`, and require that the same POST without that column and a PATCH of `display_name` alone succeed. Before the POST without that column, delete A's row as the table's owner, or a duplicate-key error (`23505`) shows nothing about rights. In Firestore, as B, update a field outside the list in `/users/REPLACE_WITH_USER_B_ID`: it must be refused, while an update of a listed field succeeds. See [`GRANT`](https://www.postgresql.org/docs/17/sql-grant.html), [the error code](https://supabase.com/docs/guides/api/securing-your-api) and [rules for single fields](https://firebase.google.com/docs/firestore/security/rules-fields). |

REASONED: header-file preparation was exercised with a nonsecret fixture: on 31 December 2026 (UTC) the Supabase GET block, as printed, passed it on stdin to a stand-in for `curl`, which printed stub curl: headers=apikey: harmless-fixture. The block was never run with the real `curl`. No disposable Supabase project or controlled user tokens were available; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Public keys alone must not authorize protected rows, while the intended owner session must succeed, per the guide's cited Supabase API keys (legacy `service_role` is a JWT starting `eyJ`; new `sb_publishable_` and `sb_secret_` keys are short strings) and Supabase row level security. For the Supabase GET comparison, prepare protected header files privately, outside source control.
The unsigned file contains an `apikey` header with the publishable or legacy `anon` key; the
signed-in file also contains `Authorization: Bearer` with the test user's access token. Write each
header at the start of its own line; the block refuses a file without an `apikey` header.
Do not use a secret or service-role key for an ordinary-user test.

REASONED: live response interpretation requires an actual disposable HTTPS endpoint and controlled sessions; quoting and stdin delivery were exercised only with a stub. No disposable HTTPS endpoint or controlled sessions were available; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. A harmless header fixture reached stub stdin and printed stub curl: headers=apikey: harmless-fixture. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. Exposed requests may return another user's rows; fixed requests must withhold them while the owner control succeeds, per the guide's cited Supabase JavaScript select requests, Supabase row level security, curl curl-8_14_1 write-out fields and version requirements (checked October 2026) and curl curl-8_14_1 headers from stdin (checked October 2026). Paste the whole block and substitute inside the single quotes. Use an unsigned HTTPS endpoint
URL, never a credential-bearing or signed URL. The response must contain only your harmless
fixture data. Credentials enter curl through stdin, not process arguments; that does not protect
a carelessly created header file, shell history, or tracing, and it does not hide the
credentials from your own account's view of the process. The write-out fields require curl
7.75.0 or newer.

REASONED: following block; ordinary-user profiles and MFA comparisons; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. No disposable Supabase project or controlled user sessions were available. Exposed profiles may return another user's rows; fixed policies must deny them while the owner at the required assurance level succeeds, per the guide's cited Supabase JavaScript select requests, Supabase row level security, Supabase multi-factor authentication (aal1, aal2, enforcement policy) and PostgreSQL row-security bypasses and operations outside RLS. The following Supabase GET request block and its interpretation need a disposable Supabase project and owner sessions. The Firebase ownership note in this paragraph also needs valid App Check tokens, which were unavailable. In that run an `http://` URL printed use the project's HTTPS endpoint; not probing. An absent headers file printed the headers file must be a regular, readable file with content; not probing. An earlier form took a directory or an empty file as the headers file and sent no header, which can make a refusal look like working access control. The current form refuses both, and an absent file, with status 2, no curl call and a new message. Its same test is meant to refuse an unreadable file (not run). Neither synthetic success nor transport failure demonstrates authorization. The authorization reading also rests on the guide's cited Per-product App Check enforcement, curl curl-8_14_1 write-out fields and version requirements (checked October 2026) and curl curl-8_14_1 headers from stdin (checked October 2026). A timeout, DNS failure, malformed request, or missing fixture proves nothing about authorization.
Retain the positive owner control. Supply valid App Check tokens when testing Firebase ownership
so an unrelated App Check rejection does not hide an open rule.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_REQUEST_URL' 'REPLACE_WITH_PROTECTED_HEADERS_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the request URL; not probing"; exit 2 ;;
    https://*)
      # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the protected headers file, value 2, a local file path that its own case checks for placeholders, angle brackets, example.com and emptiness and that goes only to file tests, after -- to one grep, and to curl's stdin for --header @-, never in a host name or URL
      case "$2" in
        *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
          echo "substitute the protected headers file; not probing"; exit 2 ;;
        *)
          if [ -f "$2" ] && [ -s "$2" ] && [ -r "$2" ]; then   # a directory or an empty file would send no header
            command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
            command -v grep >/dev/null || { echo "grep is not installed here; not probing"; exit 2; }
            command grep -q '^[Aa][Pp][Ii][Kk][Ee][Yy]:[[:blank:]]*[^[:space:]]' -- "$2" || case "$?" in 1) echo "the headers file has no apikey header with a value; not probing"; exit 2 ;; *) echo "the headers file could not be searched; block exit 3, inconclusive"; exit 3 ;; esac
            command grep -q 'REPLACE_WITH_' -- "$2"; case "$?" in 0) echo "the headers file still holds a placeholder; not probing"; exit 2 ;; 1) ;; *) echo "the headers file could not be searched; block exit 3, inconclusive"; exit 3 ;; esac
            if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
              --header @- --write-out '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
              --url "$1" < "$2"; then
              echo "block exit 0; unclassified observation: read the body and http= line above, since only you know whether its rows belong to this request's user"
            else
              echo "curl exit $?: the request failed, which proves nothing about authorization; block exit 3, inconclusive"; exit 3
            fi
          else
            echo "the headers file must be a regular, readable file with content; not probing"; exit 2
          fi ;;
      esac ;;
    *) echo "use the project's HTTPS endpoint; not probing"; exit 2 ;;
  esac
)
```

### 2. Test views, functions, and indirect access

- **REASONED:** No deployed view inventory or A/B sessions was supplied. Reads through every
  API-exposed view must respect the intended table boundary: request
  `/rest/v1/REPLACE_WITH_VIEW_NAME` with only the public key, then, signed in as user A, request
  user B's rows using the view's actual ownership column. An exposed owner-privileged view can
  return those rows while the table denies them; an invoker view or revoked endpoint must not.
  If it returns them, check owner privileges and overly broad policies. Confirm intended owner
  reads still succeed, or confirm deliberate endpoint removal. See
  [view security](https://www.postgresql.org/docs/current/sql-createview.html).

- **REASONED:** No deployed function inventory or disposable RPC fixtures was supplied. Every
  API-exposed function is checked the same way, because the view check cannot see it: call
  `POST /rest/v1/rpc/REPLACE_WITH_FUNCTION_NAME` with its documented JSON arguments, first with
  only the public key, then as A requesting B's data. A `SECURITY DEFINER` function **can return
  rows** while the table and view checks both look clean; this separate check catches that path.
  Repeat for every overload and use valid, harmless arguments so argument errors do not masquerade
  as authorization. Fixed functions must deny unauthorized data or operations while permitting
  their intended caller. See [RPC calls](https://supabase.com/docs/reference/javascript/rpc)
  and [function privileges](https://supabase.com/docs/guides/database/functions).

- **REASONED:** No outbound-request collector or disposable Vault secret was supplied. For each
  HTTP wrapper, call its RPC with a controlled destination and harmless marker. An exposed
  wrapper may cause an outbound request; after revocation or caller checks, an unauthorized
  request must cause none. Commit an authorized `pg_net` fixture transaction before expecting
  its request. For each Vault-reading wrapper, use a disposable nonsecret canary: an exposed
  function may return it, while the fixed endpoint must withhold it from unauthorized callers.
  Check `has_function_privilege` for each signature, and both `has_table_privilege` and
  `has_any_column_privilege` on `vault.decrypted_secrets`, for both API roles as supporting
  evidence. See
  [`pg_net`](https://supabase.com/docs/guides/database/extensions/pg_net),
  [Vault](https://supabase.com/docs/guides/database/vault), and
  [privilege checks](https://www.postgresql.org/docs/current/functions-info.html).

**REASONED:** following block; on 29 December 2026 this query, the view definition, the `alter view` line and the function definition of Supabase step 3 ran on plain PostgreSQL 17.12, not on Supabase, with the roles `anon`, `authenticated` and `service_role`, the schema `auth` and `auth.uid()` made by hand. Later that day the blocks of Supabase steps 1 and 3 and this query ran again in the form of that day, with the function in the schema `private`, on the same plain server and as a role that is no superuser. Run this query
after each migration, with your own schemas, names and argument types, and drop the column you do not
need. The first column must show `true`, `on`, `yes` or `1`, as the view's definition wrote it; an empty value means that the view has no such setting and
applies its owner's policies. The second column shows the function's whole definition, which must still
set `search_path` to an empty string (`''`). If that line is missing, a later definition removed it. A
path that names a schema such as `public` is not enough. An error, such as a name that does not exist,
proves nothing. See
[`CREATE VIEW`](https://www.postgresql.org/docs/current/sql-createview.html),
[`CREATE FUNCTION`](https://www.postgresql.org/docs/current/sql-createfunction.html) and
[catalog information functions](https://www.postgresql.org/docs/current/functions-info.html).

```sql
select
  (select option_value
     from pg_options_to_table((
       select reloptions from pg_class
       where oid = 'public.REPLACE_WITH_VIEW_NAME'::regclass))
    where option_name = 'security_invoker') as view_security_invoker,
  pg_get_functiondef(
    'private.REPLACE_WITH_FUNCTION_NAME(uuid)'::regprocedure) as function_definition;
```

**REASONED:** following block; its columns come from the catalog pages cited here. On 29 December 2026 it ran on plain PostgreSQL 17.12, not on Supabase, and listed one table, one view and one function of the three kinds, and no sound one. With a misspelled schema name it printed nothing. The settings check above sees only the names that you type. This query changes nothing and lists what you did not name: tables without RLS, views without `security_invoker`, and `SECURITY DEFINER` functions. Run it after each migration.
**It looks only in the schemas that you name**, so name every one that is listed under Exposed schemas.
**Look first for a line `schema that was checked` for each of them.** A schema without that line was
not checked, which is not the same as clean: its name is wrong. Only when the line is there does it mean,
with no other line for that schema, that the query found nothing of the three kinds. A line is an object to
review, not proof of a leak, because grants and content decide that. The query does not list
materialized views or foreign tables, and it does not judge policies or grants. See
[`pg_class`](https://www.postgresql.org/docs/17/catalog-pg-class.html),
[`pg_proc`](https://www.postgresql.org/docs/17/catalog-pg-proc.html) and
[`pg_namespace`](https://www.postgresql.org/docs/17/catalog-pg-namespace.html).

```sql
with exposed as (
  select oid, nspname from pg_namespace
  where nspname in ('public')   -- name every schema listed under Exposed schemas
)
select 'schema that was checked' as finding, nspname::text as object
from exposed
union all
select 'table without RLS', e.nspname || '.' || c.relname
from exposed e join pg_class c on c.relnamespace = e.oid
where c.relkind in ('r', 'p') and not c.relrowsecurity
union all
select 'view without security_invoker', e.nspname || '.' || c.relname
from exposed e join pg_class c on c.relnamespace = e.oid
where c.relkind = 'v' and not exists (
  select 1 from pg_options_to_table(c.reloptions)
  where option_name = 'security_invoker' and option_value in ('true', 'on', 'yes', '1'))
union all
select 'SECURITY DEFINER function',
  e.nspname || '.' || p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')'
from exposed e join pg_proc p on p.pronamespace = e.oid
where p.prosecdef
order by 1, 2;
```

### 3. Test Storage and Realtime independently

| Surface | Required exposed/fixed comparison |
| --- | --- |
| Supabase Storage | **REASONED:** No bucket, file fixture, or A/B sessions was supplied. Download B's known file with `supabase.storage.from('REPLACE_WITH_PRIVATE_BUCKET').download('REPLACE_WITH_USER_B_ID/probe.txt')` as A and B; also request its public asset URL without a session. A public bucket serves the public URL; the private, restricted bucket must withhold unauthorized bytes while B's authorized download succeeds. Test fresh uploads and, only if intended, upserts using `{ upsert: true }`; A must not write B's path. See [downloads](https://supabase.com/docs/guides/storage/serving/downloads), [uploads](https://supabase.com/docs/guides/storage/uploads/standard-uploads), and [bucket access](https://supabase.com/docs/guides/storage/buckets/fundamentals). |
| Broadcast and Presence | **REASONED:** No Realtime project or connected A/B clients was supplied. Join `user:REPLACE_WITH_USER_B_ID` as A and B, attempt a Broadcast send and Presence tracking, and observe from B's client. Public channels admit unintended participation when allowed. After disabling public channels, a client without `private: true` must be rejected; the private policies must withhold B's channel operations from A while allowing B. A socket connection alone is not proof of authorized message delivery. See [settings](https://supabase.com/docs/guides/realtime/settings) and [authorization](https://supabase.com/docs/guides/realtime/authorization). |
| Postgres Changes | **REASONED:** No publication or live subscription fixture was supplied. Subscribe as A to INSERT/UPDATE changes on `public.profiles`, then change seeded A and B rows through the controlled fixture. An exposed source table can disclose B's changes; fixed source-table authorization must withhold them while A's intended events arrive. Evaluate DELETE separately against its documented limitations. See [Postgres Changes](https://supabase.com/docs/guides/realtime/postgres-changes). |

### 4. Test Functions, App Check, and emulator exposure

- **REASONED:** No deployed Supabase Edge Function, disposable operation fixture, or caller
  credentials was supplied. Send `POST /functions/v1/REPLACE_WITH_FUNCTION_NAME` to the
  disposable project's function with a valid fixture payload, first without `Authorization`
  or `apikey`, then with `Authorization: Bearer invalid-test-token` and no `apikey`.
  With JWT verification disabled and handler authorization absent, these requests can reach
  privileged work; the corrected handler must reject unauthorized requests before that work.
  With JWT verification enabled, both requests must receive HTTP 401 before the handler runs.
  Omit API keys in these two probes, because an API key may pass the platform check; Supabase's
  pages disagree on that.
  For a webhook, also compare missing/invalid provider signatures with a valid signed request.
  For a user endpoint, compare A attempting B's operation with the authorized owner's request.
  The authorized positive control must succeed; inspect persisted effects as well as response
  status, and check that responses and logs disclose no secrets. See
  [JWT verification](https://supabase.com/docs/guides/functions/auth-headers),
  [handler authentication](https://supabase.com/docs/guides/functions/auth), and
  [secret handling](https://supabase.com/docs/guides/functions/secrets).

- **REASONED:** No deployed callable, HTTP endpoint, or test credentials was supplied. Send
  `POST` with `{"data":{}}` to each callable, first with valid App Check but no user ID token.
  A handler lacking its own authentication check can enter privileged work; the fixed handler
  must reject it. Repeat with A attempting B's operation and with the intended owner. For each
  `onRequest` endpoint, send its valid application request without credentials, with invalid
  credentials, and with the intended verified user or IAM principal. Only the authorized
  request may perform the operation. See [callable protocol](https://firebase.google.com/docs/functions/callable-reference)
  and [ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens).

- **REASONED:** No registered Firebase app, provider attestation, or deployed clients was supplied.
  Repeat the permitted owner read separately for Firestore, RTDB, Storage, and each other product
  you enforced, and the permitted callable invocation, with valid user authentication but no App Check token. Registration
  without enforcement allows otherwise permitted requests; enforcement must reject them.
  The compatible client with valid App Check must still succeed. Allow for documented
  enforcement propagation. Test each used Firebase product from the intended restricted app
  and an excluded app/referrer; intended traffic must work and applicable key restrictions
  must reject excluded traffic. See [App Check enforcement](https://firebase.google.com/docs/app-check/enable-enforcement)
  and [API-key restrictions](https://firebase.google.com/docs/projects/api-keys).

- **REASONED:** No writable emulator fixture or second-host network fixture was supplied during authoring; a live Firebase Emulator Suite stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Local JSON parsing of the firebase.json fragment passed; live open-rule access should succeed and fixed ownership rules should deny unauthorized access while retaining owner access, per the guide's cited Firebase Emulator Suite configuration, open-rule behavior, and Hub API and Emulator localhost default.
  On the emulator host, inspect `ss -ltn` and request `GET /emulators` on the local Emulator Hub
  to enumerate actual listeners. In an isolated fixture with Rules configuration omitted,
  attempt an unsigned read/write of a seeded path; repeat after loading the ownership rules.
  Open emulators admit the operation; configured rules must deny the unauthorized operation
  and permit the owner. From another host, attempt connections to every enumerated port:
  listeners exposed on that interface can answer, while the fixed localhost-only deployment
  must not. Inspect proxy and tunnel routes as well. A failed connection without a working
  local positive control is inconclusive. See
  [emulator configuration and Hub API](https://firebase.google.com/docs/emulator-suite/install_and_configure)
  and [localhost binding](https://firebase.google.com/docs/emulator-suite/use_hosting).

### 5. Test account controls, MFA, and key retirement

- **REASONED:** No controlled signup accounts or mailboxes was supplied. Use a signed-out
  Firebase Auth context for EACH Anonymous-provider comparison: explicitly `await signOut(auth)`
  and confirm `auth.currentUser === null` before each `await signInAnonymously(auth)` call,
  including the retry after disabling Anonymous. With Anonymous enabled, require a successful
  result and `getAdditionalUserInfo(result)?.isNewUser === true` to confirm account creation.
  With Anonymous disabled, require rejection of new-account creation due to the disabled
  provider; a network failure is inconclusive. An already signed-in anonymous user can be
  returned without creating an account. This tests signup restrictions, not revocation of
  existing sessions. See the [Auth JS reference](https://firebase.google.com/docs/reference/js/auth),
  [new-user indicator](https://firebase.google.com/docs/reference/js/auth.additionaluserinfo), and
  [session revocation](https://firebase.google.com/docs/auth/admin/manage-sessions).
  Test each other disabled provider.
  For email enumeration protection, compare password-sign-in requests for a nonexistent
  address and a known account with a wrong password; protected sign-in responses must not
  reveal that distinction. Do not expect signup to stop returning `EMAIL_EXISTS`. See
  [anonymous authentication](https://firebase.google.com/docs/auth/web/anonymous-auth) and
  [email enumeration behavior](https://docs.cloud.google.com/identity-platform/docs/admin/email-enumeration-protection).

- **REASONED:** No Supabase signup fixture or invited account was supplied. Attempt
  `supabase.auth.signUp()` with a fresh controlled address and
  `supabase.auth.signInAnonymously()`. Enabled methods can create users; the invite-only and
  anonymous-disabled configuration must refuse those creations while an existing invited
  account can still sign in. See [Auth settings](https://supabase.com/docs/guides/auth/general-configuration),
  [password signup](https://supabase.com/docs/guides/auth/passwords), and
  [anonymous sign-ins](https://supabase.com/docs/guides/auth/auth-anonymous).

- **REASONED:** No MFA-enrolled account was supplied. Repeat the owner's
  `GET /rest/v1/profiles` request with fresh `aal1` and `aal2` sessions. Without the restrictive
  policy, ownership alone permits the read; with it, `aal1` must receive no protected rows and
  `aal2` must receive the owner's seeded row. See
  [MFA enforcement](https://supabase.com/docs/guides/auth/auth-mfa).

- **REASONED:** No API-key inventory, signing-key controls, or disposable backend was supplied.
  Repeat a known successful fixture request using the replaced and replacement API keys.
  Merely creating replacements leaves legacy keys valid; explicit deactivation must invalidate
  legacy-key use while replacement credentials still work. A refused `apikey` alone does not show
  that a leaked legacy key is dead. For that, use a seeded row that only `service_role` may read.
  First read it with a new secret key: the row must come back, or the next request proves nothing.
  Then send the old `service_role` key as `Authorization: Bearer` beside a valid publishable key as
  `apikey`, for the same row. While the legacy JWT secret is trusted, the row can come back; after its
  revocation, it must not. This guide has not tried that pair live. Separately test JWTs signed before
  and after signing-key rotation: rotation alone retains both trust relationships; revocation
  must remove trust in the old signing key after the documented propagation and verifier-cache
  behavior. Keep keys and JWTs in protected files or SDK memory. After a real leak, a dead key is not the
  end of the work: go through [the list after a leaked server key](#after-a-leaked-server-key). See
  [API-key migration](https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys)
  and [JWT signing-key lifecycle](https://supabase.com/docs/guides/auth/signing-keys).

- **REASONED:** No test project, test key or second session was supplied for the two lists after a leak.
  On a test project only, make what a key's holder could make: a signed-in session, a signed URL for a
  private file, a user of their own and, on Supabase, a public bucket. First check that each one works: the
  session renews its token, the user signs in, and the URL and the bucket return the file. Then work through
  the list for [Firebase](#after-a-leaked-service-account-key) or for
  [Supabase](#after-a-leaked-server-key). Now the session must not renew its token, the user must not
  sign in, and the bucket's address must return no file. On Supabase the signed URL must return an
  `InvalidJWT` error, once the CDN cache is purged. On Firebase the URL must fail, because its signing account
  is off. What still works was not ended by the list. See
  [URL signing keys](https://supabase.com/docs/guides/storage/security/signing-keys),
  [Supabase sessions](https://supabase.com/docs/guides/auth/sessions),
  [Firebase session revocation](https://firebase.google.com/docs/auth/admin/manage-sessions) and
  [Cloud Storage signed URLs](https://docs.cloud.google.com/storage/docs/access-control/signed-urls).

- **REASONED:** No hosted Data API settings or schema fixture was supplied. Repeat a previously
  successful `GET /rest/v1/profiles` request after removing its schema from Exposed schemas,
  or after disabling the unused Data API. It must no longer return the fixture through that
  endpoint. Test retained API schemas separately with authorized positive requests. See
  [Data API controls](https://supabase.com/docs/guides/api/securing-your-api).

### 6. Review the client bundle for privileged credentials

**REASONED:** No deployed client bundle or credential inventory was supplied.
Search the client bundle for possible leaked secrets:
`grep -RlE -D skip 'service_role|SERVICE_ROLE|eyJ[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]{16}|sb_secret_|BEGIN [ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ]*PRIVATE KEY' dist/`
lists only files to inspect, so a full key never lands in a shared terminal or CI log. It needs GNU
grep. Use the guarded form below for the actual bundle path.

REASONED: candidate interpretation needs the deployed bundle and credential inventory, which were unavailable. A public anon key may remain; a confirmed privileged credential must be removed and revoked, per the guide's cited Supabase API keys (legacy `service_role` is a JWT starting `eyJ`; new `sb_publishable_` and `sb_secret_` keys are short strings). Open each flagged file privately and interpret the match rather than expecting none.
A literal `service_role` or `SERVICE_ROLE` reference, `eyJ` followed by 16 letters, digits, `_` or `-`,
an `sb_secret_` prefix, or a private-key header (`BEGIN`, then `PRIVATE KEY`) is a **review candidate**,
not proof of a live credential. A header without the key's own long text after it is not a key; a
Firebase service-account file holds a whole one. The public legacy `anon` key is itself a JWT that
legitimately ships in the frontend; new `sb_publishable_...` keys are also intended for clients.
For a complete JWT candidate, decode its payload locally and inspect `role`: `anon` is the
expected legacy public-key role, while a confirmed project `service_role` credential is a leak: do what the
next paragraph says.
A prefix match alone does not establish that a string is a JWT or a valid key.

REASONED: credential removal and retirement require an actual bundle, confirmed credential and key-lifecycle controls, which were unavailable. Exposed privileged credentials authorize privileged access; revoked credentials must fail while replacement credentials work, per the guide's cited Supabase API keys (legacy `service_role` is a JWT starting `eyJ`; new `sb_publishable_` and `sb_secret_` keys are short strings) and Supabase API-key migration and legacy-key deactivation. A confirmed `sb_secret_...` key, legacy service-role credential, or private key must not be there:
remove the exposure and rotate or revoke the confirmed credential, not just delete it from the
tree. For a legacy key that includes the legacy JWT secret; first read what its revocation ends, in
Supabase step 2. For any leaked Supabase server key, once it is dead, work through [the list after a leaked server key](#after-a-leaked-server-key). For a leaked Firebase service-account key, work through [its list](#after-a-leaked-service-account-key). Each list also ends the sessions of all users. Do not rotate credentials merely because a source-code word matched. See
[API-key handling](https://supabase.com/docs/guides/getting-started/api-keys) and [secrets.md](secrets.md).

REASONED: following block; credential-candidate review. No deployed client bundle or credential inventory was available. The current form exits 2 on a guard refusal, 1 on a candidate and 3 on a failed scan. The block also refuses with status 2 a path that does not exist, and a directory in which grep finds no line of readable text, such as an empty one or one that holds only empty or binary files. That check and the scan itself follow symbolic links and pass over named pipes, and the scan also reads binary files. Without GNU grep the block refuses with status 2, because another grep, such as the one on macOS, may treat links and binary files differently. The runs of 31 December 2026 named under Verify covered the block. A private-key header, an encrypted one, an upper-case `SERVICE_ROLE` name, an `eyJ` token, `sb_secret_` and `service_role` each gave a candidate. An address with a password gives the clean line: the block does not search for that. A marker in a binary file beside text, in a linked folder or behind a linked file gave a candidate. A stand-in for another grep gave the refusal. A named pipe beside text was passed over, an unreadable file and a broken link each gave the failed scan, and an empty directory was refused. In those runs a `grep` alias or shell function that adds `-I` did not hide a marker in a binary file. The three letters `eyJ` alone can occur in a binary file by chance. In random files made from a fixed seed, two sets of six of each size, they were in none of 12 files of 1 MiB, in 3 of 12 of 5 MiB, in 6 of 12 of 20 MiB and in all 12 of 60 MiB. Neither the longer token pattern nor the whole current pattern matched any of those 48 files. If grep lists files and also meets an error, the block prints those names, then `Scan failed; no conclusion.`, and exits 3: the rest of that scan is incomplete. For the demonstration, place a harmless marker containing `sb_secret_` or `service_role` in a disposable
bundle and confirm that its filename is reported; remove it and repeat. A clean result does not
prove the absence of encoded, split, compressed, or differently shaped credentials. The scan does
not search for passwords or for addresses that hold one, such as a `postgresql://` address. It does
not search for a raw JWT secret, for a private key in JWK form, the form in which Supabase shows its
[JWT signing keys](https://supabase.com/docs/guides/auth/signing-keys), or for access tokens of
another shape. Inspect
build inputs, source maps, and private keys without a readable header line separately.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_CLIENT_BUNDLE_DIRECTORY'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not scanning"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not scanning"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client bundle directory, value 1, a local directory path that its own case checks for placeholders, angle brackets, example.com and emptiness and that then goes only to the shell's own existence test and, after --, to the two grep -R searches, never in a host name or URL
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the client bundle directory; not scanning"; exit 2 ;;
    *)
      case "$(command grep --version 2>/dev/null)" in
        *'(GNU grep)'*) ;;
        *) echo "this scan needs GNU grep; not scanning"; exit 2 ;;   # another grep may treat links and binary files differently
      esac
      [ -e "$1" ] || { echo "that path does not exist or cannot be reached; give the build output directory; not scanning"; exit 2; }
      command grep -RqI -D skip '' -- "$1" || case "$?" in 1) echo "grep found no line of readable text there, so a clean result would mean nothing; give the build output directory; not scanning"; exit 2 ;; *) echo "Scan failed; no conclusion."; exit 3 ;; esac
      if command grep -RlE -D skip 'service_role|SERVICE_ROLE|eyJ[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]{16}|sb_secret_|BEGIN [ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ]*PRIVATE KEY' -- "$1"; then   # "command grep" passes over an alias or a shell function named grep
        echo "Review candidates in the files listed above; a match is not proof of a leak."; exit 1
      else
        case "$?" in
          1) echo "No candidate strings found; this scan does not search for passwords, addresses that hold one, JWT secrets, private keys in JWK form or other access tokens, and encoded or split secrets can evade it." ;;
          *) echo "Scan failed; no conclusion. Any files listed above are review candidates all the same."; exit 3 ;;
        esac
      fi ;;
  esac
)
```

### Local validation and REASONED service checks

**REASONED:** these checks cover shell behavior only, not live authorization. Both bash blocks passed ShellCheck 0.11.0 and `bash -n` during authoring. Local guard tests refused
embedded `REPLACE_WITH_` placeholders, `example.com`, angle brackets, empty values, and omitted
or shortened `set --` lines. Both URL and header-file placeholder positions were checked.


**REASONED:** the scope is syntax alone, and no live service was available for these fragments. The RTDB JSON, `firebase.json` fragment, Auth TOML, and callable JavaScript passed local parsing
checks. These checks establish syntax and the stated shell behavior only; they do not compile
Firebase Rules, execute SQL policies, or demonstrate service authorization.

REASONED: tool-version provenance for the runs above; the [ShellCheck v0.11.0 changelog](https://github.com/koalaman/shellcheck/blob/v0.11.0/CHANGELOG.md#L1) identifies the release named as ShellCheck 0.11.0 in this guide's run record. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. This guide's assessment of the recorded checks is limited to syntax and the stated shell behaviour, not Firebase Rules compilation, SQL execution or service authorization.

| Scope | Exposed/fixed checks and prerequisites | Status |
| --- | --- | --- |
| Firebase and Supabase | Check every REASONED comparison above using disposable Firebase and Supabase projects, controlled A/B accounts and mailboxes, MFA sessions, registered App Check clients, a writable emulator/service fixture, a second host, Storage objects, Realtime clients, view/RPC inventories, an outbound-request collector, a Vault canary, key-lifecycle controls, and the actual client build. Record versions, effective rules/grants/settings, requests, responses, persisted write results, positive controls, propagation intervals, and cleanup. Include (1 of 3): all three Firebase Rules engines, Firebase Functions, Supabase Edge Functions (using deployed operation fixtures and caller/webhook credentials to compare JWT verification enabled/disabled, handler authorization, positive controls, persisted effects, and secret hygiene), emulators, API restrictions. The items to include (2 of 3): signup (including signed-out Anonymous-provider comparisons that confirm new-account creation when enabled and rejection when disabled), Data API removal, views, every function overload, HTTP wrappers, Vault. The items to include (3 of 3): Storage (including sessionless GET of the same saved download URL before and after Rules tightening and token revocation, with an authorized SDK direct-download positive control), both Realtime authorization paths, MFA, API-key retirement, JWT-signing-key revocation, and bundle-scan controls. | REASONED: this comparison record requires every project, account, service, second-host, collector and lifecycle capability enumerated in this row; those live fixtures were unavailable. No disposable Firebase or Supabase project or controlled A/B sessions were available for these comparisons; a live Firebase Emulator Suite stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; a local Supabase CLI stack opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Both shell blocks, in the form printed here, ran on 31 December 2026 (UTC) with Bash 5.3.9, GNU grep 3.12 and ShellCheck 0.11.0, on made-up files and with a stand-in for `curl`, never a real bundle or service. In the arms that ran, the bundle scan block exited 2 on a refusal, 1 on a candidate, 3 on a failed scan and 0 when clean. The Supabase GET block exited 2 on a refusal, 3 on a failed request and 0 otherwise. A refusal includes a headers file without an `apikey` header that has a value, or one that still holds `REPLACE_WITH_`. The run included the refusals for a missing `curl` or `grep` and for a placeholder left in place, and `bash -n` and ShellCheck passed on both blocks. The identity-based authorization comparisons require unauthorized access in the exposed state and rejection in the fixed state with intended positive controls; key retirement additionally requires old credentials to fail while replacements work. The requirements for the identity-based authorization comparisons and for key retirement are per the guide's cited Firebase security rules, Supabase row level security, Supabase API keys (legacy `service_role` is a JWT starting `eyJ`; new `sb_publishable_` and `sb_secret_` keys are short strings) and Supabase JWT signing-key rotation and revocation. Rules tightening leaves access through an existing download token intact; token revocation denies that access while the authorized SDK direct-download control still succeeds, per Firebase Storage Admin shareable download URLs, Firebase StorageReference download-token revocation and Firebase Storage SDK direct downloads and browser CORS. Each other surface named in this row rests on the Sources entry cited at its step above. Live behavior is not demonstrated. |

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Firebase security rules: https://firebase.google.com/docs/rules
- Supabase API keys (legacy `service_role` is a JWT starting `eyJ`; new `sb_publishable_` and `sb_secret_` keys are short strings) (checked December 2026): https://supabase.com/docs/guides/getting-started/api-keys
- Supabase row level security: https://supabase.com/docs/guides/database/postgres/row-level-security
- Supabase multi-factor authentication (aal1, aal2, enforcement policy): https://supabase.com/docs/guides/auth/auth-mfa
- PostgreSQL `CREATE VIEW` (base relations checked against the view owner's permissions by default; the view owner's RLS policies applied by default; `security_invoker`; what `CREATE OR REPLACE VIEW` changes) (checked December 2026): https://www.postgresql.org/docs/current/sql-createview.html
- PostgreSQL `ALTER VIEW` (`SET ( security_invoker = ... )` and `RESET` on an existing view) (checked December 2026): https://www.postgresql.org/docs/current/sql-alterview.html
- PostgreSQL versioning policy, 14 no longer supported (checked December 2026): https://www.postgresql.org/support/versioning/
- Supabase upgrading, the Postgres 17 upgrade, its downtime and prerequisites (checked December 2026): https://supabase.com/docs/guides/platform/upgrading
- PostgreSQL `REVOKE` (checked December 2026): https://www.postgresql.org/docs/current/sql-revoke.html
- Supabase RLS and views (`security_invoker = true` on PostgreSQL 15 and above; revoke or unexpose on older versions; views are typically created by the `postgres` user): https://supabase.com/docs/guides/database/postgres/row-level-security
- PostgreSQL 15 release notes (view accesses "were always treated as being done by the view's owner. That's still the default."): https://www.postgresql.org/docs/release/15.0/
- [Firebase basic rules, ownership examples, and conflicting Storage default prose/example](https://firebase.google.com/docs/rules/basics).
- [Firestore starting modes](https://firebase.google.com/docs/firestore/quickstart).
- [RTDB starting modes and test-rule expiry after a trial period (checked December 2026)](https://firebase.google.com/docs/database/web/start).
- [Firestore rule structure, recursive wildcards, overlapping grants, and server access](https://firebase.google.com/docs/firestore/security/rules-structure).
- [Firestore rules for single fields (checked December 2026)](https://firebase.google.com/docs/firestore/security/rules-fields).
- [RTDB rule syntax and cascading](https://firebase.google.com/docs/database/security/core-syntax).
- [Storage rule syntax](https://firebase.google.com/docs/storage/security/core-syntax).
- [Firestore rule testing, deployment and propagation (checked December 2026)](https://firebase.google.com/docs/firestore/security/get-started).
- [Storage rule management](https://firebase.google.com/docs/storage/security/get-started).
- [Second-generation callable handlers](https://firebase.google.com/docs/functions/callable).
- [Callable protocol and optional authentication](https://firebase.google.com/docs/functions/callable-reference).
- [First-generation callable handlers](https://firebase.google.com/docs/functions/1st-gen/callable-1st).
- [Firebase ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens).
- [Firebase HTTP handlers](https://firebase.google.com/docs/functions/http-events).
- [Second-generation HTTPS invoker options](https://firebase.google.com/docs/reference/functions/2nd-gen/node/firebase-functions.https.httpsoptions).
- [Callable App Check enforcement and SDK requirement](https://firebase.google.com/docs/app-check/cloud-functions).
- [App Check provider registration and client rollout](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider).
- [Per-product App Check enforcement (checked December 2026)](https://firebase.google.com/docs/app-check/enable-enforcement).
- [Firebase API-key restrictions and required API table](https://firebase.google.com/docs/projects/api-keys).
- [Google Cloud API-key application restrictions](https://docs.cloud.google.com/api-keys/docs/add-restrictions-api-keys).
- [Public Firebase configuration identifiers](https://firebase.google.com/docs/web/learn-more).
- [Firebase anonymous authentication](https://firebase.google.com/docs/auth/web/anonymous-auth).
- [Email enumeration protection, defaults, and remaining signup errors](https://docs.cloud.google.com/identity-platform/docs/admin/email-enumeration-protection).
- [Firebase Emulator Suite configuration, open-rule behavior, and Hub API](https://firebase.google.com/docs/emulator-suite/install_and_configure).
- [Emulator localhost default](https://firebase.google.com/docs/emulator-suite/use_hosting).
- [Supabase Data API security, grants transition, explicit RLS, and API disablement (checked December 2026)](https://supabase.com/docs/guides/api/securing-your-api).
- [Supabase exposed and custom schemas](https://supabase.com/docs/guides/api/using-custom-schemas).
- [PostgreSQL row-security bypasses and operations outside RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
- [PostgreSQL policy syntax and permissive/restrictive policy combination](https://www.postgresql.org/docs/current/sql-createpolicy.html).
- [Supabase API-key migration and legacy-key deactivation (checked December 2026)](https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys).
- [Supabase JWT signing-key rotation and revocation (checked December 2026)](https://supabase.com/docs/guides/auth/signing-keys).
- [Supabase user data and deletion (checked December 2026)](https://supabase.com/docs/guides/auth/managing-user-data).
- [Supabase user sessions, refresh tokens and access-token expiry (checked December 2026)](https://supabase.com/docs/guides/auth/sessions).
- [Supabase function security and privileges](https://supabase.com/docs/guides/database/functions).
- [PostgreSQL function security and default PUBLIC execution (checked December 2026)](https://www.postgresql.org/docs/current/sql-createfunction.html).
- [PostgreSQL function settings](https://www.postgresql.org/docs/current/sql-alterfunction.html).
- [PostgreSQL default privileges and global versus schema-specific grants](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html).
- [PostgreSQL privilege inquiry and catalog information functions (checked December 2026)](https://www.postgresql.org/docs/current/functions-info.html).
- [PostgreSQL 17 `GRANT`, column grants (checked December 2026)](https://www.postgresql.org/docs/17/sql-grant.html).
- [PostgreSQL 17 `DROP POLICY` (checked December 2026)](https://www.postgresql.org/docs/17/sql-droppolicy.html).
- [PostgreSQL 17 `BEGIN` (checked December 2026)](https://www.postgresql.org/docs/17/sql-begin.html).
- [PostgreSQL 17 transactions (checked December 2026)](https://www.postgresql.org/docs/17/tutorial-transactions.html).
- [PostgreSQL 17 string functions, `quote_ident` (checked December 2026)](https://www.postgresql.org/docs/17/functions-string.html).
- [PostgreSQL 17 `pg_policies` view (checked December 2026)](https://www.postgresql.org/docs/17/view-pg-policies.html).
- [PostgreSQL 17 `pg_class` catalog (checked December 2026)](https://www.postgresql.org/docs/17/catalog-pg-class.html).
- [PostgreSQL 17 `pg_proc` catalog (checked December 2026)](https://www.postgresql.org/docs/17/catalog-pg-proc.html).
- [PostgreSQL 17 `pg_namespace` catalog (checked December 2026)](https://www.postgresql.org/docs/17/catalog-pg-namespace.html).
- [Supabase HTTP extension](https://supabase.com/docs/guides/database/extensions/http).
- [Supabase pg_net signatures and transaction behavior](https://supabase.com/docs/guides/database/extensions/pg_net).
- [Supabase Vault, its decrypted view and its root key (checked December 2026)](https://supabase.com/docs/guides/database/vault).
- [Supabase Storage bucket access models](https://supabase.com/docs/guides/storage/buckets/fundamentals).
- [Supabase Storage policies and upsert requirements](https://supabase.com/docs/guides/storage/security/access-control).
- [Supabase Storage path helpers](https://supabase.com/docs/guides/storage/schema/helper-functions).
- [Supabase Storage downloads and the revocation of signed URLs (checked December 2026)](https://supabase.com/docs/guides/storage/serving/downloads).
- [Supabase Storage uploads](https://supabase.com/docs/guides/storage/uploads/standard-uploads).
- [Supabase Realtime settings and public-channel default (checked December 2026)](https://supabase.com/docs/guides/realtime/settings).
- [Supabase Broadcast and Presence authorization](https://supabase.com/docs/guides/realtime/authorization).
- [Supabase Postgres Changes security and limitations](https://supabase.com/docs/guides/realtime/postgres-changes).
- [Supabase Auth signup and anonymous-access settings](https://supabase.com/docs/guides/auth/general-configuration).
- [Supabase CLI Auth configuration and defaults](https://supabase.com/docs/guides/local-development/cli/config).
- [Supabase password signup, reset and the limit of the built-in mail service (checked December 2026)](https://supabase.com/docs/guides/auth/passwords).
- [Supabase anonymous sign-ins (checked December 2026)](https://supabase.com/docs/guides/auth/auth-anonymous).
- [Supabase TOTP availability and assurance-level transitions](https://supabase.com/docs/guides/auth/auth-mfa/totp).
- [Supabase JavaScript select requests](https://supabase.com/docs/reference/javascript/select).
- [Supabase JavaScript RPC requests](https://supabase.com/docs/reference/javascript/rpc).
- [Supabase Edge Functions overview](https://supabase.com/docs/guides/functions).
- [Supabase Edge Function deployment CLI and JWT-verification flag](https://supabase.com/docs/reference/cli/supabase-functions-deploy).
- [Supabase Edge Function authentication and webhook verification](https://supabase.com/docs/guides/functions/auth).
- [Supabase Edge Function authorization headers, per-function JWT verification, and API-key compatibility (checked December 2026)](https://supabase.com/docs/guides/functions/auth-headers).
- [Supabase Edge Function secrets and privileged environment credentials](https://supabase.com/docs/guides/functions/secrets).
- [Supabase database Network Restrictions (checked December 2026)](https://supabase.com/docs/guides/platform/network-restrictions).
- [Supabase Postgres SSL enforcement (checked December 2026)](https://supabase.com/docs/guides/platform/ssl-enforcement).
- [Supabase database roles and password handling](https://supabase.com/docs/guides/database/postgres/roles).
- [Firebase Authentication JavaScript reference (anonymous sign-in and existing-user reuse)](https://firebase.google.com/docs/reference/js/auth).
- [Firebase AdditionalUserInfo isNewUser indicator](https://firebase.google.com/docs/reference/js/auth.additionaluserinfo).
- [Firebase Admin session revocation](https://firebase.google.com/docs/auth/admin/manage-sessions).
- [Firebase Admin user deletion (checked December 2026)](https://firebase.google.com/docs/auth/admin/manage-users).
- [Firebase CLI account export (checked December 2026)](https://firebase.google.com/docs/cli/auth).
- [Cloud Storage for Firebase error codes (checked December 2026)](https://firebase.google.com/docs/storage/web/handle-errors).
- [Cloud Firestore REST error codes (checked December 2026)](https://firebase.google.com/docs/firestore/use-rest-api).
- [Delete a service account key (checked December 2026)](https://docs.cloud.google.com/iam/docs/keys-create-delete).
- [Google IAM, disable service account keys (checked December 2026)](https://docs.cloud.google.com/iam/docs/keys-disable-enable).
- [Google IAM, list service account keys (checked December 2026)](https://docs.cloud.google.com/iam/docs/keys-list-get).
- [Google IAM, list service accounts (checked December 2026)](https://docs.cloud.google.com/iam/docs/service-accounts-list-edit).
- [Google IAM, short-lived credentials (checked December 2026)](https://docs.cloud.google.com/iam/docs/create-short-lived-credentials-direct).
- [Google IAM, role grants (checked December 2026)](https://docs.cloud.google.com/iam/docs/granting-changing-revoking-access).
- [Cloud Storage signed URLs (checked December 2026)](https://docs.cloud.google.com/storage/docs/access-control/signed-urls).
- [Cloud Storage, manage HMAC keys (checked December 2026)](https://docs.cloud.google.com/storage/docs/authentication/managing-hmackeys).
- [Cloud Asset Inventory, resource search (checked December 2026)](https://docs.cloud.google.com/asset-inventory/docs/search-resources).
- [Cloud Asset Inventory, allow policy search (checked December 2026)](https://docs.cloud.google.com/asset-inventory/docs/search-allow-policies).
- [Cloud Asset Inventory, asset types and their delays (checked December 2026)](https://docs.cloud.google.com/asset-inventory/docs/asset-types).
- [Google Cloud API keys (checked December 2026)](https://docs.cloud.google.com/docs/authentication/api-keys).
- [gcloud, delete an API key (checked December 2026)](https://docs.cloud.google.com/sdk/gcloud/reference/services/api-keys/delete).
- [Google Cloud audit logs (checked December 2026)](https://docs.cloud.google.com/logging/docs/audit).
- [Identity Platform audit logging (checked December 2026)](https://docs.cloud.google.com/identity-platform/docs/audit-logging).
- [Identity Platform, SAML and OIDC providers by program (checked December 2026)](https://docs.cloud.google.com/identity-platform/docs/managing-providers-programmatically).
- [Identity Platform tenants (checked December 2026)](https://docs.cloud.google.com/identity-platform/docs/multi-tenancy-managing-tenants).
- [Firebase custom tokens (checked December 2026)](https://firebase.google.com/docs/auth/admin/create-custom-tokens).
- [Firebase custom claims (checked December 2026)](https://firebase.google.com/docs/auth/admin/custom-claims).
- [Firebase multi-factor users (checked December 2026)](https://firebase.google.com/docs/auth/admin/manage-mfa-users).
- [Firebase Admin UpdateRequest (checked December 2026)](https://firebase.google.com/docs/reference/admin/node/firebase-admin.auth.updaterequest).
- [Firebase EmailAuthProvider (checked December 2026)](https://firebase.google.com/docs/reference/js/auth.emailauthprovider).
- [Firebase session cookies (checked December 2026)](https://firebase.google.com/docs/auth/admin/manage-cookies).
- [Firebase email action links (checked December 2026)](https://firebase.google.com/docs/auth/admin/email-action-links).
- [Firebase web user management, reset email (checked December 2026)](https://firebase.google.com/docs/auth/web/manage-users).
- [Firebase function deletion and default service accounts (checked December 2026)](https://firebase.google.com/docs/functions/manage-functions).
- [Firebase rule deployment (checked December 2026)](https://firebase.google.com/docs/rules/manage-deploy).
- [Firebase Hosting releases and rollback (checked December 2026)](https://firebase.google.com/docs/hosting/manage-hosting-resources).
- [Firebase product-level roles (checked December 2026)](https://firebase.google.com/docs/projects/iam/roles-predefined-product).
- [Firestore backups (checked December 2026)](https://firebase.google.com/docs/firestore/backups).
- [Supabase Storage URL signing keys (checked December 2026)](https://supabase.com/docs/guides/storage/security/signing-keys).
- [Supabase signed upload URLs (checked December 2026)](https://supabase.com/docs/reference/javascript/storage-from-createsigneduploadurl).
- [Supabase Storage, list buckets (checked December 2026)](https://supabase.com/docs/reference/javascript/storage-listbuckets).
- [Supabase Storage, update a bucket (checked December 2026)](https://supabase.com/docs/reference/javascript/storage-updatebucket).
- [Supabase Auth admin, list users (checked December 2026)](https://supabase.com/docs/reference/javascript/auth-admin-listusers).
- [Supabase Auth admin, delete a user (checked December 2026)](https://supabase.com/docs/reference/javascript/auth-admin-deleteuser).
- [Supabase Auth admin, update a user (checked December 2026)](https://supabase.com/docs/reference/javascript/auth-admin-updateuserbyid).
- [Supabase Auth admin, list factors (checked December 2026)](https://supabase.com/docs/reference/javascript/auth-admin-listfactors).
- [Supabase Auth admin, delete a factor (checked December 2026)](https://supabase.com/docs/reference/javascript/auth-admin-deletefactor).
- [Supabase custom sign-in providers (checked December 2026)](https://supabase.com/docs/guides/auth/custom-oauth-providers).
- [Supabase OAuth server and its clients (checked December 2026)](https://supabase.com/docs/guides/auth/oauth-server/getting-started).
- [Supabase identity linking (checked December 2026)](https://supabase.com/docs/guides/auth/auth-identity-linking).
- [Supabase sign-out (checked December 2026)](https://supabase.com/docs/guides/auth/signout).
- [Supabase email links and codes (checked December 2026)](https://supabase.com/docs/guides/auth/auth-email-passwordless).
- [Supabase custom SMTP and the limits of the built-in mail service (checked December 2026)](https://supabase.com/docs/guides/auth/auth-smtp).
- [Supabase phone sign-in (checked December 2026)](https://supabase.com/docs/guides/auth/phone-login).
- [Supabase Auth audit logs (checked December 2026)](https://supabase.com/docs/guides/auth/audit-logs).
- [Supabase database webhooks (checked December 2026)](https://supabase.com/docs/guides/database/webhooks).
- [Supabase database backups (checked December 2026)](https://supabase.com/docs/guides/platform/backups).
- [Supabase Edge Function deployment (checked December 2026)](https://supabase.com/docs/guides/functions/deploy).
- [Supabase Auth server v2.201.0, source code, read and not run (checked December 2026)](https://github.com/supabase/auth/tree/v2.201.0).
- [Supabase Auth server v2.201.0, ban duration (checked December 2026)](https://github.com/supabase/auth/blob/v2.201.0/internal/api/admin.go#L222-L230).
- [Supabase Auth server v2.201.0, admin routes for SAML connections (checked December 2026)](https://github.com/supabase/auth/blob/v2.201.0/internal/api/api.go#L416-L426).
- [Supabase Auth server v2.201.0, refresh tokens and sessions (checked December 2026)](https://github.com/supabase/auth/blob/v2.201.0/internal/models/refresh_token.go#L186-L199).
- [Firebase Storage Admin shareable download URLs](https://firebase.google.com/docs/storage/admin/start).
- [Firebase StorageReference download-token revocation](https://firebase.google.com/docs/reference/kotlin/com/google/firebase/storage/StorageReference).
- [Firebase Storage SDK direct downloads and browser CORS](https://firebase.google.com/docs/storage/web/download-files).
- [curl curl-8_14_1 write-out fields and version requirements (checked October 2026)](https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/write-out.md#L75-L79).
- [curl curl-8_14_1 headers from stdin (checked October 2026)](https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md).
- [ShellCheck v0.11.0 changelog release entry (checked October 2026)](https://github.com/koalaman/shellcheck/blob/v0.11.0/CHANGELOG.md#L1).


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- firebase: Firebase documentation (unknown)
- supabase: Supabase documentation (unknown)
- postgres: PostgreSQL documentation (unknown)
- postgres-view: PostgreSQL invoker-view minimum (15)
- curl: curl (curl-8_14_1)
- shellcheck: ShellCheck (v0.11.0)
- supabase-auth: Supabase Auth server (v2.201.0)

Claims (full source mapping in the JSON block below):

- public-config (REASONED; firebase, supabase): Firebase API keys/config and Supabase publishable/anon keys are public identifiers, not authorization; hosted endpoints handle TLS.
- firebase-ownership (REASONED; firebase): The Firebase documentation advises: require authentication and ownership separately in Firestore, RTDB and Storage. Authentication-only rules do not isolate users.
- firebase-starting (REASONED; firebase): Firestore production and RTDB locked modes deny clients; test templates open data to anyone, for RTDB until a limited trial period ends. Guide advice: inspect expiry and replace open rules.
- firestore-rules (REASONED; firebase): Rules version 2 recursive wildcards match zero or more path items, so one placed directly after the user ID matches the user document too; version 1 excludes it. Unmatched paths deny and overlapping grants can reopen access.
- firestore-fields (REASONED; firebase): An ownership rule alone does not limit fields. keys().hasOnly on create and diff().affectedKeys().hasOnly on update limit a client to named fields. Guide advice: keep role, plan and admin fields out of the lists and out of subcollections that the owner may write. Delete and create again drops other fields.
- rtdb-rules (REASONED; firebase): Owner rules under users.$uid need ancestor grants removed; child rules cannot revoke parent grants or filter parent reads. An owner writes every field below their node.
- firebase-storage (REASONED; firebase): Storage has separate rules; conflicting default prose/example warrants explicit deny-all followed by deliberate owner-path access.
- firebase-download (REASONED; firebase): Storage download URLs are non-expiring bearer credentials unaffected by tighter Rules; revoke tokens and use authorized getBlob/getBytes direct downloads.
- firebase-rule-deploy (REASONED; firebase): Inspect and test deployed rules for every database/bucket/instance; keep local and deployed definitions synchronized. A CLI deployment overwrites the Firestore rules in the console, and a Firestore change can take up to 10 minutes to propagate. Guide advice: save the deployed rules and merge first.
- firebase-server (REASONED; firebase): Admin SDK/server credentials bypass client Rules. Guide advice: keep credentials server-side and apply IAM and caller authorization.
- firebase-callable (REASONED; firebase): Callable ID-token validation is optional authentication; reject missing request.auth, use its UID and validate resource access. First-generation handlers use context.auth.
- firebase-callable-appcheck (REASONED; firebase): onCall enforceAppCheck needs firebase-functions 4.0.0 or newer; App Check does not replace caller/resource authorization.
- firebase-http (REASONED; firebase): onRequest does not inherit callable auth; verify end-user tokens with verifyIdToken or restrict IAM invokers, then authorize the intended principal.
- firebase-appcheck (REASONED; firebase): The Firebase documentation advises: register compatible clients and inspect metrics, then enforce App Check per listed product you use, Authentication among them, and per callable. An enforced product rejects unverified requests. Registration alone enforces nothing.
- firebase-key-restrictions (REASONED; firebase): Apply one app-restriction type per key plus API restrictions; separate platforms and unrelated billable APIs, using the full Firebase product table.
- firebase-anonymous (REASONED; firebase): Anonymous sign-in is opt-in. Guide advice: disable unused providers. Anonymous accounts still satisfy authentication-only Rules.
- firebase-enumeration (REASONED; firebase): Email enumeration protection defaults on only for projects created from September 15, 2023; signup can still return EMAIL_EXISTS.
- firebase-emulators (REASONED; firebase): Emulators default to localhost but missing Firestore/RTDB/Storage Rules configuration means open data. Guide advice: keep listeners, UI, hub, proxies and tunnels private.
- supabase-network (REASONED; supabase): Restrict database/pooler client IPs with Network Restrictions, enforce SSL and protect database-role passwords. Restrictions close shared pooler connections and end direct access from Edge Functions; open direct and dedicated pooler connections stay open until closed. SSL enforcement closes connections without SSL. Restrictions do not cover the HTTPS APIs.
- supabase-grants (REASONED; supabase): Data API access needs grants plus RLS; automatic-grant defaults are transitioning. Table Editor enables RLS, while SQL creation needs explicit enablement. Disabling Automatically expose new tables changes new objects only, and new functions stay callable by every role.
- supabase-select (REASONED; supabase, postgres): The read-only profiles block enables RLS, revokes broad grants, drops the write block's policies and permits authenticated owners SELECT. Guide advice: audit inherited/column grants and existing policies.
- supabase-table-rerun (REASONED; postgres): Revoking all on a table also revokes its column grants, so each profiles block ends other access from the owner's grants at once, and the read-only one removes write grants. BEGIN to COMMIT is all or nothing, and DROP POLICY IF EXISTS lets a block run again. Guide advice: save the present grants and policies first, for the way back. Run 29 December 2026 on plain PostgreSQL 17.12.
- supabase-bypass (REASONED; postgres): With RLS enabled and no policy, ordinary subject roles get no rows; owners normally bypass, as do superusers/BYPASSRLS roles. TRUNCATE is outside RLS.
- supabase-writes (REASONED; supabase, postgres): Guide advice: grant and policy INSERT/UPDATE/DELETE only when intended, and name columns, since policies check the row and not the column: a whole-table grant lets owners change a role or plan column of their own row. UPDATE checks old/new ownership and needs applicable SELECT when reading columns. Delete and insert resets unlisted columns; run 29 December 2026 on plain PostgreSQL 17.12.
- supabase-schemas (REASONED; supabase): public is exposed by default; restrict exposed schemas and deliberately grant schema/object access. Schema selection does not replace RLS.
- supabase-api-disable (REASONED; supabase): Disable an unused Data API to close generated REST endpoints; this does not disable all other services.
- supabase-keys (REASONED; supabase): Publishable keys select anon or authenticated by session; secret and legacy service_role keys bypass RLS and belong only on trusted servers.
- supabase-key-retire (REASONED; supabase): Replacement keys do not disable legacy keys. The Supabase documentation advises: migrate consumers then explicitly deactivate legacy keys, a step that can be reversed; it gives early 2027 for their deprecation. Guide advice: delete compromised secret keys.
- supabase-jwt-retire (REASONED; supabase): Rotation keeps the previous key trusted until revocation. Legacy anon and service_role keys are JWTs signed by the legacy JWT secret: trust in a leaked one ends only when that secret is revoked, which also ends the anon key and user tokens signed with it. Most state changes are throttled for about 5 minutes. Guide advice: account for verifier caches and propagation.
- supabase-signed-urls (REASONED; supabase): Supabase's JWT page both names some pre-signed URLs under the legacy secret and says Storage uses a separate key; the Storage page keeps them valid until expiry. Guide advice: do not count on revoking the legacy secret to end them; rotate and revoke the URL signing key.
- supabase-view-owner (REASONED; postgres, supabase): Views use owner privileges/policies by default; disclosure depends on reachable schemas, grants, query and owner privileges, not anon-key possession alone.
- supabase-view-invoker (REASONED; postgres-view, postgres): PostgreSQL 15+ security_invoker views apply caller policies and require underlying privileges, so callers without them lose the view. ALTER VIEW RESET takes the option away again. CREATE OR REPLACE VIEW replaces the WITH parameters, so a definition without the option removes it. Guide advice: write it into the definition and check it after each migration.
- supabase-view-legacy (REASONED; postgres): PostgreSQL through 14 lacks security_invoker; 14 is unsupported: upgrade. A simple view is updatable, so revoking select alone leaves writes past RLS, and on any release anon and authenticated inherit from PUBLIC: as view owner revoke all from all three and confirm has_table_privilege and has_any_column_privilege are f for both; t means access remains. Unexposed schemas keep views off the API.
- supabase-pg-upgrade (REASONED; supabase): The upgrade to Postgres 17 takes the project offline. Supabase's page advises a pg_dump or recent backup first. Custom roles with md5 passwords cannot connect afterwards until their password is set again. Unsupported extensions and logical replication slots must be dropped, and read replicas deleted, before it.
- supabase-pg-upgrade-more (REASONED; supabase): The upgrade page also names pgcrypto values with unavailable ciphers that fail to decrypt, ltree indexes that miss rows until rebuilt, and GraphQL introspection off by default. A failed upgrade brings the original database back. A project filled by manual pg_dump and pg_restore cannot decrypt old Vault secrets without the old root key.
- supabase-functions (REASONED; supabase, postgres): Prefer INVOKER; Supabase's rule is never to create a DEFINER function in an exposed schema. Restrict execution, use an empty search_path with qualified references and enforce caller authorization including required MFA. CREATE OR REPLACE FUNCTION keeps only owner and permissions, so a definition without search_path removes it. Guide advice: check it after each migration.
- supabase-function-defaults (REASONED; postgres, supabase): New functions grant PUBLIC execution. The PostgreSQL documentation advises: create privileged functions and restrict grants transactionally. Global/default revocations are creator-specific and do not fix existing functions. A policy fails if its caller may not execute a function it calls.
- supabase-http (REASONED; supabase): Guide advice: audit http/pg_net wrappers and revoke unneeded execute grants; constrain callers/destinations/data. Extension enablement alone does not prove exploitable SSRF.
- supabase-vault (REASONED; supabase, postgres): Restrict vault.decrypted_secrets and privileged wrappers and keep Vault unexposed; at-rest encryption cannot prevent authorized plaintext queries. The cited pages do not name the view's owner, and a non-owner revokes only what it has grant options for, so check the table and the column privileges. Run 29 December 2026 on plain PostgreSQL 17.12, with a made-up view of that name.
- supabase-buckets (REASONED; supabase): Private downloads need authorized access or time-limited signed URLs; public buckets bypass retrieval checks but not upload/delete/move/copy controls.
- supabase-storage-policies (REASONED; supabase): Authorize storage.objects separately by bucket and owner path; upload needs INSERT, upsert also SELECT/UPDATE, and deletion needs deliberate permission.
- supabase-realtime-default (REASONED; supabase): Public Realtime channels are allowed by default; disable them project-wide and also set client config.private. Without policies, clients then connect but receive no messages, so create the policies first. Saving Realtime Settings disconnects all connected clients.
- supabase-realtime-policy (REASONED; supabase): Broadcast/Presence receive/send need separate SELECT/INSERT policies on realtime.messages, constrained by topic ownership and extension.
- supabase-changes (REASONED; supabase): Postgres Changes uses source-table authorization; private-channel policies are not universal and DELETE has separate limitations.
- supabase-signup (REASONED; supabase): Disable signup, anonymous sign-ins and unused providers when unwanted; inspect hosted settings instead of assuming universal defaults. Anonymous users hold the authenticated role, so policies for it admit them.
- supabase-cli-auth (REASONED; supabase): CLI enable_signup defaults true and enable_anonymous_sign_ins false; local config edits do not prove hosted settings changed.
- supabase-mfa (REASONED; supabase, postgres): TOTP is available on every plan at writing; enrollment alone does not constrain data. The Supabase documentation advises: require aal2 using a restrictive policy alongside permissive ownership policies. Guide advice: enrol users first, since it shuts out every session without aal2.
- supabase-edge-jwt (REASONED; supabase): Per-function verify_jwt defaults true; --no-verify-jwt disables platform checking and requires handler authentication before protected work.
- supabase-edge-auth (REASONED; supabase): Platform JWT success is not resource authorization and Supabase's pages disagree on whether a new API key passes the check. The Supabase documentation advises: separately authorize users or verify webhook signatures.
- supabase-edge-secrets (REASONED; supabase): Edge environments contain privileged credentials including SUPABASE_SERVICE_ROLE_KEY; protect managed/local secrets, responses, logs and client bundles.
- verify-firestore (REASONED; firebase): Guide advice: compare unsigned/A/B reads and writes to the user document and a nested one, with a successful owner control. An owner's update of a field outside the list must be refused while a listed field changes.
- verify-rtdb (REASONED; firebase): Guide advice: compare unsigned/A/B reads/writes to seeded RTDB owner paths. Ancestor grants expose them while ownership rules deny unauthorized callers.
- verify-firebase-storage (REASONED; firebase): Guide advice: compare unsigned/A/B object reads and uploads; ownership rules must deny unrelated callers while owner operations succeed.
- verify-download-token (REASONED; firebase): Same sessionless download URL works after Rules tightening but must lose bytes after token revocation; owner getBytes remains successful and network/CORS failures are inconclusive.
- verify-tables (REASONED; supabase, postgres, curl): Guide advice: pair unsigned/A/B profiles GETs against seeded rows, using ordinary credentials and required MFA; test intended writes and persisted effects separately. An owner who sets a role, plan or admin column of their own row must be refused, while a listed column still changes.
- verify-views (REASONED; postgres): Guide advice: compare view reads with table boundaries; owner-privileged exposure must close under invoker/revoked access while intended reads or deliberate removal are confirmed. After each migration, check that the view still has security_invoker and the function an empty search_path.
- verify-exposed-list (REASONED; postgres): Guide advice: after each migration, list tables without RLS, views without security_invoker and SECURITY DEFINER functions from the catalogs. The list covers only the schemas that the reader names, not materialized views or foreign tables, and judges no grant or policy. Run 29 December 2026 on plain PostgreSQL 17.12.
- verify-rpc (REASONED; supabase): Guide advice: test every API function overload with valid harmless arguments as unsigned/A/B; unauthorized data or operations must be denied while the intended caller succeeds.
- verify-http (REASONED; supabase): Guide advice: probe HTTP wrappers with a controlled collector and marker; unauthorized fixed calls must emit no request. Commit pg_net fixture transactions before expecting delivery.
- verify-vault (REASONED; supabase, postgres): Guide advice: use a disposable Vault canary to compare exposed/fixed wrappers; inspect function, table and column privileges as supporting evidence.
- verify-storage (REASONED; supabase): Guide advice: compare public URL and A/B private downloads plus intended uploads/upserts; unauthorized callers must receive no bytes or cross-owner writes.
- verify-realtime (REASONED; supabase): Guide advice: compare A/B join, Broadcast and Presence delivery; public-disabled clients lacking private=true must fail, and connection alone is insufficient.
- verify-changes (REASONED; supabase): Guide advice: observe A/B INSERT/UPDATE subscription events against seeded rows. Fixed table authorization withholds unrelated events. Guide advice: evaluate DELETE separately.
- verify-edge (REASONED; supabase): Guide advice: compare no/invalid Bearer without apikey, authorized owners and valid webhook signatures. Distinguish platform 401 from handler authorization and inspect effects/secrets.
- verify-firebase-functions (REASONED; firebase): Guide advice: compare callable requests with valid App Check but missing user auth and A/B operations; HTTP endpoints need separate invalid/valid user or IAM comparisons.
- verify-appcheck (REASONED; firebase): Guide advice: repeat owner requests with/without App Check per product/callable; enforcement must deny missing attestation while compatible clients work.
- verify-api-restrictions (REASONED; firebase): Guide advice: test intended versus excluded apps/referrers after key restrictions, retaining successful intended product traffic.
- verify-emulators (REASONED; firebase): Guide advice: enumerate hub /emulators and sockets, compare missing versus loaded Rules and second-host connectivity, and retain local owner controls.
- verify-firebase-accounts (REASONED; firebase): Guide advice: sign out before each Anonymous signup test and check isNewUser; disabled providers must reject creation. Enumeration tests compare sign-in errors, not EMAIL_EXISTS signup behavior.
- verify-supabase-accounts (REASONED; supabase): Guide advice: fresh signup and anonymous creation must fail under invite-only/anonymous-disabled settings while an invited account still signs in.
- verify-mfa (REASONED; supabase): Guide advice: owner profiles GET with aal1 must yield no protected rows under the restrictive policy, while fresh aal2 returns the seeded owner row.
- verify-key-retirement (REASONED; supabase): Guide advice: compare old/new API keys after explicit deactivation and old/new JWTs after revocation, accounting for propagation and caches. After a leak, read a row that only service_role may read with a new secret key first, then send the old legacy key as Bearer beside a valid publishable key.
- verify-api-removal (REASONED; supabase): Guide advice: previously successful profiles requests must stop returning fixtures after schema removal or Data API disabling; retained schemas need authorized controls.
- verify-bundle (REASONED; supabase): GNU grep scanning for service_role in either case, sb_secret_, private-key headers or eyJ plus 16 token characters yields review candidates, not proof; public anon JWTs are legitimate. The page cited carries the key formats only; grep behaviour rests on the runs in Verify step 6. Guide advice: use a marker control; inspect passwords, JWT secrets, JWK keys and encoded secrets separately.
- scan-exit-status (DEMONSTRATED; supabase): The bundle scan block exits 2 on a guard refusal, 1 on a candidate and 3 on a failed scan, also when grep listed files before the error. A clean scan exits 0. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.
- scan-gnu-grep (DEMONSTRATED; supabase): The bundle scan block refuses with status 2 when grep does not name itself GNU grep. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.
- scan-file-kinds (DEMONSTRATED; supabase): The bundle scan follows links, reads binary files and passes over named pipes. An unreadable file or a broken link gives a failed scan, and a directory without readable text is refused. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.
- scan-alias (DEMONSTRATED; supabase): A grep alias or shell function that adds -I does not hide a marker in a binary file from the bundle scan. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.
- scan-random-files (DEMONSTRATED; supabase): The letters eyJ alone occur by chance in large random files; the whole scan pattern matched none of 48 random files of 1 to 60 MiB. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.
- local-guards (DEMONSTRATED; supabase, shellcheck): Guard tests of 2026-12-31 (UTC) on both blocks as printed refused placeholders and wrong set lines; this shows shell behavior only, not live authorization. The earliest forms exited 0 on a refusal. The tests used a stand-in for curl, never a real service.
- local-syntax (DEMONSTRATED; firebase, supabase, shellcheck): bash -n, ShellCheck 0.11.0 and JSON, TOML and JavaScript parsing passed on 2026-12-31 (UTC); this guide's assessment is that these checks do not compile Firebase Rules, execute SQL or demonstrate services. Only the ShellCheck release is cited.
- supabase-table-check (DEMONSTRATED; postgres): Guide advice: after either profiles block, compare one read-only query, run as the owner, line by line. Run 29 December 2026 on PostgreSQL 17.12 without a network, made-up rows, never on Supabase: each block gave the expected lines and each planted fault showed. It shows no rights gained through another role.
- supabase-third-role-grant (DEMONSTRATED; postgres): In runs on PostgreSQL 17.12, not Supabase, neither profiles block removed a grant that a role with a grant option had made. The owner's cascading revoke of that option removed table grants; a column grant could stay, and went once the owner gave the role that column with grant option and cascade-revoked it. Guide advice: list such grants again afterwards; the way back restores none.
- service-account-key (REASONED; firebase): Guide advice: after a service-account key leaked, delete it and disable its service account. The vendor says that deleting a key does not revoke short-lived credentials issued from it.
- firestore-refusal (REASONED; firebase): The vendor gives PERMISSION_DENIED for a request that the user is not authorized to make.
- storage-refusal (REASONED; firebase): The vendor gives storage/unauthorized where the security rules refuse the action.
- auth-export (REASONED; firebase): firebase auth:export writes the user accounts of a project to a file, with the time of the last sign-in.
- user-deletion-event (REASONED; firebase): A function for user deletion events can run when a user is deleted; deleting many users at once does not run it.
- user-delete-cascade (REASONED; supabase): Rows of a table that refers to auth.users with on delete cascade are removed with the user.
- supabase-sessions (REASONED; supabase): The sessions page says that a session lasts indefinitely by default and that refresh tokens never expire. Guide advice: once a leaked server key is dead, close the app, end every user's sessions, look for changes, then end the sessions and look again.
- leak-list-firebase (REASONED; firebase): Guide advice, not run: after a service-account key leaked, end the key, close the app, end all sessions, replace other secrets, undo what was added, set values and passwords right, then wait and look twice more. Admins get new accounts and their old ones stay disabled; other users are disabled during the last wait. The list does not prove that the holder is out; a changed address can stay unseen.
- leak-key-tokens (REASONED; firebase): Deleting or disabling a service account key does not revoke short-lived credentials issued from it. Disabling or deleting the service account does, and every workload that uses the account then loses access.
- leak-token-creator (REASONED; firebase): With the role Service Account Token Creator on a service account, a caller can make tokens for that account. Such an access token lasts at most 1 hour by default, and up to 12 hours where an organization policy allows it.
- leak-gcs-signed-url (REASONED; firebase): A Cloud Storage signed URL lasts at most 7 days, and the account that signed it must be neither disabled nor deleted. Guide reasoning, not run: it could work again once a disabled account is enabled, so leave that account off.
- leak-custom-tokens (REASONED; firebase): A custom token expires after one hour, can name any user, bypasses multi-factor sign-in and can carry claims that override stored ones. Signing through a role needs iam.serviceAccounts.signBlob. The vendor advises to grant such a role only on specific service accounts, never on the project.
- leak-list-accounts (REASONED; firebase): gcloud iam service-accounts list shows the service accounts of a project, and gcloud iam service-accounts keys list the keys of one account. The key list can show keys that Google made.
- leak-hmac-keys (REASONED; firebase): gcloud storage hmac list shows the HMAC keys of a project with their state and service account. A key must be inactive before it can be deleted, and a change of state can take up to 3 minutes.
- leak-role-grants (REASONED; firebase): The IAM page of the Google Cloud console shows who has roles on a project, inherited ones too. Grants that Google provides show with a checkbox.
- leak-asset-policies (REASONED; firebase): Cloud Asset Inventory names service accounts among its resource types and says that IAM policies can be attached to all supported types; policy data can be about 36 hours old. gcloud asset search-all-iam-policies searches them once the API is enabled. Guide reading, not run: a search of the policies covers single service accounts.
- leak-asset-search (REASONED; firebase): gcloud asset search-all-resources lists the resources within a scope once the Cloud Asset Inventory API is enabled, but not all resources can be searched. Data on functions is synchronized every 7 hours, and IAM data can be up to 7 days old.
- leak-api-keys (REASONED; firebase): gcloud services api-keys list shows the API keys of a project, and gcloud services api-keys delete deletes one. A key that is bound to a service account works in a similar way to a long-lived access token.
- leak-functions (REASONED; firebase): Deployed functions can be deleted with the Firebase CLI. By default, functions run as the Compute Engine or App Engine default service account.
- leak-audit-logs (REASONED; firebase): Admin Activity audit logs are always written; Data Access audit logs are off by default except for BigQuery. Identity Platform lists SignUp and changes to settings, providers and tenants under the first, and UploadAccount and SetAccountInfo under the second.
- leak-providers-tenants (REASONED; firebase): The Admin SDK can list and delete SAML and OIDC sign-in providers, and list and delete tenants.
- leak-user-values (REASONED; firebase): The Admin SDK can list all users, and change the email address, phone number, password, verified and disabled flags, custom claims and second factors of a user, and unlink sign-in providers.
- leak-password-provider (REASONED; firebase): The provider ID of email and password sign-in is password, also for sign-in by email link.
- leak-fb-sessions (REASONED; firebase): A Firebase ID token lasts an hour. The Admin SDK revokes the refresh tokens of a user, and tokensValidAfterTime shows since when. Session cookies can last up to 2 weeks and can be checked for revocation.
- leak-fb-links (REASONED; firebase): The Admin SDK can make password reset and sign-in links; the page names no life for them. A reset email can be sent to a user from the web SDK.
- leak-fb-restore (REASONED; firebase): Rules deployed from a project folder overwrite the deployed ones. Firestore can make scheduled backups.
- leak-fb-website (REASONED; firebase): The role Firebase Hosting Admin gives full read and write access to Hosting resources, and Firebase App Hosting Admin to App Hosting resources. The live channel of a Hosting site can be rolled back to a previous release. Guide assessment, not run: a leaked key with such rights could change the website.
- leak-fb-auth-role (REASONED; firebase): The role Firebase Authentication Admin gives full read and write access to Authentication resources. Its listed permissions name none for tenants; listing tenants needs identitytoolkit.tenants.list.
- leak-list-supabase (REASONED; supabase): Guide advice, not run: after a server key leaked, end the key, close the app and your servers, end all sessions, replace other secrets, undo what was added, set values and passwords right, then wait and look twice more. Admins get new accounts, the old ones stay blocked; other users are blocked during the last wait. The list does not prove that the holder is out; a changed address can stay unseen.
- leak-sb-signed-urls (REASONED; supabase): Rotating and then revoking the URL signing key ends all signed URLs, for download and upload; the rotation alone ends none. The CDN cache can still serve one that was used before. A revoked key that is moved back to standby is accepted again.
- leak-sb-buckets (REASONED; supabase): listBuckets returns the details of all buckets, and updateBucket changes a bucket, its public setting among others.
- leak-sb-realtime (REASONED; supabase): Turning off the Realtime service disconnects connected clients and rejects new connections. A public Realtime connection lasts at most 24 hours unless it is upgraded to user-level authentication.
- leak-sb-users (REASONED; supabase): Auth admin methods list, change and delete users, without confirmation flows for a change, and list and delete the second factors of a user.
- leak-sb-providers (REASONED; supabase): Auth admin methods list custom sign-in providers and OAuth clients, and delete custom providers. OAuth clients can be added in the Dashboard under Authentication, OAuth Apps; the page cited shows no deletion.
- leak-sb-identities (REASONED; supabase): A signed-in user with at least 2 linked identities can unlink one. Setting a password adds password sign-in to an account made with an OAuth provider. The tables auth.users and auth.identities can be read in the SQL editor.
- leak-sb-ban (REASONED; supabase): A temporary ban blocks sign-in for its duration and does not revoke existing sessions. The page on updateUserById shows a ban_duration of 876000h as a ban of 100 years.
- leak-sb-ban-code (REASONED; supabase-auth): Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: the ban_duration value none lifts a ban, and banned_until holds the end of one.
- leak-sb-saml-code (REASONED; supabase-auth): Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: a server key can add, change and remove SAML connections through the admin routes.
- leak-sb-signout (REASONED; supabase): A sign-out removes the affected sessions from the database and destroys their refresh tokens; access tokens work until they expire. Guide reasoning, not run: deleting all rows of auth.sessions does the same for all users.
- leak-sb-sessions-code (REASONED; supabase-auth): Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: refresh tokens, those of OAuth clients too, are removed with their row in auth.sessions, and a token without a session is refused.
- leak-sb-links (REASONED; supabase): Email links and codes expire after 1 hour by default, and the setting Email OTP expiration changes that. A user can sign in with a code sent by SMS where phone sign-in is on. Without a custom SMTP server, Supabase refuses mail to addresses outside the project's team. With one enabled in the Dashboard, the limit starts at 30 emails per hour.
- leak-sb-records (REASONED; supabase): Auth audit logs record password changes. Their page names passkeys and says that the ip column of auth.sessions shows the IP address of a session. Database backups hold no files of Storage.
- leak-sb-code-routes (REASONED; supabase): Database webhooks are database triggers. Edge Functions are deployed with supabase functions deploy. Guide reasoning, not run: a server key alone cannot make grants, functions, webhooks, database roles or cron jobs unless a function of the project runs SQL.
- verify-leak-lists (REASONED; supabase, firebase): Guide advice: on a test project, make a session, a signed URL, a user and, on Supabase, a public bucket, check that each works, then work through the list. Afterwards the session must not renew, the user must not sign in, and the URL and the bucket must return no file.

````json
{
  "schema": 1,
  "checked": "2026-10-19",
  "documentation_checked": "2026-09",
  "body_sha256": "e8bc462084c2c7f6a4f758dc364937582ed0f9f153a797ff9c1b432e654a4669",
  "components": {
    "firebase": {
      "name": "Firebase documentation",
      "basis": "unknown",
      "sources": {
        "sd8d2b0ea5ed5": "https://docs.cloud.google.com/iam/docs/keys-disable-enable",
        "s124b58e7a3a5": "https://docs.cloud.google.com/iam/docs/keys-list-get",
        "sa1bb653ccfab": "https://docs.cloud.google.com/iam/docs/service-accounts-list-edit",
        "s3eb60b55b6fe": "https://docs.cloud.google.com/iam/docs/create-short-lived-credentials-direct",
        "s0cf2b149ac7a": "https://docs.cloud.google.com/iam/docs/granting-changing-revoking-access",
        "sf0e50620cb0f": "https://docs.cloud.google.com/storage/docs/access-control/signed-urls",
        "s848984809302": "https://docs.cloud.google.com/storage/docs/authentication/managing-hmackeys",
        "se5773b08f2f1": "https://docs.cloud.google.com/asset-inventory/docs/search-resources",
        "sc438a01660eb": "https://docs.cloud.google.com/asset-inventory/docs/asset-types",
        "s4b6eb8032cb5": "https://docs.cloud.google.com/docs/authentication/api-keys",
        "sed11c1357a98": "https://docs.cloud.google.com/sdk/gcloud/reference/services/api-keys/delete",
        "sc27d52b48112": "https://docs.cloud.google.com/logging/docs/audit",
        "sf1225dff1397": "https://docs.cloud.google.com/identity-platform/docs/audit-logging",
        "s9a9e20519b8c": "https://docs.cloud.google.com/identity-platform/docs/managing-providers-programmatically",
        "sf3774c7fac8c": "https://docs.cloud.google.com/identity-platform/docs/multi-tenancy-managing-tenants",
        "s6e010fd393fc": "https://firebase.google.com/docs/auth/admin/create-custom-tokens",
        "s5f0b110042a0": "https://firebase.google.com/docs/auth/admin/custom-claims",
        "s1b50d9b3566e": "https://firebase.google.com/docs/auth/admin/manage-mfa-users",
        "s0b1e9e0c1fd5": "https://firebase.google.com/docs/reference/admin/node/firebase-admin.auth.updaterequest",
        "s182e82e439b8": "https://firebase.google.com/docs/reference/js/auth.emailauthprovider",
        "s79fab5c83991": "https://firebase.google.com/docs/auth/admin/manage-cookies",
        "sc146de46d799": "https://firebase.google.com/docs/auth/admin/email-action-links",
        "s60ad0b6d870c": "https://firebase.google.com/docs/auth/web/manage-users",
        "se04981b79aba": "https://firebase.google.com/docs/functions/manage-functions",
        "s9b8b22db385c": "https://firebase.google.com/docs/rules/manage-deploy",
        "s24e37872263f": "https://firebase.google.com/docs/firestore/backups",
        "s31829ac3399f": "https://docs.cloud.google.com/asset-inventory/docs/search-allow-policies",
        "sd26a0d7bdc14": "https://firebase.google.com/docs/hosting/manage-hosting-resources",
        "scc5b426e2090": "https://firebase.google.com/docs/projects/iam/roles-predefined-product",
        "s940733456e40": "https://firebase.google.com/docs/auth/admin/manage-users",
        "s0c210b316311": "https://firebase.google.com/docs/cli/auth",
        "s284a0e5763f0": "https://firebase.google.com/docs/storage/web/handle-errors",
        "s0c59708ffdea": "https://firebase.google.com/docs/firestore/use-rest-api",
        "sec9a1ebb66bf": "https://docs.cloud.google.com/iam/docs/keys-create-delete",
        "s100c2cdbdd59": "https://firebase.google.com/docs/rules",
        "s53bfe8b21868": "https://firebase.google.com/docs/rules/basics",
        "s622d3bb0665b": "https://firebase.google.com/docs/firestore/quickstart",
        "sb2c933c841ef": "https://firebase.google.com/docs/database/web/start",
        "s7bd11c22c7ce": "https://firebase.google.com/docs/firestore/security/rules-structure",
        "sa6b1c4933e6a": "https://firebase.google.com/docs/database/security/core-syntax",
        "s0a7f54463abd": "https://firebase.google.com/docs/storage/security/core-syntax",
        "sd6071548f6fe": "https://firebase.google.com/docs/firestore/security/get-started",
        "s14872143a9e8": "https://firebase.google.com/docs/storage/security/get-started",
        "sc8f214d059d2": "https://firebase.google.com/docs/functions/callable",
        "s79da8f65f90a": "https://firebase.google.com/docs/functions/callable-reference",
        "s9a86df9623a6": "https://firebase.google.com/docs/functions/1st-gen/callable-1st",
        "s49f78d054708": "https://firebase.google.com/docs/auth/admin/verify-id-tokens",
        "s1bb711c9afeb": "https://firebase.google.com/docs/functions/http-events",
        "sc9f86ea271f6": "https://firebase.google.com/docs/reference/functions/2nd-gen/node/firebase-functions.https.httpsoptions",
        "sb0ff8f1726f7": "https://firebase.google.com/docs/app-check/cloud-functions",
        "sa71e958c99df": "https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider",
        "sba7129c83405": "https://firebase.google.com/docs/app-check/enable-enforcement",
        "safeed4cd2b67": "https://firebase.google.com/docs/projects/api-keys",
        "sc78d5eb59b65": "https://docs.cloud.google.com/api-keys/docs/add-restrictions-api-keys",
        "sb0d26775f3b4": "https://firebase.google.com/docs/web/learn-more",
        "s77e2cbd8a29a": "https://firebase.google.com/docs/auth/web/anonymous-auth",
        "s06808e4b6965": "https://docs.cloud.google.com/identity-platform/docs/admin/email-enumeration-protection",
        "sd8a1bda29f5c": "https://firebase.google.com/docs/emulator-suite/install_and_configure",
        "s69d9721c7f29": "https://firebase.google.com/docs/emulator-suite/use_hosting",
        "s8c90f9f6c7fa": "https://firebase.google.com/docs/reference/js/auth",
        "s8c8336ec252e": "https://firebase.google.com/docs/reference/js/auth.additionaluserinfo",
        "s142e56472093": "https://firebase.google.com/docs/auth/admin/manage-sessions",
        "s9b7e57b472c7": "https://firebase.google.com/docs/storage/admin/start",
        "sa0584b797732": "https://firebase.google.com/docs/reference/kotlin/com/google/firebase/storage/StorageReference",
        "sfd1e7412abf6": "https://firebase.google.com/docs/storage/web/download-files",
        "s998453c20e64": "https://firebase.google.com/docs/firestore/security/rules-fields"
      }
    },
    "supabase": {
      "name": "Supabase documentation",
      "basis": "unknown",
      "sources": {
        "s0a05df153bf6": "https://supabase.com/docs/guides/storage/security/signing-keys",
        "s9ec802a89e99": "https://supabase.com/docs/reference/javascript/storage-from-createsigneduploadurl",
        "sd04054b755e7": "https://supabase.com/docs/reference/javascript/storage-listbuckets",
        "s2bbef58e35e9": "https://supabase.com/docs/reference/javascript/storage-updatebucket",
        "sd65fee327008": "https://supabase.com/docs/reference/javascript/auth-admin-listusers",
        "s514275efd218": "https://supabase.com/docs/reference/javascript/auth-admin-deleteuser",
        "sc994a65dc3e5": "https://supabase.com/docs/reference/javascript/auth-admin-updateuserbyid",
        "s9ae938157bd5": "https://supabase.com/docs/reference/javascript/auth-admin-listfactors",
        "s72c4b2a42d9c": "https://supabase.com/docs/reference/javascript/auth-admin-deletefactor",
        "s9893fb74cd2b": "https://supabase.com/docs/guides/auth/custom-oauth-providers",
        "s8a0ecf40b28e": "https://supabase.com/docs/guides/auth/oauth-server/getting-started",
        "s3a684238956f": "https://supabase.com/docs/guides/auth/auth-identity-linking",
        "s70175235e475": "https://supabase.com/docs/guides/auth/signout",
        "sb22932ba1b89": "https://supabase.com/docs/guides/auth/auth-email-passwordless",
        "s9cc7945103ba": "https://supabase.com/docs/guides/auth/auth-smtp",
        "sf0ef59d1b735": "https://supabase.com/docs/guides/auth/phone-login",
        "s7788055cd7fa": "https://supabase.com/docs/guides/auth/audit-logs",
        "s365889ef8b83": "https://supabase.com/docs/guides/database/webhooks",
        "s4058a27c7619": "https://supabase.com/docs/guides/platform/backups",
        "sa20ed882f4a3": "https://supabase.com/docs/guides/functions/deploy",
        "s1b25cd04542d": "https://supabase.com/docs/guides/auth/sessions",
        "sfdc2dd49accb": "https://supabase.com/docs/guides/auth/managing-user-data",
        "s65d5b8043bad": "https://supabase.com/docs/guides/getting-started/api-keys",
        "s46cff2590323": "https://supabase.com/docs/guides/database/postgres/row-level-security",
        "s741468ff35a9": "https://supabase.com/docs/guides/auth/auth-mfa",
        "s6d5cf2d4dbf3": "https://supabase.com/docs/guides/api/securing-your-api",
        "s20ef046ac646": "https://supabase.com/docs/guides/api/using-custom-schemas",
        "sa946354db383": "https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys",
        "sfc2f9ae0232b": "https://supabase.com/docs/guides/auth/signing-keys",
        "s8405a9fb4b74": "https://supabase.com/docs/guides/database/functions",
        "s13da01bbbba5": "https://supabase.com/docs/guides/database/extensions/http",
        "s76740bffcb32": "https://supabase.com/docs/guides/database/extensions/pg_net",
        "s47bb8fa3e14e": "https://supabase.com/docs/guides/database/vault",
        "s1567fb838f20": "https://supabase.com/docs/guides/storage/buckets/fundamentals",
        "sdba7d7b6dcf8": "https://supabase.com/docs/guides/storage/security/access-control",
        "s9e1484f46eff": "https://supabase.com/docs/guides/storage/schema/helper-functions",
        "sc29febbb230e": "https://supabase.com/docs/guides/storage/serving/downloads",
        "see2d3be99ebd": "https://supabase.com/docs/guides/storage/uploads/standard-uploads",
        "s5674b1057e14": "https://supabase.com/docs/guides/realtime/settings",
        "s84efad0ba39d": "https://supabase.com/docs/guides/realtime/authorization",
        "s694eab64f2ec": "https://supabase.com/docs/guides/realtime/postgres-changes",
        "sc797f0b63472": "https://supabase.com/docs/guides/auth/general-configuration",
        "s3a5e39fe7b4d": "https://supabase.com/docs/guides/local-development/cli/config",
        "sa2dd4637969e": "https://supabase.com/docs/guides/auth/passwords",
        "sad79d4d1b6ee": "https://supabase.com/docs/guides/auth/auth-anonymous",
        "s182755725d74": "https://supabase.com/docs/guides/auth/auth-mfa/totp",
        "s92b405dc3c7e": "https://supabase.com/docs/reference/javascript/select",
        "s087c8cf42ab0": "https://supabase.com/docs/reference/javascript/rpc",
        "s7dfbb47b5d20": "https://supabase.com/docs/reference/cli/supabase-functions-deploy",
        "sf7d438b8c080": "https://supabase.com/docs/guides/functions/auth",
        "se52bbd097033": "https://supabase.com/docs/guides/functions/auth-headers",
        "sb3c4c0993e14": "https://supabase.com/docs/guides/functions/secrets",
        "sb787b5d63633": "https://supabase.com/docs/guides/platform/network-restrictions",
        "s83e15676e1ff": "https://supabase.com/docs/guides/platform/ssl-enforcement",
        "sf69cafb4bc6c": "https://supabase.com/docs/guides/database/postgres/roles",
        "s64f26057d43a": "https://supabase.com/docs/guides/platform/upgrading"
      }
    },
    "postgres": {
      "name": "PostgreSQL documentation",
      "basis": "unknown",
      "sources": {
        "s13c54ab9cc6b": "https://www.postgresql.org/docs/current/sql-createview.html",
        "saa99ef28f60f": "https://www.postgresql.org/docs/current/sql-alterview.html",
        "sb6224f4ac866": "https://www.postgresql.org/docs/current/sql-revoke.html",
        "se9846041ce1f": "https://www.postgresql.org/docs/current/ddl-rowsecurity.html",
        "s8e65a2f3f2bb": "https://www.postgresql.org/docs/current/sql-createpolicy.html",
        "sec39c317b06f": "https://www.postgresql.org/docs/current/sql-createfunction.html",
        "s0fe66d71aa10": "https://www.postgresql.org/docs/current/sql-alterfunction.html",
        "s04e81888353f": "https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html",
        "sc39eceeac711": "https://www.postgresql.org/docs/current/functions-info.html",
        "s544607d71e2f": "https://www.postgresql.org/support/versioning/",
        "s01c937704d0e": "https://www.postgresql.org/docs/17/sql-grant.html",
        "s5a70e2fef7b7": "https://www.postgresql.org/docs/17/sql-droppolicy.html",
        "s6c903f16d7d2": "https://www.postgresql.org/docs/17/sql-begin.html",
        "s1d3037588891": "https://www.postgresql.org/docs/17/tutorial-transactions.html",
        "s22d9de9251f9": "https://www.postgresql.org/docs/17/functions-string.html",
        "s90142a51c478": "https://www.postgresql.org/docs/17/view-pg-policies.html",
        "s4aa359b78352": "https://www.postgresql.org/docs/17/catalog-pg-class.html",
        "sb1e5addf8644": "https://www.postgresql.org/docs/17/catalog-pg-proc.html",
        "sc266d1a94bec": "https://www.postgresql.org/docs/17/catalog-pg-namespace.html"
      }
    },
    "postgres-view": {
      "name": "PostgreSQL invoker-view minimum",
      "basis": "15",
      "sources": {
        "s14443e063ef1": "https://www.postgresql.org/docs/release/15.0/"
      }
    },
    "curl": {
      "name": "curl",
      "basis": "curl-8_14_1",
      "sources": {
        "s5e1383feef7d": "https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/write-out.md#L75-L79",
        "s3db522258e44": "https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md"
      }
    },
    "shellcheck": {
      "name": "ShellCheck",
      "basis": "v0.11.0",
      "sources": {
        "sf994764bf270": "https://github.com/koalaman/shellcheck/blob/v0.11.0/CHANGELOG.md#L1"
      }
    },
    "supabase-auth": {
      "name": "Supabase Auth server",
      "basis": "v2.201.0",
      "sources": {
        "sb1ab8c789ea6": "https://github.com/supabase/auth/tree/v2.201.0",
        "sbac33189a803": "https://github.com/supabase/auth/blob/v2.201.0/internal/api/admin.go#L222-L230",
        "sf60bd247e84e": "https://github.com/supabase/auth/blob/v2.201.0/internal/api/api.go#L416-L426",
        "s1d195a4f1f97": "https://github.com/supabase/auth/blob/v2.201.0/internal/models/refresh_token.go#L186-L199"
      }
    }
  },
  "claims": {
    "public-config": {"text": "Firebase API keys/config and Supabase publishable/anon keys are public identifiers, not authorization; hosted endpoints handle TLS.", "components": ["firebase", "supabase"], "sources": ["firebase:safeed4cd2b67", "firebase:sb0d26775f3b4", "supabase:s65d5b8043bad"], "status": "REASONED"},
    "firebase-ownership": {"text": "The Firebase documentation advises: require authentication and ownership separately in Firestore, RTDB and Storage. Authentication-only rules do not isolate users.", "components": ["firebase"], "sources": ["firebase:s100c2cdbdd59", "firebase:s53bfe8b21868"], "status": "REASONED"},
    "firebase-starting": {"text": "Firestore production and RTDB locked modes deny clients; test templates open data to anyone, for RTDB until a limited trial period ends. Guide advice: inspect expiry and replace open rules.", "components": ["firebase"], "sources": ["firebase:s622d3bb0665b", "firebase:sb2c933c841ef"], "status": "REASONED"},
    "firestore-rules": {"text": "Rules version 2 recursive wildcards match zero or more path items, so one placed directly after the user ID matches the user document too; version 1 excludes it. Unmatched paths deny and overlapping grants can reopen access.", "components": ["firebase"], "sources": ["firebase:s7bd11c22c7ce"], "status": "REASONED"},
    "firestore-fields": {"text": "An ownership rule alone does not limit fields. keys().hasOnly on create and diff().affectedKeys().hasOnly on update limit a client to named fields. Guide advice: keep role, plan and admin fields out of the lists and out of subcollections that the owner may write. Delete and create again drops other fields.", "components": ["firebase"], "sources": ["firebase:s998453c20e64"], "status": "REASONED"},
    "rtdb-rules": {"text": "Owner rules under users.$uid need ancestor grants removed; child rules cannot revoke parent grants or filter parent reads. An owner writes every field below their node.", "components": ["firebase"], "sources": ["firebase:sa6b1c4933e6a"], "status": "REASONED"},
    "firebase-storage": {"text": "Storage has separate rules; conflicting default prose/example warrants explicit deny-all followed by deliberate owner-path access.", "components": ["firebase"], "sources": ["firebase:s53bfe8b21868", "firebase:s0a7f54463abd"], "status": "REASONED"},
    "firebase-download": {"text": "Storage download URLs are non-expiring bearer credentials unaffected by tighter Rules; revoke tokens and use authorized getBlob/getBytes direct downloads.", "components": ["firebase"], "sources": ["firebase:s9b7e57b472c7", "firebase:sa0584b797732", "firebase:sfd1e7412abf6"], "status": "REASONED"},
    "firebase-rule-deploy": {"text": "Inspect and test deployed rules for every database/bucket/instance; keep local and deployed definitions synchronized. A CLI deployment overwrites the Firestore rules in the console, and a Firestore change can take up to 10 minutes to propagate. Guide advice: save the deployed rules and merge first.", "components": ["firebase"], "sources": ["firebase:sd6071548f6fe", "firebase:s14872143a9e8"], "status": "REASONED"},
    "firebase-server": {"text": "Admin SDK/server credentials bypass client Rules. Guide advice: keep credentials server-side and apply IAM and caller authorization.", "components": ["firebase"], "sources": ["firebase:s7bd11c22c7ce"], "status": "REASONED"},
    "firebase-callable": {"text": "Callable ID-token validation is optional authentication; reject missing request.auth, use its UID and validate resource access. First-generation handlers use context.auth.", "components": ["firebase"], "sources": ["firebase:s79da8f65f90a", "firebase:sc8f214d059d2", "firebase:s9a86df9623a6"], "status": "REASONED"},
    "firebase-callable-appcheck": {"text": "onCall enforceAppCheck needs firebase-functions 4.0.0 or newer; App Check does not replace caller/resource authorization.", "components": ["firebase"], "sources": ["firebase:sb0ff8f1726f7"], "status": "REASONED"},
    "firebase-http": {"text": "onRequest does not inherit callable auth; verify end-user tokens with verifyIdToken or restrict IAM invokers, then authorize the intended principal.", "components": ["firebase"], "sources": ["firebase:s49f78d054708", "firebase:s1bb711c9afeb", "firebase:sc9f86ea271f6"], "status": "REASONED"},
    "firebase-appcheck": {"text": "The Firebase documentation advises: register compatible clients and inspect metrics, then enforce App Check per listed product you use, Authentication among them, and per callable. An enforced product rejects unverified requests. Registration alone enforces nothing.", "components": ["firebase"], "sources": ["firebase:sa71e958c99df", "firebase:sba7129c83405", "firebase:sb0ff8f1726f7"], "status": "REASONED"},
    "firebase-key-restrictions": {"text": "Apply one app-restriction type per key plus API restrictions; separate platforms and unrelated billable APIs, using the full Firebase product table.", "components": ["firebase"], "sources": ["firebase:sc78d5eb59b65", "firebase:safeed4cd2b67"], "status": "REASONED"},
    "firebase-anonymous": {"text": "Anonymous sign-in is opt-in. Guide advice: disable unused providers. Anonymous accounts still satisfy authentication-only Rules.", "components": ["firebase"], "sources": ["firebase:s77e2cbd8a29a"], "status": "REASONED"},
    "firebase-enumeration": {"text": "Email enumeration protection defaults on only for projects created from September 15, 2023; signup can still return EMAIL_EXISTS.", "components": ["firebase"], "sources": ["firebase:s06808e4b6965"], "status": "REASONED"},
    "firebase-emulators": {"text": "Emulators default to localhost but missing Firestore/RTDB/Storage Rules configuration means open data. Guide advice: keep listeners, UI, hub, proxies and tunnels private.", "components": ["firebase"], "sources": ["firebase:sd8a1bda29f5c", "firebase:s69d9721c7f29"], "status": "REASONED"},
    "supabase-network": {"text": "Restrict database/pooler client IPs with Network Restrictions, enforce SSL and protect database-role passwords. Restrictions close shared pooler connections and end direct access from Edge Functions; open direct and dedicated pooler connections stay open until closed. SSL enforcement closes connections without SSL. Restrictions do not cover the HTTPS APIs.", "components": ["supabase"], "sources": ["supabase:sb787b5d63633", "supabase:s83e15676e1ff", "supabase:sf69cafb4bc6c"], "status": "REASONED"},
    "supabase-grants": {"text": "Data API access needs grants plus RLS; automatic-grant defaults are transitioning. Table Editor enables RLS, while SQL creation needs explicit enablement. Disabling Automatically expose new tables changes new objects only, and new functions stay callable by every role.", "components": ["supabase"], "sources": ["supabase:s6d5cf2d4dbf3"], "status": "REASONED"},
    "supabase-select": {"text": "The read-only profiles block enables RLS, revokes broad grants, drops the write block's policies and permits authenticated owners SELECT. Guide advice: audit inherited/column grants and existing policies.", "components": ["supabase", "postgres"], "sources": ["supabase:s46cff2590323", "postgres:s8e65a2f3f2bb"], "status": "REASONED"},
    "supabase-table-rerun": {"text": "Revoking all on a table also revokes its column grants, so each profiles block ends other access from the owner's grants at once, and the read-only one removes write grants. BEGIN to COMMIT is all or nothing, and DROP POLICY IF EXISTS lets a block run again. Guide advice: save the present grants and policies first, for the way back. Run 29 December 2026 on plain PostgreSQL 17.12.", "components": ["postgres"], "sources": ["postgres:sb6224f4ac866", "postgres:s6c903f16d7d2", "postgres:s1d3037588891", "postgres:s5a70e2fef7b7", "postgres:s90142a51c478", "postgres:s4aa359b78352", "postgres:sc39eceeac711", "postgres:s22d9de9251f9"], "status": "REASONED"},
    "supabase-bypass": {"text": "With RLS enabled and no policy, ordinary subject roles get no rows; owners normally bypass, as do superusers/BYPASSRLS roles. TRUNCATE is outside RLS.", "components": ["postgres"], "sources": ["postgres:se9846041ce1f"], "status": "REASONED"},
    "supabase-writes": {"text": "Guide advice: grant and policy INSERT/UPDATE/DELETE only when intended, and name columns, since policies check the row and not the column: a whole-table grant lets owners change a role or plan column of their own row. UPDATE checks old/new ownership and needs applicable SELECT when reading columns. Delete and insert resets unlisted columns; run 29 December 2026 on plain PostgreSQL 17.12.", "components": ["supabase", "postgres"], "sources": ["supabase:s46cff2590323", "postgres:s8e65a2f3f2bb", "postgres:s01c937704d0e"], "status": "REASONED"},
    "supabase-schemas": {"text": "public is exposed by default; restrict exposed schemas and deliberately grant schema/object access. Schema selection does not replace RLS.", "components": ["supabase"], "sources": ["supabase:s20ef046ac646"], "status": "REASONED"},
    "supabase-api-disable": {"text": "Disable an unused Data API to close generated REST endpoints; this does not disable all other services.", "components": ["supabase"], "sources": ["supabase:s6d5cf2d4dbf3"], "status": "REASONED"},
    "supabase-keys": {"text": "Publishable keys select anon or authenticated by session; secret and legacy service_role keys bypass RLS and belong only on trusted servers.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "REASONED"},
    "supabase-key-retire": {"text": "Replacement keys do not disable legacy keys. The Supabase documentation advises: migrate consumers then explicitly deactivate legacy keys, a step that can be reversed; it gives early 2027 for their deprecation. Guide advice: delete compromised secret keys.", "components": ["supabase"], "sources": ["supabase:sa946354db383"], "status": "REASONED"},
    "supabase-jwt-retire": {"text": "Rotation keeps the previous key trusted until revocation. Legacy anon and service_role keys are JWTs signed by the legacy JWT secret: trust in a leaked one ends only when that secret is revoked, which also ends the anon key and user tokens signed with it. Most state changes are throttled for about 5 minutes. Guide advice: account for verifier caches and propagation.", "components": ["supabase"], "sources": ["supabase:sfc2f9ae0232b"], "status": "REASONED"},
    "supabase-signed-urls": {"text": "Supabase's JWT page both names some pre-signed URLs under the legacy secret and says Storage uses a separate key; the Storage page keeps them valid until expiry. Guide advice: do not count on revoking the legacy secret to end them; rotate and revoke the URL signing key.", "components": ["supabase"], "sources": ["supabase:sfc2f9ae0232b", "supabase:sc29febbb230e", "supabase:s0a05df153bf6"], "status": "REASONED"},
    "supabase-view-owner": {"text": "Views use owner privileges/policies by default; disclosure depends on reachable schemas, grants, query and owner privileges, not anon-key possession alone.", "components": ["postgres", "supabase"], "sources": ["postgres:s13c54ab9cc6b", "supabase:s46cff2590323"], "status": "REASONED"},
    "supabase-view-invoker": {"text": "PostgreSQL 15+ security_invoker views apply caller policies and require underlying privileges, so callers without them lose the view. ALTER VIEW RESET takes the option away again. CREATE OR REPLACE VIEW replaces the WITH parameters, so a definition without the option removes it. Guide advice: write it into the definition and check it after each migration.", "components": ["postgres-view", "postgres"], "sources": ["postgres-view:s14443e063ef1", "postgres:saa99ef28f60f", "postgres:s13c54ab9cc6b"], "status": "REASONED"},
    "supabase-view-legacy": {"text": "PostgreSQL through 14 lacks security_invoker; 14 is unsupported: upgrade. A simple view is updatable, so revoking select alone leaves writes past RLS, and on any release anon and authenticated inherit from PUBLIC: as view owner revoke all from all three and confirm has_table_privilege and has_any_column_privilege are f for both; t means access remains. Unexposed schemas keep views off the API.", "components": ["postgres"], "sources": ["postgres:s13c54ab9cc6b", "postgres:sb6224f4ac866", "postgres:sc39eceeac711", "postgres:s544607d71e2f"], "status": "REASONED"},
    "supabase-pg-upgrade": {"text": "The upgrade to Postgres 17 takes the project offline. Supabase's page advises a pg_dump or recent backup first. Custom roles with md5 passwords cannot connect afterwards until their password is set again. Unsupported extensions and logical replication slots must be dropped, and read replicas deleted, before it.", "components": ["supabase"], "sources": ["supabase:s64f26057d43a"], "status": "REASONED"},
    "supabase-pg-upgrade-more": {"text": "The upgrade page also names pgcrypto values with unavailable ciphers that fail to decrypt, ltree indexes that miss rows until rebuilt, and GraphQL introspection off by default. A failed upgrade brings the original database back. A project filled by manual pg_dump and pg_restore cannot decrypt old Vault secrets without the old root key.", "components": ["supabase"], "sources": ["supabase:s64f26057d43a", "supabase:s47bb8fa3e14e"], "status": "REASONED"},
    "supabase-functions": {"text": "Prefer INVOKER; Supabase's rule is never to create a DEFINER function in an exposed schema. Restrict execution, use an empty search_path with qualified references and enforce caller authorization including required MFA. CREATE OR REPLACE FUNCTION keeps only owner and permissions, so a definition without search_path removes it. Guide advice: check it after each migration.", "components": ["supabase", "postgres"], "sources": ["supabase:s8405a9fb4b74", "postgres:sec39c317b06f", "postgres:s0fe66d71aa10", "supabase:s46cff2590323"], "status": "REASONED"},
    "supabase-function-defaults": {"text": "New functions grant PUBLIC execution. The PostgreSQL documentation advises: create privileged functions and restrict grants transactionally. Global/default revocations are creator-specific and do not fix existing functions. A policy fails if its caller may not execute a function it calls.", "components": ["postgres", "supabase"], "sources": ["postgres:sec39c317b06f", "postgres:s04e81888353f", "supabase:s6d5cf2d4dbf3"], "status": "REASONED"},
    "supabase-http": {"text": "Guide advice: audit http/pg_net wrappers and revoke unneeded execute grants; constrain callers/destinations/data. Extension enablement alone does not prove exploitable SSRF.", "components": ["supabase"], "sources": ["supabase:s13da01bbbba5", "supabase:s76740bffcb32"], "status": "REASONED"},
    "supabase-vault": {"text": "Restrict vault.decrypted_secrets and privileged wrappers and keep Vault unexposed; at-rest encryption cannot prevent authorized plaintext queries. The cited pages do not name the view's owner, and a non-owner revokes only what it has grant options for, so check the table and the column privileges. Run 29 December 2026 on plain PostgreSQL 17.12, with a made-up view of that name.", "components": ["supabase", "postgres"], "sources": ["supabase:s47bb8fa3e14e", "postgres:sb6224f4ac866", "postgres:sc39eceeac711"], "status": "REASONED"},
    "supabase-buckets": {"text": "Private downloads need authorized access or time-limited signed URLs; public buckets bypass retrieval checks but not upload/delete/move/copy controls.", "components": ["supabase"], "sources": ["supabase:s1567fb838f20"], "status": "REASONED"},
    "supabase-storage-policies": {"text": "Authorize storage.objects separately by bucket and owner path; upload needs INSERT, upsert also SELECT/UPDATE, and deletion needs deliberate permission.", "components": ["supabase"], "sources": ["supabase:sdba7d7b6dcf8", "supabase:s9e1484f46eff", "supabase:see2d3be99ebd"], "status": "REASONED"},
    "supabase-realtime-default": {"text": "Public Realtime channels are allowed by default; disable them project-wide and also set client config.private. Without policies, clients then connect but receive no messages, so create the policies first. Saving Realtime Settings disconnects all connected clients.", "components": ["supabase"], "sources": ["supabase:s5674b1057e14"], "status": "REASONED"},
    "supabase-realtime-policy": {"text": "Broadcast/Presence receive/send need separate SELECT/INSERT policies on realtime.messages, constrained by topic ownership and extension.", "components": ["supabase"], "sources": ["supabase:s84efad0ba39d"], "status": "REASONED"},
    "supabase-changes": {"text": "Postgres Changes uses source-table authorization; private-channel policies are not universal and DELETE has separate limitations.", "components": ["supabase"], "sources": ["supabase:s694eab64f2ec"], "status": "REASONED"},
    "supabase-signup": {"text": "Disable signup, anonymous sign-ins and unused providers when unwanted; inspect hosted settings instead of assuming universal defaults. Anonymous users hold the authenticated role, so policies for it admit them.", "components": ["supabase"], "sources": ["supabase:sc797f0b63472", "supabase:sad79d4d1b6ee"], "status": "REASONED"},
    "supabase-cli-auth": {"text": "CLI enable_signup defaults true and enable_anonymous_sign_ins false; local config edits do not prove hosted settings changed.", "components": ["supabase"], "sources": ["supabase:s3a5e39fe7b4d"], "status": "REASONED"},
    "supabase-mfa": {"text": "TOTP is available on every plan at writing; enrollment alone does not constrain data. The Supabase documentation advises: require aal2 using a restrictive policy alongside permissive ownership policies. Guide advice: enrol users first, since it shuts out every session without aal2.", "components": ["supabase", "postgres"], "sources": ["supabase:s182755725d74", "supabase:s741468ff35a9", "postgres:s8e65a2f3f2bb"], "status": "REASONED"},
    "supabase-edge-jwt": {"text": "Per-function verify_jwt defaults true; --no-verify-jwt disables platform checking and requires handler authentication before protected work.", "components": ["supabase"], "sources": ["supabase:s7dfbb47b5d20", "supabase:sf7d438b8c080", "supabase:se52bbd097033"], "status": "REASONED"},
    "supabase-edge-auth": {"text": "Platform JWT success is not resource authorization and Supabase's pages disagree on whether a new API key passes the check. The Supabase documentation advises: separately authorize users or verify webhook signatures.", "components": ["supabase"], "sources": ["supabase:sf7d438b8c080", "supabase:se52bbd097033", "supabase:s65d5b8043bad", "supabase:sa946354db383"], "status": "REASONED"},
    "supabase-edge-secrets": {"text": "Edge environments contain privileged credentials including SUPABASE_SERVICE_ROLE_KEY; protect managed/local secrets, responses, logs and client bundles.", "components": ["supabase"], "sources": ["supabase:sb3c4c0993e14"], "status": "REASONED"},
    "verify-firestore": {"text": "Guide advice: compare unsigned/A/B reads and writes to the user document and a nested one, with a successful owner control. An owner's update of a field outside the list must be refused while a listed field changes.", "components": ["firebase"], "sources": ["firebase:s7bd11c22c7ce", "firebase:s998453c20e64"], "status": "REASONED"},
    "verify-rtdb": {"text": "Guide advice: compare unsigned/A/B reads/writes to seeded RTDB owner paths. Ancestor grants expose them while ownership rules deny unauthorized callers.", "components": ["firebase"], "sources": ["firebase:sa6b1c4933e6a"], "status": "REASONED"},
    "verify-firebase-storage": {"text": "Guide advice: compare unsigned/A/B object reads and uploads; ownership rules must deny unrelated callers while owner operations succeed.", "components": ["firebase"], "sources": ["firebase:s0a7f54463abd"], "status": "REASONED"},
    "verify-download-token": {"text": "Same sessionless download URL works after Rules tightening but must lose bytes after token revocation; owner getBytes remains successful and network/CORS failures are inconclusive.", "components": ["firebase"], "sources": ["firebase:s9b7e57b472c7", "firebase:sa0584b797732", "firebase:sfd1e7412abf6"], "status": "REASONED"},
    "verify-tables": {"text": "Guide advice: pair unsigned/A/B profiles GETs against seeded rows, using ordinary credentials and required MFA; test intended writes and persisted effects separately. An owner who sets a role, plan or admin column of their own row must be refused, while a listed column still changes.", "components": ["supabase", "postgres", "curl"], "sources": ["supabase:s92b405dc3c7e", "postgres:se9846041ce1f", "supabase:s741468ff35a9", "curl:s5e1383feef7d", "curl:s3db522258e44", "postgres:s01c937704d0e", "supabase:s6d5cf2d4dbf3"], "status": "REASONED", "verify": [1]},
    "verify-views": {"text": "Guide advice: compare view reads with table boundaries; owner-privileged exposure must close under invoker/revoked access while intended reads or deliberate removal are confirmed. After each migration, check that the view still has security_invoker and the function an empty search_path.", "components": ["postgres"], "sources": ["postgres:s13c54ab9cc6b", "postgres:sc39eceeac711", "postgres:sec39c317b06f"], "status": "REASONED"},
    "verify-exposed-list": {"text": "Guide advice: after each migration, list tables without RLS, views without security_invoker and SECURITY DEFINER functions from the catalogs. The list covers only the schemas that the reader names, not materialized views or foreign tables, and judges no grant or policy. Run 29 December 2026 on plain PostgreSQL 17.12.", "components": ["postgres"], "sources": ["postgres:s4aa359b78352", "postgres:sb1e5addf8644", "postgres:sc266d1a94bec", "postgres:sc39eceeac711", "postgres:s13c54ab9cc6b"], "status": "REASONED"},
    "verify-rpc": {"text": "Guide advice: test every API function overload with valid harmless arguments as unsigned/A/B; unauthorized data or operations must be denied while the intended caller succeeds.", "components": ["supabase"], "sources": ["supabase:s087c8cf42ab0", "supabase:s8405a9fb4b74"], "status": "REASONED"},
    "verify-http": {"text": "Guide advice: probe HTTP wrappers with a controlled collector and marker; unauthorized fixed calls must emit no request. Commit pg_net fixture transactions before expecting delivery.", "components": ["supabase"], "sources": ["supabase:s76740bffcb32"], "status": "REASONED"},
    "verify-vault": {"text": "Guide advice: use a disposable Vault canary to compare exposed/fixed wrappers; inspect function, table and column privileges as supporting evidence.", "components": ["supabase", "postgres"], "sources": ["supabase:s47bb8fa3e14e", "postgres:sc39eceeac711"], "status": "REASONED"},
    "verify-storage": {"text": "Guide advice: compare public URL and A/B private downloads plus intended uploads/upserts; unauthorized callers must receive no bytes or cross-owner writes.", "components": ["supabase"], "sources": ["supabase:sc29febbb230e", "supabase:see2d3be99ebd", "supabase:s1567fb838f20"], "status": "REASONED"},
    "verify-realtime": {"text": "Guide advice: compare A/B join, Broadcast and Presence delivery; public-disabled clients lacking private=true must fail, and connection alone is insufficient.", "components": ["supabase"], "sources": ["supabase:s5674b1057e14", "supabase:s84efad0ba39d"], "status": "REASONED"},
    "verify-changes": {"text": "Guide advice: observe A/B INSERT/UPDATE subscription events against seeded rows. Fixed table authorization withholds unrelated events. Guide advice: evaluate DELETE separately.", "components": ["supabase"], "sources": ["supabase:s694eab64f2ec"], "status": "REASONED"},
    "verify-edge": {"text": "Guide advice: compare no/invalid Bearer without apikey, authorized owners and valid webhook signatures. Distinguish platform 401 from handler authorization and inspect effects/secrets.", "components": ["supabase"], "sources": ["supabase:se52bbd097033", "supabase:sf7d438b8c080", "supabase:sb3c4c0993e14"], "status": "REASONED"},
    "verify-firebase-functions": {"text": "Guide advice: compare callable requests with valid App Check but missing user auth and A/B operations; HTTP endpoints need separate invalid/valid user or IAM comparisons.", "components": ["firebase"], "sources": ["firebase:s79da8f65f90a", "firebase:s49f78d054708"], "status": "REASONED"},
    "verify-appcheck": {"text": "Guide advice: repeat owner requests with/without App Check per product/callable; enforcement must deny missing attestation while compatible clients work.", "components": ["firebase"], "sources": ["firebase:sba7129c83405", "firebase:sb0ff8f1726f7"], "status": "REASONED"},
    "verify-api-restrictions": {"text": "Guide advice: test intended versus excluded apps/referrers after key restrictions, retaining successful intended product traffic.", "components": ["firebase"], "sources": ["firebase:safeed4cd2b67", "firebase:sc78d5eb59b65"], "status": "REASONED"},
    "verify-emulators": {"text": "Guide advice: enumerate hub /emulators and sockets, compare missing versus loaded Rules and second-host connectivity, and retain local owner controls.", "components": ["firebase"], "sources": ["firebase:sd8a1bda29f5c", "firebase:s69d9721c7f29"], "status": "REASONED"},
    "verify-firebase-accounts": {"text": "Guide advice: sign out before each Anonymous signup test and check isNewUser; disabled providers must reject creation. Enumeration tests compare sign-in errors, not EMAIL_EXISTS signup behavior.", "components": ["firebase"], "sources": ["firebase:s8c90f9f6c7fa", "firebase:s8c8336ec252e", "firebase:s142e56472093", "firebase:s77e2cbd8a29a", "firebase:s06808e4b6965"], "status": "REASONED"},
    "verify-supabase-accounts": {"text": "Guide advice: fresh signup and anonymous creation must fail under invite-only/anonymous-disabled settings while an invited account still signs in.", "components": ["supabase"], "sources": ["supabase:sc797f0b63472", "supabase:sa2dd4637969e", "supabase:sad79d4d1b6ee"], "status": "REASONED"},
    "verify-mfa": {"text": "Guide advice: owner profiles GET with aal1 must yield no protected rows under the restrictive policy, while fresh aal2 returns the seeded owner row.", "components": ["supabase"], "sources": ["supabase:s741468ff35a9"], "status": "REASONED", "verify": [1]},
    "verify-key-retirement": {"text": "Guide advice: compare old/new API keys after explicit deactivation and old/new JWTs after revocation, accounting for propagation and caches. After a leak, read a row that only service_role may read with a new secret key first, then send the old legacy key as Bearer beside a valid publishable key.", "components": ["supabase"], "sources": ["supabase:sa946354db383", "supabase:sfc2f9ae0232b"], "status": "REASONED"},
    "verify-api-removal": {"text": "Guide advice: previously successful profiles requests must stop returning fixtures after schema removal or Data API disabling; retained schemas need authorized controls.", "components": ["supabase"], "sources": ["supabase:s6d5cf2d4dbf3", "supabase:s20ef046ac646"], "status": "REASONED"},
    "verify-bundle": {"text": "GNU grep scanning for service_role in either case, sb_secret_, private-key headers or eyJ plus 16 token characters yields review candidates, not proof; public anon JWTs are legitimate. The page cited carries the key formats only; grep behaviour rests on the runs in Verify step 6. Guide advice: use a marker control; inspect passwords, JWT secrets, JWK keys and encoded secrets separately.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "REASONED", "verify": [2]},
    "scan-exit-status": {"text": "The bundle scan block exits 2 on a guard refusal, 1 on a candidate and 3 on a failed scan, also when grep listed files before the error. A clean scan exits 0. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "DEMONSTRATED", "evidence": "The current form exits 2 on a guard refusal, 1 on a candidate and 3 on a failed scan."},
    "scan-gnu-grep": {"text": "The bundle scan block refuses with status 2 when grep does not name itself GNU grep. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "DEMONSTRATED", "evidence": "A stand-in for another grep gave the refusal."},
    "scan-file-kinds": {"text": "The bundle scan follows links, reads binary files and passes over named pipes. An unreadable file or a broken link gives a failed scan, and a directory without readable text is refused. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "DEMONSTRATED", "evidence": "A marker in a binary file beside text, in a linked folder or behind a linked file gave a candidate."},
    "scan-alias": {"text": "A grep alias or shell function that adds -I does not hide a marker in a binary file from the bundle scan. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "DEMONSTRATED", "evidence": "a `grep` alias or shell function that adds `-I` did not hide a marker in a binary file."},
    "scan-random-files": {"text": "The letters eyJ alone occur by chance in large random files; the whole scan pattern matched none of 48 random files of 1 to 60 MiB. This rests on the runs in Verify step 6, not on the page cited, which carries the key formats only.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "DEMONSTRATED", "evidence": "Neither the longer token pattern nor the whole current pattern matched any of those 48 files."},
    "local-guards": {"text": "Guard tests of 2026-12-31 (UTC) on both blocks as printed refused placeholders and wrong set lines; this shows shell behavior only, not live authorization. The earliest forms exited 0 on a refusal. The tests used a stand-in for curl, never a real service.", "components": ["supabase", "shellcheck"], "sources": ["supabase:s92b405dc3c7e", "supabase:s65d5b8043bad", "shellcheck:sf994764bf270"], "status": "DEMONSTRATED", "evidence": "Local guard tests refused embedded `REPLACE_WITH_` placeholders, `example.com`, angle brackets, empty values, and omitted or shortened `set --` lines."},
    "local-syntax": {"text": "bash -n, ShellCheck 0.11.0 and JSON, TOML and JavaScript parsing passed on 2026-12-31 (UTC); this guide's assessment is that these checks do not compile Firebase Rules, execute SQL or demonstrate services. Only the ShellCheck release is cited.", "components": ["firebase", "supabase", "shellcheck"], "sources": ["firebase:sa6b1c4933e6a", "firebase:sd8a1bda29f5c", "supabase:s3a5e39fe7b4d", "firebase:sc8f214d059d2", "shellcheck:sf994764bf270"], "status": "DEMONSTRATED", "evidence": "The RTDB JSON, `firebase.json` fragment, Auth TOML, and callable JavaScript passed local parsing checks."},
    "supabase-table-check": {"text": "Guide advice: after either profiles block, compare one read-only query, run as the owner, line by line. Run 29 December 2026 on PostgreSQL 17.12 without a network, made-up rows, never on Supabase: each block gave the expected lines and each planted fault showed. It shows no rights gained through another role.", "components": ["postgres"], "sources": ["postgres:s4aa359b78352", "postgres:s90142a51c478", "postgres:sc39eceeac711", "postgres:s01c937704d0e"], "status": "DEMONSTRATED", "evidence": "Each fault planted in those runs showed."},
    "supabase-third-role-grant": {"text": "In runs on PostgreSQL 17.12, not Supabase, neither profiles block removed a grant that a role with a grant option had made. The owner's cascading revoke of that option removed table grants; a column grant could stay, and went once the owner gave the role that column with grant option and cascade-revoked it. Guide advice: list such grants again afterwards; the way back restores none.", "components": ["postgres"], "sources": ["postgres:sb6224f4ac866"], "status": "DEMONSTRATED", "evidence": "removed the table grants that the role had made. A grant on a single column can stay"},
    "service-account-key": {"text": "Guide advice: after a service-account key leaked, delete it and disable its service account. The vendor says that deleting a key does not revoke short-lived credentials issued from it.", "components": ["firebase"], "sources": ["firebase:sec9a1ebb66bf"], "status": "REASONED"},
    "firestore-refusal": {"text": "The vendor gives PERMISSION_DENIED for a request that the user is not authorized to make.", "components": ["firebase"], "sources": ["firebase:s0c59708ffdea"], "status": "REASONED"},
    "storage-refusal": {"text": "The vendor gives storage/unauthorized where the security rules refuse the action.", "components": ["firebase"], "sources": ["firebase:s284a0e5763f0"], "status": "REASONED"},
    "auth-export": {"text": "firebase auth:export writes the user accounts of a project to a file, with the time of the last sign-in.", "components": ["firebase"], "sources": ["firebase:s0c210b316311"], "status": "REASONED"},
    "user-deletion-event": {"text": "A function for user deletion events can run when a user is deleted; deleting many users at once does not run it.", "components": ["firebase"], "sources": ["firebase:s940733456e40"], "status": "REASONED"},
    "user-delete-cascade": {"text": "Rows of a table that refers to auth.users with on delete cascade are removed with the user.", "components": ["supabase"], "sources": ["supabase:sfdc2dd49accb"], "status": "REASONED"},
    "supabase-sessions": {"text": "The sessions page says that a session lasts indefinitely by default and that refresh tokens never expire. Guide advice: once a leaked server key is dead, close the app, end every user's sessions, look for changes, then end the sessions and look again.", "components": ["supabase"], "sources": ["supabase:s1b25cd04542d"], "status": "REASONED"},
    "leak-list-firebase": {"text": "Guide advice, not run: after a service-account key leaked, end the key, close the app, end all sessions, replace other secrets, undo what was added, set values and passwords right, then wait and look twice more. Admins get new accounts and their old ones stay disabled; other users are disabled during the last wait. The list does not prove that the holder is out; a changed address can stay unseen.", "components": ["firebase"], "sources": ["firebase:sec9a1ebb66bf", "firebase:s142e56472093"], "status": "REASONED"},
    "leak-key-tokens": {"text": "Deleting or disabling a service account key does not revoke short-lived credentials issued from it. Disabling or deleting the service account does, and every workload that uses the account then loses access.", "components": ["firebase"], "sources": ["firebase:sec9a1ebb66bf", "firebase:sd8d2b0ea5ed5"], "status": "REASONED"},
    "leak-token-creator": {"text": "With the role Service Account Token Creator on a service account, a caller can make tokens for that account. Such an access token lasts at most 1 hour by default, and up to 12 hours where an organization policy allows it.", "components": ["firebase"], "sources": ["firebase:s3eb60b55b6fe"], "status": "REASONED"},
    "leak-gcs-signed-url": {"text": "A Cloud Storage signed URL lasts at most 7 days, and the account that signed it must be neither disabled nor deleted. Guide reasoning, not run: it could work again once a disabled account is enabled, so leave that account off.", "components": ["firebase"], "sources": ["firebase:sf0e50620cb0f"], "status": "REASONED"},
    "leak-custom-tokens": {"text": "A custom token expires after one hour, can name any user, bypasses multi-factor sign-in and can carry claims that override stored ones. Signing through a role needs iam.serviceAccounts.signBlob. The vendor advises to grant such a role only on specific service accounts, never on the project.", "components": ["firebase"], "sources": ["firebase:s6e010fd393fc"], "status": "REASONED"},
    "leak-list-accounts": {"text": "gcloud iam service-accounts list shows the service accounts of a project, and gcloud iam service-accounts keys list the keys of one account. The key list can show keys that Google made.", "components": ["firebase"], "sources": ["firebase:sa1bb653ccfab", "firebase:s124b58e7a3a5"], "status": "REASONED"},
    "leak-hmac-keys": {"text": "gcloud storage hmac list shows the HMAC keys of a project with their state and service account. A key must be inactive before it can be deleted, and a change of state can take up to 3 minutes.", "components": ["firebase"], "sources": ["firebase:s848984809302"], "status": "REASONED"},
    "leak-role-grants": {"text": "The IAM page of the Google Cloud console shows who has roles on a project, inherited ones too. Grants that Google provides show with a checkbox.", "components": ["firebase"], "sources": ["firebase:s0cf2b149ac7a"], "status": "REASONED"},
    "leak-asset-policies": {"text": "Cloud Asset Inventory names service accounts among its resource types and says that IAM policies can be attached to all supported types; policy data can be about 36 hours old. gcloud asset search-all-iam-policies searches them once the API is enabled. Guide reading, not run: a search of the policies covers single service accounts.", "components": ["firebase"], "sources": ["firebase:sc438a01660eb", "firebase:s31829ac3399f"], "status": "REASONED"},
    "leak-asset-search": {"text": "gcloud asset search-all-resources lists the resources within a scope once the Cloud Asset Inventory API is enabled, but not all resources can be searched. Data on functions is synchronized every 7 hours, and IAM data can be up to 7 days old.", "components": ["firebase"], "sources": ["firebase:se5773b08f2f1", "firebase:sc438a01660eb"], "status": "REASONED"},
    "leak-api-keys": {"text": "gcloud services api-keys list shows the API keys of a project, and gcloud services api-keys delete deletes one. A key that is bound to a service account works in a similar way to a long-lived access token.", "components": ["firebase"], "sources": ["firebase:s4b6eb8032cb5", "firebase:sed11c1357a98"], "status": "REASONED"},
    "leak-functions": {"text": "Deployed functions can be deleted with the Firebase CLI. By default, functions run as the Compute Engine or App Engine default service account.", "components": ["firebase"], "sources": ["firebase:se04981b79aba"], "status": "REASONED"},
    "leak-audit-logs": {"text": "Admin Activity audit logs are always written; Data Access audit logs are off by default except for BigQuery. Identity Platform lists SignUp and changes to settings, providers and tenants under the first, and UploadAccount and SetAccountInfo under the second.", "components": ["firebase"], "sources": ["firebase:sc27d52b48112", "firebase:sf1225dff1397"], "status": "REASONED"},
    "leak-providers-tenants": {"text": "The Admin SDK can list and delete SAML and OIDC sign-in providers, and list and delete tenants.", "components": ["firebase"], "sources": ["firebase:s9a9e20519b8c", "firebase:sf3774c7fac8c"], "status": "REASONED"},
    "leak-user-values": {"text": "The Admin SDK can list all users, and change the email address, phone number, password, verified and disabled flags, custom claims and second factors of a user, and unlink sign-in providers.", "components": ["firebase"], "sources": ["firebase:s940733456e40", "firebase:s5f0b110042a0", "firebase:s1b50d9b3566e", "firebase:s0b1e9e0c1fd5"], "status": "REASONED"},
    "leak-password-provider": {"text": "The provider ID of email and password sign-in is password, also for sign-in by email link.", "components": ["firebase"], "sources": ["firebase:s182e82e439b8"], "status": "REASONED"},
    "leak-fb-sessions": {"text": "A Firebase ID token lasts an hour. The Admin SDK revokes the refresh tokens of a user, and tokensValidAfterTime shows since when. Session cookies can last up to 2 weeks and can be checked for revocation.", "components": ["firebase"], "sources": ["firebase:s142e56472093", "firebase:s79fab5c83991"], "status": "REASONED"},
    "leak-fb-links": {"text": "The Admin SDK can make password reset and sign-in links; the page names no life for them. A reset email can be sent to a user from the web SDK.", "components": ["firebase"], "sources": ["firebase:sc146de46d799", "firebase:s60ad0b6d870c"], "status": "REASONED"},
    "leak-fb-restore": {"text": "Rules deployed from a project folder overwrite the deployed ones. Firestore can make scheduled backups.", "components": ["firebase"], "sources": ["firebase:s9b8b22db385c", "firebase:s24e37872263f"], "status": "REASONED"},
    "leak-fb-website": {"text": "The role Firebase Hosting Admin gives full read and write access to Hosting resources, and Firebase App Hosting Admin to App Hosting resources. The live channel of a Hosting site can be rolled back to a previous release. Guide assessment, not run: a leaked key with such rights could change the website.", "components": ["firebase"], "sources": ["firebase:scc5b426e2090", "firebase:sd26a0d7bdc14"], "status": "REASONED"},
    "leak-fb-auth-role": {"text": "The role Firebase Authentication Admin gives full read and write access to Authentication resources. Its listed permissions name none for tenants; listing tenants needs identitytoolkit.tenants.list.", "components": ["firebase"], "sources": ["firebase:scc5b426e2090", "firebase:sf1225dff1397"], "status": "REASONED"},
    "leak-list-supabase": {"text": "Guide advice, not run: after a server key leaked, end the key, close the app and your servers, end all sessions, replace other secrets, undo what was added, set values and passwords right, then wait and look twice more. Admins get new accounts, the old ones stay blocked; other users are blocked during the last wait. The list does not prove that the holder is out; a changed address can stay unseen.", "components": ["supabase"], "sources": ["supabase:s1b25cd04542d", "supabase:s65d5b8043bad"], "status": "REASONED"},
    "leak-sb-signed-urls": {"text": "Rotating and then revoking the URL signing key ends all signed URLs, for download and upload; the rotation alone ends none. The CDN cache can still serve one that was used before. A revoked key that is moved back to standby is accepted again.", "components": ["supabase"], "sources": ["supabase:s0a05df153bf6", "supabase:s9ec802a89e99"], "status": "REASONED"},
    "leak-sb-buckets": {"text": "listBuckets returns the details of all buckets, and updateBucket changes a bucket, its public setting among others.", "components": ["supabase"], "sources": ["supabase:sd04054b755e7", "supabase:s2bbef58e35e9"], "status": "REASONED"},
    "leak-sb-realtime": {"text": "Turning off the Realtime service disconnects connected clients and rejects new connections. A public Realtime connection lasts at most 24 hours unless it is upgraded to user-level authentication.", "components": ["supabase"], "sources": ["supabase:s5674b1057e14", "supabase:s65d5b8043bad"], "status": "REASONED"},
    "leak-sb-users": {"text": "Auth admin methods list, change and delete users, without confirmation flows for a change, and list and delete the second factors of a user.", "components": ["supabase"], "sources": ["supabase:sd65fee327008", "supabase:s514275efd218", "supabase:sc994a65dc3e5", "supabase:s9ae938157bd5", "supabase:s72c4b2a42d9c"], "status": "REASONED"},
    "leak-sb-providers": {"text": "Auth admin methods list custom sign-in providers and OAuth clients, and delete custom providers. OAuth clients can be added in the Dashboard under Authentication, OAuth Apps; the page cited shows no deletion.", "components": ["supabase"], "sources": ["supabase:s9893fb74cd2b", "supabase:s8a0ecf40b28e"], "status": "REASONED"},
    "leak-sb-identities": {"text": "A signed-in user with at least 2 linked identities can unlink one. Setting a password adds password sign-in to an account made with an OAuth provider. The tables auth.users and auth.identities can be read in the SQL editor.", "components": ["supabase"], "sources": ["supabase:s3a684238956f", "supabase:sfdc2dd49accb"], "status": "REASONED"},
    "leak-sb-ban": {"text": "A temporary ban blocks sign-in for its duration and does not revoke existing sessions. The page on updateUserById shows a ban_duration of 876000h as a ban of 100 years.", "components": ["supabase"], "sources": ["supabase:sfdc2dd49accb", "supabase:sc994a65dc3e5"], "status": "REASONED"},
    "leak-sb-ban-code": {"text": "Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: the ban_duration value none lifts a ban, and banned_until holds the end of one.", "components": ["supabase-auth"], "sources": ["supabase-auth:sb1ab8c789ea6", "supabase-auth:sbac33189a803"], "status": "REASONED"},
    "leak-sb-saml-code": {"text": "Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: a server key can add, change and remove SAML connections through the admin routes.", "components": ["supabase-auth"], "sources": ["supabase-auth:sb1ab8c789ea6", "supabase-auth:sf60bd247e84e"], "status": "REASONED"},
    "leak-sb-signout": {"text": "A sign-out removes the affected sessions from the database and destroys their refresh tokens; access tokens work until they expire. Guide reasoning, not run: deleting all rows of auth.sessions does the same for all users.", "components": ["supabase"], "sources": ["supabase:s1b25cd04542d", "supabase:s70175235e475"], "status": "REASONED"},
    "leak-sb-sessions-code": {"text": "Read in the source code of Supabase Auth v2.201.0, not run and not checked on the hosted service: refresh tokens, those of OAuth clients too, are removed with their row in auth.sessions, and a token without a session is refused.", "components": ["supabase-auth"], "sources": ["supabase-auth:sb1ab8c789ea6", "supabase-auth:s1d195a4f1f97"], "status": "REASONED"},
    "leak-sb-links": {"text": "Email links and codes expire after 1 hour by default, and the setting Email OTP expiration changes that. A user can sign in with a code sent by SMS where phone sign-in is on. Without a custom SMTP server, Supabase refuses mail to addresses outside the project's team. With one enabled in the Dashboard, the limit starts at 30 emails per hour.", "components": ["supabase"], "sources": ["supabase:sb22932ba1b89", "supabase:sf0ef59d1b735", "supabase:s9cc7945103ba"], "status": "REASONED"},
    "leak-sb-records": {"text": "Auth audit logs record password changes. Their page names passkeys and says that the ip column of auth.sessions shows the IP address of a session. Database backups hold no files of Storage.", "components": ["supabase"], "sources": ["supabase:s7788055cd7fa", "supabase:s4058a27c7619"], "status": "REASONED"},
    "leak-sb-code-routes": {"text": "Database webhooks are database triggers. Edge Functions are deployed with supabase functions deploy. Guide reasoning, not run: a server key alone cannot make grants, functions, webhooks, database roles or cron jobs unless a function of the project runs SQL.", "components": ["supabase"], "sources": ["supabase:s365889ef8b83", "supabase:sa20ed882f4a3"], "status": "REASONED"},
    "verify-leak-lists": {"text": "Guide advice: on a test project, make a session, a signed URL, a user and, on Supabase, a public bucket, check that each works, then work through the list. Afterwards the session must not renew, the user must not sign in, and the URL and the bucket must return no file.", "components": ["supabase", "firebase"], "sources": ["supabase:s0a05df153bf6", "supabase:s1b25cd04542d", "firebase:s142e56472093", "firebase:sf0e50620cb0f"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
