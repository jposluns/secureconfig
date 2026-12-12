# Object storage: S3, Cloudflare R2, Google Cloud Storage, Azure Blob, Supabase Storage

Amazon S3, Cloudflare R2, Google Cloud Storage, Azure Blob Storage and Supabase Storage store files in buckets or, on Azure, containers. This guide helps your AI assistant configure them securely, including public access blocked for private data, per-application permissions, HTTPS enforced where supported, and short-lived signed links for sharing.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/object-storage.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Amazon S3 documentation (no recorded version); 4 further sources carry no recorded version. Metadata reviewed 2026-09-26; documentation checked September 2026. The guide records 63 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach Maintainer Prime as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

AI projects put user uploads, datasets, and model files in buckets, and one public bucket or one over-broad policy leaks every object in it, silently, to anyone who guesses or scrapes a URL. Every provider below now defaults new buckets to private; the work is keeping them that way, granting access per principal, and sharing objects through short-lived signed URLs rather than by making anything public. Self-hosted MinIO is covered in [minio.md](minio.md).

Documentation was checked in September 2026. Defaults below refer to the documented behavior at the time of writing; inspect existing resources and inherited policies rather than assuming they match new-resource defaults. These controls address separate questions: who can read an object, which network routes reach it, whether transport is encrypted, and whether an object can be deleted.

Live behavior has not been demonstrated in this authoring environment: no authorized cloud accounts, buckets, application identities, or network fixtures were supplied. The Verify section marks the live comparisons **REASONED** from the cited vendor documentation.

Paste shell blocks whole, including the parentheses, marker, and argument-count checks. Substitute inside the single quotes on each `set --` line. These examples assume genuine shell builtins; a value containing a literal apostrophe needs correct shell quoting rather than direct substitution. Load cloud credentials through the provider's credential mechanism, never as literal keys in command arguments.

## Amazon S3

### 1. Block public access at the account and bucket

New buckets and objects allow no public access, and Object Ownership defaults to "Bucket owner enforced", which disables ACLs; keep it that way and grant access only through bucket policies and IAM. These examples target general purpose buckets. All four bucket Block Public Access settings default to enabled for new buckets. This does not establish an account-level default: inspect the account configuration and any AWS Organizations policy. See [bucket defaults](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingBucket.html) and [Object Ownership](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html).

Turn on all four Block Public Access settings (`BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets`) at the account level as well as per bucket. S3 applies the most restrictive combination across applicable access point, bucket, and effective account settings, including organization enforcement. An account restriction therefore still applies if someone loosens a bucket setting later. Block Public Access neither encrypts objects nor removes stored public grants; disabling it can reactivate those grants. Remove unnecessary public policies and ACL grants as well. See [Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html).

Before changing an existing bucket to `ObjectOwnership=BucketOwnerEnforced`, migrate ACL-dependent clients and access grants to policies. Uploads that request unsupported ACLs fail; uploads without an ACL, or with `bucket-owner-full-control`, remain supported. ACLs cease participating in authorization, but their stored configuration is not erased. See [the ownership migration behavior](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html).

The following applies the baseline and reads it back. Account changes affect other buckets in that account, so first inventory intentional public workloads and migrate them to the intended delivery architecture.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_ACCOUNT_ID' 'REPLACE_WITH_BUCKET'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not configuring"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not configuring"; exit 2; }
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the account ID; not configuring"; exit 2 ;;
    *)
      case "$2" in
        *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
          echo "substitute the bucket; not configuring"; exit 2 ;;
        *)
          aws s3control put-public-access-block --account-id "$1" \
            --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true || exit
          aws s3api put-public-access-block --bucket "$2" \
            --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true || exit
          aws s3api put-bucket-ownership-controls --bucket "$2" \
            --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]' || exit
          aws s3control get-public-access-block --account-id "$1" || exit
          aws s3api get-public-access-block --bucket "$2" || exit
          aws s3api get-bucket-ownership-controls --bucket "$2" || exit
          aws s3api get-bucket-policy-status --bucket "$2"
          ;;
      esac ;;
  esac
)
```

Expect all four flags to be `true` in both readbacks and ownership to be `BucketOwnerEnforced`. For an attached bucket policy, expect `"IsPublic": false`. A missing policy is a separate state to inspect; an access-denied or failed readback is not evidence of privacy. The command syntax is documented for [account configuration](https://docs.aws.amazon.com/cli/latest/reference/s3control/put-public-access-block.html), [bucket configuration](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-public-access-block.html), and [ownership controls](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-bucket-ownership-controls.html).

An Allow in a bucket policy is "public" if it grants to `"Principal": "*"` without a qualifying fixed restriction, such as a specific principal, `aws:SourceVpc`, `aws:SourceArn`, or a sufficiently narrow `aws:SourceIp`. A broad Deny is not a public grant. See [the meaning of public](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html).

IAM Access Analyzer for S3 lists buckets whose ACL, bucket policy, or access point policy grants public or cross-account access, but its findings come only from an account-level external-access analyzer in the same Region; an organization-level analyzer has a different zone of trust and does not supply this S3 external-access view. Findings update asynchronously, and archived findings drop out of the active view; create an account-level analyzer in every Region that holds buckets, review archived as well as active findings, and confirm the Block Public Access settings directly rather than treating an empty list as proof. See [IAM Access Analyzer for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-analyzer.html).

### 2. Give applications and signers only their object permissions

Give each application its own IAM role with only the actions and prefixes it uses ([machine-auth.md](machine-auth.md)). For an application that reads and uploads under `uploads/`, this identity policy is a starting point:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadAndUploadOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:::REPLACE_WITH_BUCKET/uploads/*"
    },
    {
      "Sid": "ListUploadsOnly",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::REPLACE_WITH_BUCKET",
      "Condition": {
        "StringLike": {
          "s3:prefix": ["uploads/", "uploads/*"]
        }
      }
    }
  ]
}
```

Remove `s3:PutObject` from a download-only signer. Remove the listing statement if the application already knows object keys. Add deletion, multipart, or KMS permissions only when the actual operation needs them. Avoid `s3:*` and `"Resource": "*"` in application Allow statements. Other attached policies can add permissions, so review the role's effective access. See [identity policy examples](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-policies-s3.html) and [prefix conditions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html).

### 3. Require encrypted transport and choose network restrictions separately

Merge this statement into the bucket policy, preserving existing required statements. It denies insecure requests from principals other than AWS services:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::REPLACE_WITH_BUCKET",
        "arn:aws:s3:::REPLACE_WITH_BUCKET/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false",
          "aws:PrincipalIsAWSService": "false"
        }
      }
    }
  ]
}
```

The broad action in this Deny is intentional. The `aws:PrincipalIsAWSService=false` condition avoids breaking service-to-service requests whose network context can be redacted. It does not grant those services access; they still need authorization. See [transport policy conditions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html).

If every consumer must use a particular VPC endpoint, optionally add this separate statement:

```json
{
  "Sid": "DenyOutsideChosenEndpoint",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": [
    "arn:aws:s3:::REPLACE_WITH_BUCKET",
    "arn:aws:s3:::REPLACE_WITH_BUCKET/*"
  ],
  "Condition": {
    "StringNotEquals": {
      "aws:SourceVpce": "REPLACE_WITH_VPC_ENDPOINT_ID"
    }
  }
}
```

This is an opt-in network boundary, not a universal private-bucket baseline. It can deny console access, external presigned-URL consumers, and integrations that do not traverse that endpoint. Establish the endpoint path and recovery procedure before applying it. A valid signature does not override the Deny. See [VPC endpoint bucket policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html).

### 4. Keep signed access short and plan revocation

Share objects with presigned URLs and a short expiry. The original example becomes `aws s3 presign s3://REPLACE_WITH_BUCKET/model.safetensors --expires-in 600`; the guarded Verify block demonstrates the same operation with a 60-second lifetime. The CLI default is 3600 seconds and maximum is 604800 seconds. The signing principal needs the underlying permission, such as `s3:GetObject`; signing a URL is not proof that the request will be authorized. Temporary credentials can expire before the requested URL lifetime. See [CLI presigning](https://docs.aws.amazon.com/cli/latest/reference/s3/presign.html) and [presigned URL permissions and expiry](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

For an additional age limit, optionally merge this statement into the bucket policy:

```json
{
  "Sid": "DenyOldSignatures",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": "arn:aws:s3:::REPLACE_WITH_BUCKET/*",
  "Condition": {
    "NumericGreaterThan": {
      "s3:signatureAge": "600000"
    }
  }
}
```

`600000` is ten minutes in milliseconds. This example limits signature age; it does not change the URL's encoded expiry, and its effect must be checked against other signed workloads. Revoking or deactivating the signing credentials invalidates dependent URLs; an effective IAM or bucket-policy denial can also stop access. S3 does not have Azure's container stored-access-policy mechanism. See [presigned URL restrictions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

### 5. Keep encryption enabled; use KMS when key control is required

All new object uploads already receive SSE-S3 encryption unless another supported encryption configuration applies. SSE-KMS is optional when you need KMS key control. Changing the bucket default does not retroactively encrypt or re-encrypt existing objects. See [default bucket encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-encryption.html).

For SSE-KMS, the `put-bucket-encryption` configuration has this shape after substituting an appropriate key ARN:

```json
{
  "Rules": [
    {
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "aws:kms",
        "KMSMasterKeyID": "REPLACE_WITH_KMS_KEY_ARN"
      },
      "BucketKeyEnabled": true
    }
  ]
}
```

Apply it through the documented [bucket-encryption operation](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-bucket-encryption.html), with the required key policy and application permissions. `BucketKeyEnabled` is disabled by default for general purpose buckets; enabling it reduces KMS request costs. It is not a public-access barrier. Encryption does not repair public permissions. See [the encryption rule reference](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ServerSideEncryptionRule.html) and [S3 Bucket Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html).

### 6. Add recovery, retention, and audit after fixing exposure

S3 Versioning is disabled by default. Enable it when recovery from overwrites or deletion is required, and account for retained versions. Once enabled, versioning can be suspended but the bucket cannot return to its original unversioned state. See [S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html).

Object Lock requires versioning. Once Object Lock is enabled, it cannot be disabled and versioning cannot be suspended. `GOVERNANCE` retention can be bypassed by a principal with `s3:BypassGovernanceRetention` that explicitly requests the bypass. `COMPLIANCE` retention cannot be shortened or bypassed by an ordinary administrator or the account root user. Choose retention periods deliberately; test governance behavior before committing to compliance retention. Locks protect object versions, not confidentiality, and do not prevent a new version or delete marker being added. See [Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) and [its irreversible configuration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-configure.html).

MFA Delete adds MFA requirements to permanent version deletion and changes to versioning state. Only the bucket owner's root account can enable it. It is configured through the CLI or API, not the console; it is not MFA for object reads. MFA Delete is incompatible with lifecycle configurations. Do not place root access keys or a real MFA code into a copied command. See [MFA Delete](https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiFactorAuthenticationDelete.html).

Enable server access logging to a separate destination bucket and configure CloudTrail S3 data events for the object operations you need to audit. Both are off by default; CloudTrail management-event history is not an object-access log. See [server logging setup](https://docs.aws.amazon.com/AmazonS3/latest/userguide/enable-server-access-logging.html) and [CloudTrail S3 data events](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html).

With ACLs disabled on the log destination, grant `logging.s3.amazonaws.com` `s3:PutObject` on the intended log prefix through a destination bucket policy, constrained by the source bucket ARN and source account. Do not use ACL target grants. For delivery to an S3 bucket, the destination must be in the same account and Region; do not select an Object Lock destination or create recursive logging. Delivery is delayed, so issue a known fixture request and look for its record rather than treating an empty log as proof that nothing happened. See [log-delivery permissions and prerequisites](https://docs.aws.amazon.com/AmazonS3/latest/userguide/enable-server-access-logging.html).

## Cloudflare R2

### 1. Close every unintended public route

Buckets are never publicly accessible by default; public access is an explicit step, either a custom domain you control or a Cloudflare-managed `r2.dev` subdomain, which is rate-limited and for development only. Under the bucket's Settings, keep the Public Development URL disabled. To disable an enabled URL, select Disable, type `disallow`, and confirm. Disabling one route leaves other enabled routes unchanged. See [public bucket settings](https://developers.cloudflare.com/r2/buckets/public-buckets/).

Attaching no custom domain is a valid baseline for a bucket accessed only through authenticated APIs or presigned URLs. A custom domain can also be protected with Cloudflare Access or WAF token authentication; it need not be anonymously public. Keep `r2.dev` disabled when using those protections, or callers can bypass the protected hostname. Check every attached domain and any application route that serves the bucket. See [custom-domain access controls](https://developers.cloudflare.com/r2/buckets/public-buckets/) and [protecting R2 with Cloudflare Access](https://developers.cloudflare.com/r2/tutorials/cloudflare-access/).

### 2. Scope application tokens by permission and bucket

Create R2 API tokens with the least permission: `Object Read only` or `Object Read & Write` scoped to explicit buckets for applications. `Admin Read & Write` can create and delete buckets and change their configuration and belongs with operators; `Admin Read only` can inspect buckets and read objects but not create or delete buckets. The secret access key is shown once, so store it in a secret manager ([secrets.md](secrets.md)). See [R2 token permissions](https://developers.cloudflare.com/r2/api/tokens/).

An Account API token can still be bucket-scoped when given object permissions. Account versus User API token describes the token's ownership and lifecycle; it does not by itself establish resource scope. Inspect the resource permissions and selected buckets. Give a download signer read-only object access rather than administrative permissions. See [token creation and resource scope](https://developers.cloudflare.com/r2/api/tokens/).

### 3. Use short presigned URLs and explicit browser CORS

R2 supports S3 presigned URLs, generated with your R2 token and SigV4, valid from 1 second to 7 days (604800 seconds); keep uploads and downloads on these rather than on an anonymously public bucket. In the JavaScript signing example, `expiresIn` is the lifetime in seconds; choose it explicitly, for example `600`.

Presigned URLs work on the R2 S3 API domain, not custom domains. Do not replace the signed hostname with your custom hostname. A protected custom domain uses its own Access or WAF authentication flow. See [R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/).

For browser clients, add a bucket CORS policy with the application's exact origins, operations, and request headers. In the dashboard's CORS Policy JSON editor, this example permits reads and uploads from one origin:

```json
[
  {
    "AllowedOrigins": ["https://app.example.com"],
    "AllowedMethods": ["GET", "PUT", "HEAD"],
    "AllowedHeaders": ["Content-Type"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 600
  }
]
```

Replace the origin with the application's real HTTPS origin, remove unused methods, and add only headers the client actually sends. This is the dashboard format; Wrangler's configuration format differs. CORS is a browser control, not authorization: a non-browser client can use an otherwise valid presigned URL regardless of the allowed origin. See [R2 CORS configuration](https://developers.cloudflare.com/r2/buckets/cors/).

### 4. Treat lifecycle deletion as housekeeping

The default lifecycle rule expires incomplete multipart uploads seven days after initiation; it does not expire completed objects. Add explicit object-expiration rules when appropriate. Expiration is asynchronous: objects are typically removed within roughly 24 hours of their expiration time, and changes can take longer to affect existing objects. Lifecycle deletion is not immediate credential revocation. Close an exposed route or revoke the relevant token when access must stop. See [object lifecycles](https://developers.cloudflare.com/r2/buckets/object-lifecycles/) and [API token lifecycle](https://developers.cloudflare.com/r2/api/tokens/).

## Google Cloud Storage

### 1. Disable ACL authorization and enforce public access prevention

Enable uniform bucket-level access so ACLs are disabled and only IAM grants access; after 90 consecutive days it cannot be turned off. Migrate ACL-only grants before enabling it. The `gcloud storage buckets create` CLI flag defaults to `False`, so private-by-default does not mean uniform access is already enabled. See [uniform access](https://docs.cloud.google.com/storage/docs/uniform-bucket-level-access) and [the CLI creation default](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/create).

Enforce public access prevention on the bucket, and enforce the organization-policy constraint `constraints/storage.publicAccessPrevention` at the appropriate organization, folder, or project. With prevention active, attempts to grant `allUsers` or `allAuthenticatedUsers` fail with `412 Precondition Failed`, and anonymous requests to data get `401` or `403`. A bucket shows `enforced` or `inherited`; the API default is `inherited`, which protects the bucket only when an effective enforcing organization policy applies. See [public access prevention](https://docs.cloud.google.com/storage/docs/public-access-prevention), [the bucket API defaults](https://docs.cloud.google.com/storage/docs/json_api/v1/buckets), and [organization-policy setup](https://docs.cloud.google.com/storage/docs/using-public-access-prevention).

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_BUCKET'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not configuring"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not configuring"; exit 2; }
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the bucket; not configuring"; exit 2 ;;
    *)
      gcloud storage buckets update "gs://$1" \
        --uniform-bucket-level-access --public-access-prevention || exit
      gcloud storage buckets describe "gs://$1"
      ;;
  esac
)
```

These are boolean CLI flags. The description should show uniform access enabled and public access prevention enforced; the corresponding API fields are `iamConfiguration.uniformBucketLevelAccess.enabled=true` and `iamConfiguration.publicAccessPrevention="enforced"`. See [bucket update](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/update), [bucket description](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/describe), and [uniform-access setup](https://docs.cloud.google.com/storage/docs/using-uniform-bucket-level-access).

### 2. Limit IAM grants by object prefix and time

Bucket IAM conditions require uniform bucket-level access. Use `resource.name.startsWith` for an object prefix and `request.time` for a grant deadline. An example conditional read binding is:

```json
{
  "version": 3,
  "bindings": [
    {
      "role": "roles/storage.objectViewer",
      "members": [
        "serviceAccount:REPLACE_WITH_SERVICE_ACCOUNT_EMAIL"
      ],
      "condition": {
        "title": "ReadUploadsUntilExpiry",
        "expression": "resource.name.startsWith('projects/_/buckets/REPLACE_WITH_BUCKET/objects/uploads/') && request.time < timestamp('REPLACE_WITH_UTC_EXPIRY')"
      }
    }
  ],
  "etag": "REPLACE_WITH_CURRENT_POLICY_ETAG"
}
```

Replace the expiry with an RFC 3339 UTC timestamp. Fetch the current policy with requested policy version 3, preserve its `etag` and required bindings, and merge the conditional binding into it. Write policy version 3; do not replace an existing policy blindly with this example. See [conditional policy management](https://docs.cloud.google.com/storage/docs/access-control/using-iam-permissions).

A prefix condition cannot restrict `storage.objects.list` to matching objects: listing is authorized against the bucket. The object-prefix condition above does not grant a filtered listing capability. Avoid separately granting unrestricted listing if names must remain private, and inspect project-level grants that can independently authorize access. See [IAM conditions and their limitations](https://docs.cloud.google.com/storage/docs/access-control/iam).

### 3. Use an authorized signer and a short duration

Signed URLs (V4) expire after at most 604800 seconds (7 days). `gcloud storage sign-url --duration=1h` signs with a service account, through `--impersonate-service-account`, an activated service account, or a key file, rather than ordinary `gcloud auth login` user credentials alone. The default duration is one hour. System-managed signing permits at most 12 hours because its signing key might not remain valid longer. Seven-day signing works with either `--private-key-file` or an account authorized through `gcloud auth activate-service-account`. See [the sign-url reference](https://docs.cloud.google.com/sdk/gcloud/reference/storage/sign-url).

Grant the signing service account the required object permission and grant the caller only the signing or impersonation permissions it needs. Public access prevention does not apply to signed URLs, so keep their durations short. Do not create a long-lived service-account key merely to obtain a longer link lifetime. See [signing prerequisites](https://docs.cloud.google.com/storage/docs/access-control/signing-urls-with-helpers) and [signed URLs](https://docs.cloud.google.com/storage/docs/access-control/signed-urls).

### 4. Set transport policy without inventing a bucket HTTPS switch

Use HTTPS for application requests and signed URLs. Where organization policy is available, configure `gcp.restrictTLSVersion` with denied values `TLS_VERSION_1` and `TLS_VERSION_1_1` to reject those older TLS versions for covered requests.

This guide has no source-verified bucket setting equivalent to S3's `aws:SecureTransport` Deny for rejecting plaintext HTTP. A minimum TLS-version policy is not proof that plaintext HTTP is blocked. The documented TLS constraint also does not apply to public Cloud Storage objects served from the Google Front End cache. See [TLS-version restrictions and their scope](https://docs.cloud.google.com/docs/security/compliance/restrict-tls-versions).

### 5. Add CMEK only when you need customer-controlled keys

Google-managed encryption is the default. For CMEK, select a Cloud KMS key in a compatible location and first grant the bucket project's Cloud Storage service agent `roles/cloudkms.cryptoKeyEncrypterDecrypter` on that key. Then set the bucket default through the Encryption configuration or the `gcloud storage buckets update` flag `--default-encryption-key=projects/REPLACE_WITH_PROJECT/locations/REPLACE_WITH_LOCATION/keyRings/REPLACE_WITH_KEY_RING/cryptoKeys/REPLACE_WITH_KEY`. See [standard encryption](https://docs.cloud.google.com/storage/docs/encryption/default-keys) and [CMEK setup](https://docs.cloud.google.com/storage/docs/encryption/using-customer-managed-keys).

The default key applies to subsequent writes that do not select another encryption method. It does not re-encrypt existing objects; those require a rewrite. Encryption does not repair public permissions: authorized reads are decrypted by the service. See [CMEK behavior and key replacement](https://docs.cloud.google.com/storage/docs/encryption/customer-managed-keys).

## Azure Blob Storage

### 1. Deny anonymous access and migrate away from Shared Key

Anonymous access is prohibited by default for Resource Manager storage accounts. Keep the account property `allowBlobPublicAccess` at `false` ("Allow Blob anonymous access: Disabled" under Settings > Configuration); it overrides any container set to Container or Blob access, so a per-container mistake cannot open data. Containers are private by default. The documented default interpretation of `allowBlobPublicAccess` is false; inspect existing accounts explicitly. See [anonymous-access remediation](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent) and [the property reference](https://learn.microsoft.com/en-us/javascript/api/%40azure/arm-storage/storageaccountpropertiesupdateparameters?view=azure-node-latest).

Before setting `allowSharedKeyAccess=false`, grant the application a Microsoft Entra data role at the narrowest useful scope, such as Storage Blob Data Reader on its container, and demonstrate an authorized read using that identity. A management-plane role alone is not a substitute for a Blob data role. See [assigning Blob data roles](https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access).

An unset or null `allowSharedKeyAccess` permits Shared Key authorization, just like `true`. Setting it to `false` rejects account-key-authorized requests, including service SAS and account SAS, while permitting properly authorized user delegation SAS. It does not prevent someone holding an account key from computing a SAS; it prevents using that SAS for authorization. See [preventing Shared Key authorization](https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent).

Azure Policy with the `Microsoft.Storage/storageAccounts/allowBlobPublicAccess` field audits or denies accounts that allow anonymous access. See [governing anonymous access](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent).

### 2. Require HTTPS and restrict the network route

Set `supportsHttpsTrafficOnly=true` in the storage-account resource and `minimumTlsVersion="TLS1_2"`. The CLI uses `--https-only true` and reports `enableHttpsTrafficOnly`; these are representations of the secure-transfer control. HTTPS-only rejects HTTP requests independently of authorization. See [secure transfer](https://learn.microsoft.com/en-us/azure/storage/common/storage-require-secure-transfer) and [storage-account resource properties](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/storageaccounts).

Azure documents TLS 1.2 as the service minimum from February 3, 2026. Keep the explicit TLS 1.2 setting and check clients rather than relying on an old unset-property interpretation. See [the TLS migration notice](https://learn.microsoft.com/en-us/azure/storage/common/transport-layer-security-configure-migrate-to-tls2) and [minimum TLS configuration](https://learn.microsoft.com/en-us/azure/storage/common/transport-layer-security-configure-minimum-version).

After granting and testing the Entra data role, apply the authorization and transport baseline:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_STORAGE_ACCOUNT' 'REPLACE_WITH_RESOURCE_GROUP'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not configuring"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not configuring"; exit 2; }
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the storage account; not configuring"; exit 2 ;;
    *)
      case "$2" in
        *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
          echo "substitute the resource group; not configuring"; exit 2 ;;
        *)
          az storage account update --name "$1" --resource-group "$2" \
            --allow-blob-public-access false --allow-shared-key-access false \
            --https-only true --min-tls-version TLS1_2 || exit
          az storage account show --name "$1" --resource-group "$2" \
            --query allowBlobPublicAccess --output tsv || exit
          az storage account show --name "$1" --resource-group "$2" \
            --query '{sharedKey:allowSharedKeyAccess,httpsOnly:enableHttpsTrafficOnly,tls:minimumTlsVersion,publicNetwork:publicNetworkAccess,networkRules:networkRuleSet,sasPolicy:sasPolicy}'
          ;;
      esac ;;
  esac
)
```

The first readback must be `false`; the remaining authorization and transport values must show Shared Key disabled, HTTPS required, and TLS 1.2. See [the account CLI reference](https://learn.microsoft.com/en-us/cli/azure/storage/account?view=azure-cli-latest).

Configure network access separately. Set `networkAcls.defaultAction=Deny` with only the required network rules, or set `publicNetworkAccess=Disabled` for a private-endpoint deployment. The corresponding account-update CLI options are `--default-action Deny` and `--public-network-access Disabled`. Review firewall exceptions as well as the default action. These restrictions can also deny legitimate external SAS consumers. See [storage network access](https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security).

For private access, create and approve a private endpoint for the `blob` subresource and configure private DNS, normally `privatelink.blob.core.windows.net`, for the client's network. Continue using the normal account Blob hostname; DNS should resolve it to the private endpoint inside that network. A private endpoint alone leaves the public route available, so also restrict or disable public network access. See [private endpoints and DNS](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints).

### 3. Use user delegation SAS and enforce the intended lifetime

Prefer a user delegation SAS secured by Microsoft Entra credentials over service or account SAS signed with the account key. Use HTTPS only, grant the least permission, such as read-only access to one blob, and use near-term expiry. See [the SAS overview](https://learn.microsoft.com/en-us/azure/storage/common/storage-sas-overview).

The CLI operation is `az storage blob generate-sas` with `--auth-mode login --as-user`. Supply the intended `--account-name`, `--container-name`, and `--name`, use `--permissions r --https-only`, and provide explicit UTC `--start` and `--expiry` values. A user delegation SAS cannot exceed seven days or outlive its delegation key. See [user delegation SAS creation](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blob-user-delegation-sas-create-cli) and [blob CLI parameters](https://learn.microsoft.com/en-us/cli/azure/storage/blob?view=azure-cli-latest).

The signer needs data permissions on the target and the `Microsoft.Storage/storageAccounts/blobServices/generateUserDelegationKey/action` permission at account scope or above (the built-in Storage Blob Delegator role grants it). For a container-scoped reader, use a separate account-scoped Storage Blob Delegator assignment when needed rather than broadening all its data access. See [delegation-key permissions](https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas) and [the Get User Delegation Key permission reference](https://learn.microsoft.com/en-us/rest/api/storageservices/get-user-delegation-key#permissions).

Configure the account's SAS expiration policy with a short upper interval and expiration action `Block`. The default action, `Log`, permits out-of-policy use and records it only when Azure Monitor diagnostics are configured; it does not enforce the interval. `Block` denies supported requests with an excessive validity interval or missing signed start. The CLI options are `--sas-exp` and `--sas-expiration-action Block`. Accounts with missing access-key creation times can require key rotation before policy configuration succeeds. See [SAS expiration policies](https://learn.microsoft.com/en-us/azure/storage/common/sas-expiration-policy).

The expiration action is not supported for service SAS associated with a stored access policy or user delegation SAS through the HDFS endpoint. It does apply to supported Blob user delegation SAS requests. The delegation key's own lifetime is separate, and a longer account policy cannot extend the seven-day user delegation limit. See [policy exceptions](https://learn.microsoft.com/en-us/azure/storage/common/sas-expiration-policy).

Plan revocation by SAS type:

- For a retained service-SAS integration, a container stored access policy can revoke associated SAS by removing the policy, changing its identifier, or expiring it. Preserve unrelated policies when updating the container ACL. Account SAS and user delegation SAS do not use that mechanism. See [stored access policies](https://learn.microsoft.com/en-us/rest/api/storageservices/define-stored-access-policy) and [SAS types](https://learn.microsoft.com/en-us/azure/storage/common/storage-sas-overview).
- For user delegation SAS, `az storage account revoke-delegation-keys` revokes all delegation keys for the account, affecting every dependent SAS. Revocation and RBAC changes can be delayed by caching; test the saved URL again rather than declaring immediate success. See [the revoke command](https://learn.microsoft.com/en-us/cli/azure/storage/account?view=azure-cli-latest) and [user delegation revocation](https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas).
- For account-key SAS without a stored policy, plan signing-key rotation and its wider application impact. Keeping `allowSharedKeyAccess=false` rejects account-key-authorized requests regardless of whether a SAS can still be generated. See [Shared Key prevention](https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent).

### 4. Apply retention deliberately

Container immutability provides write-once, read-many retention. A newly created time-based retention policy starts unlocked, allowing testing and adjustment. Locking is irreversible: the locked policy cannot be deleted or shortened, although permitted extensions remain possible. Test with disposable data before locking a production policy. Retention does not prevent authorized or anonymous reads and therefore follows the exposure fixes above. See [immutable storage](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview) and [container retention configuration](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-policy-configure-container-scope).

## Supabase Storage

### 1. Keep sensitive buckets private

Buckets are private by default; a public bucket means anyone with the URL can read the file, so use one only for assets that are meant to be public. Make the intent explicit when creating a bucket:

```javascript
const { data, error } = await supabase.storage.createBucket(
  'REPLACE_WITH_PRIVATE_BUCKET',
  { public: false }
);
if (error) throw error;
```

`false` is the private default. Public buckets bypass access controls for retrieving and serving files; uploads, deletes, moves, and copies still undergo access checks. A restrictive SELECT policy cannot make a public asset URL private. See [bucket access models](https://supabase.com/docs/guides/storage/buckets/fundamentals) and [createBucket](https://supabase.com/docs/reference/javascript/file-buckets-createbucket).

### 2. Scope every operation policy to the bucket and caller

Access to a private bucket is governed by row level security policies on `storage.objects`, and without policies Storage allows no uploads at all. Application-table RLS does not secure Storage. Write policies per operation and scope them to the intended bucket and owner. The existing ownership example needs the bucket predicate:

```sql
create policy "Individual user Access"
on storage.objects for select
to authenticated
using (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (select auth.jwt()->>'sub') = owner_id
);
```

If this policy already exists, amend its predicate rather than adding another permissive policy. Audit other policies that could independently allow cross-bucket access. `owner_id` records the creating user's JWT subject; ownership alone does not enforce authorization. Objects created through a service credential or the dashboard might not have the end-user ownership this policy expects. See [Storage ownership](https://supabase.com/docs/guides/storage/security/ownership) and [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security).

SELECT is not upload permission. For objects named under the authenticated user's UUID, add a separate INSERT policy:

```sql
create policy "Upload own files"
on storage.objects for insert
to authenticated
with check (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (storage.foldername(name))[1] = (select auth.uid())::text
  and (select auth.jwt()->>'sub') = owner_id
);
```

Use an authenticated user's Storage request for this ownership model. The path condition matches the companion [firebase-supabase.md](firebase-supabase.md) guide; the owner predicate also keeps the original ownership-based read model consistent. See [Storage access control](https://supabase.com/docs/guides/storage/security/access-control) and [path helpers](https://supabase.com/docs/guides/storage/schema/helper-functions).

Only if overwrites and deletion are intended, add their separate policies:

```sql
create policy "Update own files"
on storage.objects for update
to authenticated
using (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (select auth.jwt()->>'sub') = owner_id
)
with check (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (storage.foldername(name))[1] = (select auth.uid())::text
  and (select auth.jwt()->>'sub') = owner_id
);

create policy "Delete own files"
on storage.objects for delete
to authenticated
using (
  bucket_id = 'REPLACE_WITH_PRIVATE_BUCKET'
  and (select auth.jwt()->>'sub') = owner_id
);
```

Upsert additionally needs SELECT and UPDATE. UPDATE checks both the existing row through `USING` and its proposed state through `WITH CHECK`; keep the bucket boundary in both. Storage operations can require more than one SQL permission: moving needs SELECT and UPDATE, copying needs SELECT and INSERT, and deletion needs SELECT and DELETE. See [upload and upsert permissions](https://supabase.com/docs/guides/storage/security/access-control), [copy and move permissions](https://supabase.com/docs/guides/storage/management/copy-move-objects#permissions), [update](https://supabase.com/docs/reference/javascript/file-buckets-update), [move](https://supabase.com/docs/reference/javascript/file-buckets-move), [copy](https://supabase.com/docs/reference/javascript/file-buckets-copy), and [remove](https://supabase.com/docs/reference/javascript/file-buckets-remove).

### 3. Issue short signed URLs and protect service credentials

Share private objects with `supabase.storage.from('bucket').createSignedUrl('path.pdf', 3600)` from server code after authorizing the caller. The expiry argument is seconds; `3600` is an example, not a default:

```javascript
const { data, error } = await supabase.storage
  .from('REPLACE_WITH_PRIVATE_BUCKET')
  .createSignedUrl('path.pdf', 3600);
if (error) throw error;
```

`getPublicUrl` works for public buckets; constructing a public URL does not authorize a private download. Storage signed URLs use a dedicated internal signing key and stay valid until expiry even if you rotate or revoke Auth keys, disable legacy Auth keys, or migrate Auth signing algorithms. If signed URLs must be revoked, contact Supabase support. See [downloads and signing-key independence](https://supabase.com/docs/guides/storage/serving/downloads) and [createSignedUrl](https://supabase.com/docs/reference/javascript/file-buckets-createsignedurl).

The service-role key bypasses RLS and never reaches a browser. Server secret keys also carry privileged access; neither is an end-user credential. A privileged signing endpoint must enforce its own bucket, object, and caller authorization before issuing a URL. Follow [firebase-supabase.md](firebase-supabase.md) and the privileged-credential guidance in [pocketbase.md](pocketbase.md). See [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys).

## Verify

REASONED: Cloud comparison scope; no authorized cloud fixtures. A local Supabase stand-up opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Per the guide's cited sources listed in the next two sentences, exposed anonymous requests return fixture bytes and fixed private routes deny them while authorized controls succeed. The AWS, Cloudflare and Google Cloud sources are S3 Block Public Access (four settings, defaults, meaning of "public", IAM Access Analyzer); Cloudflare R2 public buckets, API tokens, presigned URLs; Google Cloud Storage uniform bucket-level access, public access prevention, signed URLs, `gcloud storage sign-url`. The Azure and Supabase sources are Azure Blob anonymous access remediation and SAS overview; and Supabase Storage buckets, access control, and downloads. Locally, all five Bash blocks passed bash -n and ShellCheck 0.11.0 with no diagnostics; 50 stubbed guard cases printed refusal messages without invoking curl. Those bash -n, ShellCheck and stubbed guard runs covered the five Bash blocks in an earlier form, whose guard refusals ended with status 0; none was re-run on the form that followed before 2026-11-29, whose guard refusals exit with status 2 and whose S3 block exits with status 3 when signing fails, returns an unsafe URL or returns a non-HTTPS URL, or the authorized control fails. Only the S3 block was re-run since, before its non-ASCII refusal, with the stubs recorded after step 2, and it now also exits 1 when the unsigned or expired request returns a 2xx, and 3 when either returns neither a 2xx nor a 403 that curl completed. The current S3 and step 3 blocks also refuse a value that holds a non-ASCII character with status 2 before any aws or curl call; no run of them is recorded here. These comparisons require controlled cloud resources and harmless fixture objects. No live cloud comparison below was run during authoring. Demonstrate exposed and fixed behavior on disposable fixtures without exposing production data. A transport failure, missing object, failed signing operation, or absent permission to inspect configuration is inconclusive.

### 1. Check signed-link lifetimes

**REASONED:** No authorized signing identities or fixture buckets were supplied. For each provider, issue a short-lived GET link for a known object, require successful access before expiry, then repeat the same saved URL after expiry and require denial. A newly generated URL is not an expiry test. The documented limits distinguish the intended behavior:

| Provider | Expiry control | Documented default and limit |
| --- | --- | --- |
| S3 | `aws s3 presign --expires-in` | REASONED: Signed-link lifetime scope; no authorized provider signing identity or known cloud object is available. Per the guide's cited AWS CLI `s3 presign` (`--expires-in` default and maximum), the same saved URL should read the fixture before expiry and be denied afterward; an exposed public route must be tested separately. Local stub signing recorded --expires-in 60 and the identical saved URL on both signed requests; it did not validate AWS signing or expiry. That stub run covered the S3 Verify block in an earlier form, whose guard refusals ended with status 0; the forms that followed, whose guard refusals exit with status 2 and whose signing-failure and failed-control arms exit with status 3, were run, before the non-ASCII refusal, only with the curl, aws and sleep stubs recorded after the step 2 block. The current form also refuses an S3 URI or object URL that holds a non-ASCII character with status 2 before any aws or curl call; no run of it is recorded here. Default 3600 seconds; maximum 604800. Signing credentials can expire sooner. [CLI](https://docs.aws.amazon.com/cli/latest/reference/s3/presign.html). |
| R2 | JavaScript signer `expiresIn` | REASONED: Signed-link lifetime scope; no authorized provider signing identity or known cloud object is available. Per the guide's cited Cloudflare R2 public buckets, API tokens, presigned URLs, the same saved URL should read the fixture before expiry and be denied afterward; an exposed public route must be tested separately. The generic GET block in step 3 passed bash -n and ShellCheck 0.11.0 with no diagnostics, and stub execution printed http=200 exit=0 err=; no provider signer ran. The bash -n, ShellCheck and stub runs covered the step 3 block in an earlier form, whose guard refusals ended with status 0; none was re-run on the current form, whose guard refusals exit with status 2. Set explicitly; supported lifetime 1-604800 seconds. Use the S3 API domain. [Presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/). |
| GCS | `gcloud storage sign-url --duration` | REASONED: Signed-link lifetime scope; no authorized provider signing identity or known cloud object is available. Per the guide's cited Google Cloud Storage uniform bucket-level access, public access prevention, signed URLs, `gcloud storage sign-url`, the same saved URL should read the fixture before expiry and be denied afterward; an exposed public route must be tested separately. The generic GET block in step 3 passed bash -n and ShellCheck 0.11.0 with no diagnostics, and stub execution printed http=200 exit=0 err=; no provider signer ran. The bash -n, ShellCheck and stub runs covered the step 3 block in an earlier form, whose guard refusals ended with status 0; none was re-run on the current form, whose guard refusals exit with status 2. Default 1h; maximum 12h with system-managed signing, or 7d with `--private-key-file` or an activated service account. [CLI](https://docs.cloud.google.com/sdk/gcloud/reference/storage/sign-url). |
| Azure | `generate-sas --auth-mode login --as-user`, with explicit start and expiry | REASONED: Signed-link lifetime scope; no authorized provider signing identity or known cloud object is available. Per the guide's cited Azure user delegation SAS CLI, the same saved URL should read the fixture before expiry and be denied afterward; an exposed public route must be tested separately. The generic GET block in step 3 passed bash -n and ShellCheck 0.11.0 with no diagnostics, and stub execution printed http=200 exit=0 err=; no provider signer ran. The bash -n, ShellCheck and stub runs covered the step 3 block in an earlier form, whose guard refusals ended with status 0; none was re-run on the current form, whose guard refusals exit with status 2. User delegation maximum 7d, bounded by the delegation key and any applicable stricter policy. [Creation](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blob-user-delegation-sas-create-cli). |
| Supabase | `createSignedUrl(path, seconds)` | REASONED: Signed-link lifetime scope; no authorized provider signing identity or known cloud object is available. A local Supabase stand-up opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Per the guide's cited Supabase createBucket and createSignedUrl, the same saved URL should read the fixture before expiry and be denied afterward; an exposed public route must be tested separately. The local JavaScript syntax check passed with no diagnostics; it did not execute createSignedUrl. Supply seconds explicitly; 3600 is an example, not a default. Auth-key rotation does not revoke the link. [Reference](https://supabase.com/docs/reference/javascript/file-buckets-createsignedurl), [revocation caveat](https://supabase.com/docs/guides/storage/serving/downloads). |

### 2. Prove authorized S3 access, anonymous denial, and expiry

**REASONED:** No S3 account, signing role, or known object was supplied. On a deliberately exposed disposable fixture, an unsigned GET returns its bytes; after the public-access baseline, that same unsigned GET must be denied while an authorized HTTPS GET succeeds. The saved signed URL must subsequently fail after expiry. See [public-access behavior](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html) and [presigned URL behavior](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

REASONED: S3 known-object and GET control scope; no authorized S3 signing identity or fixture bucket is available. Per the guide's cited S3 presigned URL permissions, expiry, revocation, and signature age, the authorized GET must succeed before anonymous denial can establish the fix. Locally, Bash syntax and ShellCheck 0.11.0 passed; injected responses printed 200/403/403, while a failed first control printed 'authorized control failed; no access-control conclusion' and made no later requests. These are stub observations, not S3 outcomes. The Bash syntax, ShellCheck and stub runs covered the S3 Verify block in an earlier form, whose guard refusals ended with status 0; none was re-run before 2026-11-29 on the form that followed, whose guard refusals exit with status 2 and whose signing-failure and failed-control arms exit with status 3. Stub runs on 2026-11-29 of that form and of the form changed that day, before its non-ASCII refusal, are recorded after the block. The current form also refuses an S3 URI or object URL that holds a non-ASCII character with status 2 before any aws or curl call; no run of it is recorded here. Use the same bucket and object in both arguments, with the correct regional endpoint. First prove the object exists and is readable WITH authorization, so a later anonymous denial is about access, not a missing object. S3 also returns `403` for an object you cannot list. Presigning signs a GET, so test with GET.

REASONED: following block; S3 public-access and presigned-URL documentation supply the expected outcomes; no authorized S3 account, signing role or known object was supplied.

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set -- PASTE_WHOLE_BLOCK 's3://REPLACE_WITH_BUCKET/model.safetensors' 'https://REPLACE_WITH_BUCKET.s3.REPLACE_WITH_REGION.amazonaws.com/model.safetensors'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the S3 URI holds a non-ASCII character: give the bucket's name exactly as S3 lists it, with no xn-- conversion, and choose an object whose key is ASCII; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the unsigned URL holds a non-ASCII character: give the bucket's name exactly as S3 lists it, with no xn-- conversion, and choose an object whose key is ASCII; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the S3 URI; not probing"; exit 2 ;;
    *)
      case "$2" in
        *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|""|*[[:cntrl:]]*)
          echo "substitute the same object's unsigned HTTPS URL; not probing"; exit 2 ;;
        https://*)
          # First prove the object exists and is readable WITH authorization.
          # S3 also returns 403 for an object you cannot list. presign signs a GET.
          set -- "$2" "$(aws s3 presign "$1" --expires-in 60)"
          case "$2" in
            *'"'*) echo "signing failed or returned an unsafe URL; not probing"; exit 3 ;;
            *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|""|*[[:cntrl:]]*|*\\*)
              echo "signing failed or returned an unsafe URL; not probing"; exit 3 ;;
            https://*)
              # The URL is a credential. The builtin printf feeds curl on stdin, never argv.
              # AWS percent-encodes the URL; quotes, backslashes and controls were rejected.
              set -- "$1" "$2" "$(printf 'url = "%s"\n' "$2" |
                curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
                  -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --config -)"
              printf '%s\n' "$3"
              case "$3" in
                "http=200 exit=0 "*)
                  # Then the SAME object's unsigned URL must be denied; expected S3 403.
                  set -- "$1" "$2" "$3" "$(curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
                    -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1")"
                  printf 'unsigned: %s\n' "$4"
                  # And the saved signed URL must stop working once it expires.
                  sleep 61
                  set -- "$1" "$2" "$3" "$4" "$(printf 'url = "%s"\n' "$2" |
                    curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
                      -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --config -)"
                  printf 'expired: %s\n' "$5"
                  # Drop both URLs; keep the unsigned and expired results and the block's status:
                  # 1 (a finding) outranks 3 (inconclusive), which outranks 0.
                  set -- "$4" "$5" 0
                  case "$1" in
                    "http=403 exit=0 "*) ;;
                    "http=2"??" exit="*) echo "FINDING: the unsigned URL returned the object"; set -- "$1" "$2" 1 ;;
                    *) echo "unsigned request: no S3 403 and no object; inconclusive"; set -- "$1" "$2" 3 ;;
                  esac
                  case "$2" in
                    "http=403 exit=0 "*) ;;
                    "http=2"??" exit="*) echo "FINDING: the expired signed URL returned the object"; set -- "$1" "$2" 1 ;;
                    *) echo "expired signed URL: no S3 403 and no object; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
                  esac
                  [ "$3" != 0 ] || echo "authorized 200, unsigned 403, expired 403: this object matches the fixed outcome"
                  exit "$3" ;;
                *) echo "authorized control failed; no access-control conclusion"; exit 3 ;;
              esac ;;
            *) echo "signing did not return HTTPS; not probing"; exit 3 ;;
          esac ;;
        *) echo "use the canonical unsigned HTTPS object URL; not probing"; exit 2 ;;
      esac ;;
  esac
)
```

REASONED: preceding block; S3 signing, authorized control, anonymous denial, expiry sequence, and local guards. No authorized S3 account or fixture object is available. Per the guide's cited S3 Block Public Access (four settings, defaults, meaning of "public", IAM Access Analyzer) and S3 presigned URL permissions, expiry, revocation, and signature age, exposed unsigned reads return bytes and fixed reads follow the sequence below. Bash syntax and ShellCheck 0.11.0 passed without diagnostics. Injected response sequences printed 200/200/200 and 200/403/403; a failed authorized control stopped later requests. Six unsafe signing-output cases printed refusal messages without invoking curl. These local stubs establish shell control flow only. The Bash syntax, ShellCheck and stub runs covered the preceding block in an earlier form, whose guard refusals ended with status 0; none was re-run before 2026-11-29 on the form that followed, whose guard refusals exit with status 2 and whose signing-failure and failed-control arms exit with status 3. The form changed on 2026-11-29 also classifies the unsigned and expired requests, as the current form does: 0 only for 200/403/403, 1 when either returns a 2xx, and otherwise 3. Stub runs on 2026-11-29 (Bash 5.3.9, curl, aws and sleep stubs, no network) gave the form before that change 0 for 200/200/200, 200/403/200 and a failed unsigned request, and 6 when the expired request failed after a 200/200. In those runs the form changed that day, before its non-ASCII refusal, gave 1 for 200/200/200, 200/403/200 and 200/200 with a failed expired request, 3 for a failed unsigned request, 0 for 200/403/403, 3 for a failed authorized control and 2 for a placeholder; the signed URL reached curl on stdin only. A 200 that ended with curl exit 28 gave the form before that change 0 on the unsigned request and 28 on the expired one, and the form changed that day 1 for each. The current form also refuses an S3 URI or object URL that holds a non-ASCII character with status 2 before any aws or curl call; no run of it is recorded here. Expected sequence: authorized `200`, anonymous `403`, then denial of the expired signed URL. A DNS, TLS, proxy, or local curl error is inconclusive. Client proxies are disabled so a proxy cannot answer for S3. One object is not the whole bucket: repeat for other keys, prefixes, and enabled access paths.

The signed URL stays out of curl's process arguments because the shell's builtin `printf` supplies it through stdin. The block generates it by command substitution and it is never typed, so it is not in this block's shell history. This does not protect it from shell tracing, copied terminal output, or the account owner's process inspection. Keep `set -x` off. The curl status fields require curl 7.75.0 or later.

### 3. Check known objects on every other enabled route

**REASONED:** No R2, GCS, Azure, or Supabase fixture accounts or URLs were supplied. Use the following GET probe first with an authorized signed URL, then with the same object's unsigned URL. It prints headers and the response body, so use only harmless fixture data. Preserve the successful authorized control and the denial response. For expiry or revocation checks, repeat the saved signed URL.

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  # A signed URL substituted on the set -- line is a credential and enters shell
  # history. Use a short-lived signed URL or clear that history line afterward.
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_FIXTURE_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|""|*[[:cntrl:]]*)
      echo "substitute a complete fixture URL without control characters; not probing"; exit 2 ;;
    https://*)
      set -- "${1//\\/\\\\}"
      set -- "${1//\"/\\\"}"
      printf 'url = "%s"\n' "$1" |
        curl -q -g -sS -i --noproxy '*' --connect-timeout 5 --max-time 20 \
          -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --config -
      ;;
    *) echo "use an HTTPS fixture URL; not probing"; exit 2 ;;
  esac
)
```

REASONED: preceding block; generic HTTPS fixture GET, URL guards and escaping, credential handling, and provider comparisons. No R2, GCS, Azure, or Supabase fixture accounts or URLs are available. A local Supabase stand-up opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Per the guide's cited sources listed in the next sentence, exposed anonymous routes serve bytes and fixed private routes deny them while authorized controls succeed. Those cited sources are Cloudflare R2 public buckets, API tokens, presigned URLs; Google Cloud Storage uniform bucket-level access, public access prevention, signed URLs, `gcloud storage sign-url`; Azure Blob anonymous access remediation and SAS overview; and Supabase Storage buckets, access control, and downloads. Bash syntax and ShellCheck 0.11.0 passed without diagnostics; a stub printed http=200 exit=0 err= and recorded the escaped URL on stdin, absent from argv. HTTP and control-character inputs printed refusal messages without invoking curl. The Bash syntax, ShellCheck and stub runs covered the preceding block in an earlier form, whose guard refusals ended with status 0; none was re-run on the current form, whose guard refusals exit with status 2. This does not establish remote access control or credential secrecy. A pasted signed URL can enter shell history even though it is absent from curl's arguments, and stdin does not protect it from shell tracing or the account owner's process inspection. Use a shell session configured not to retain credentials, and do not record signed URLs in test reports.

| Provider | Required comparison |
| --- | --- |
| R2 | **REASONED:** No bucket, Access application, or domain fixtures were supplied. GET the same known key through the S3 API signed URL, `r2.dev`, and every custom domain. An exposed route serves the fixture without authorization. Fixed `r2.dev` must not serve it; protected custom domains must deny or challenge an unauthorized caller while the authorized Access or WAF flow succeeds. A login page with status 200 is not the object: inspect bytes and redirects. [Public routes](https://developers.cloudflare.com/r2/buckets/public-buckets/), [Access protection](https://developers.cloudflare.com/r2/tutorials/cloudflare-access/). |
| GCS | **REASONED:** No bucket or IAM fixture was supplied. GET the known object's unsigned URL before and after prevention: an exposed public object returns bytes; enforced prevention denies anonymous access with `401` or `403`. Its valid signed URL can still succeed, so signed success does not mean prevention failed. [Prevention behavior](https://docs.cloud.google.com/storage/docs/public-access-prevention). |
| Azure | **REASONED:** No storage account or request-version fixtures were supplied. GET a known blob anonymously and with authorization before and after account-level denial. Require anonymous denial and a successful authorized control. The remediation page documents `401` or `409` depending on request version; the configuration page describes `403`. Do not declare one universal code: inspect the error, request/service version, and returned bytes. [Remediation](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent), [configuration](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-configure). |
| Supabase | **REASONED:** No project or user sessions were supplied. Request the known file through its public asset URL before and after making the fixture bucket private. Exposed returns the file; fixed returns an error, not the file. An authorized private download or deliberately issued signed URL must still succeed. [Bucket access](https://supabase.com/docs/guides/storage/buckets/fundamentals), [downloads](https://supabase.com/docs/guides/storage/serving/downloads). |

### 4. Inspect effective settings, permissions, and independent controls

**REASONED:** No cloud inventories or deployed client bundles were supplied. The provider's public-access view must show no unintended public access: IAM Access Analyzer for S3, with an account-level analyzer in every bucket Region, has no unexplained active or archived public findings; and GCS descriptions show prevention `enforced`, or `inherited` with an effective enforcing `storage.publicAccessPrevention` policy. The provider's public-access view must also show no unintended public access for Azure and R2: the Azure Resource Graph inventory of `allowBlobPublicAccess` shows `false` on every account, and R2 has no Public Development URL and no unprotected custom domain. `inherited` alone is not a pass. Compare against deliberately exposed fixtures whose settings and requests reveal the exposure. See [S3 analysis](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-analyzer.html), [GCS policy inspection](https://docs.cloud.google.com/storage/docs/using-public-access-prevention), [Azure inventory](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent), and [R2 routes](https://developers.cloudflare.com/r2/buckets/public-buckets/).

| Control | Required exposed/fixed comparison |
| --- | --- |
| S3 policy scope and transport | **REASONED:** No IAM roles or controlled HTTP/VPC fixtures were supplied. As the application role, request `GetObject` inside and outside `uploads/`, and `ListObjectsV2` with allowed and unrelated prefixes. The broad-policy fixture permits excess access; the scoped role permits only intended requests. On an isolated harmless fixture, compare authenticated HTTP and HTTPS GETs before and after the transport Deny. Use disposable credentials confined to that fixture, never production credentials over HTTP. If the endpoint Deny is selected, repeat the authorized HTTPS GET inside and outside that endpoint. [IAM policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-policies-s3.html), [transport conditions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html), [endpoint restrictions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html). |
| R2 token scope and CORS | **REASONED:** No application token or browser fixture was supplied. Use the token to GET a known object in its permitted bucket and another bucket, and attempt an upload with a read-only token. Broad credentials permit excess operations; scoped credentials deny them. In a browser, request a presigned upload from allowed and unrelated origins with the intended method and headers. Correct CORS permits the intended browser flow; it does not prevent a non-browser caller using a valid signature. [Tokens](https://developers.cloudflare.com/r2/api/tokens/), [CORS](https://developers.cloudflare.com/r2/buckets/cors/). |
| GCS conditions and TLS | **REASONED:** No conditional service account or organization-policy fixture was supplied. GET known objects inside and outside the prefix before and after the grant deadline; only the intended object and time window should work after broad grants are removed. Separately attempt object listing; do not accept an assumed prefix-filtered result. Compare a controlled GET to `https://storage.googleapis.com/REPLACE_WITH_BUCKET/REPLACE_WITH_OBJECT` using TLS 1.1 and TLS 1.2 under the documented TLS test procedure. Require the provider's policy denial for the restricted version and a successful supported-version control; a local TLS-library failure proves nothing about the policy. This does not test plaintext HTTP rejection. [Conditions](https://docs.cloud.google.com/storage/docs/access-control/iam), [TLS testing](https://docs.cloud.google.com/docs/security/compliance/restrict-tls-versions). |
| Azure authorization and network | **REASONED:** No Entra identity, SAS fixtures, private endpoint, or external host was supplied. GET the same known blob using Entra authorization, user delegation SAS, and account/service SAS before and after Shared Key denial. The first two remain usable with sufficient permissions; account-key authorization is rejected. Check account readbacks, then repeat an authorized HTTPS GET inside and outside the selected network boundary. The private client must resolve the normal Blob hostname to the private endpoint and succeed; an excluded public client must be denied. A private endpoint without public-route restriction is the exposed comparison. [Shared Key behavior](https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent), [network access](https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security), [private DNS](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints). |
| Supabase operation and bucket scope | **REASONED:** No project with two buckets and two user sessions was supplied. As each user, call `download`, `upload`, `update`, `move`, `copy`, and `remove` on disposable objects owned by each user in both buckets. The original owner-only policy admits owned rows across buckets; corrected policies admit only the intended bucket and operations. Confirm that SELECT alone does not authorize upload, and that optional UPDATE/DELETE policies are absent when those operations are unwanted. Run a separate privileged-server control; its RLS bypass is not evidence that end-user policies work. [Access control](https://supabase.com/docs/guides/storage/security/access-control), [ownership](https://supabase.com/docs/guides/storage/security/ownership), [API keys](https://supabase.com/docs/guides/getting-started/api-keys). |
| Revocation and Azure SAS policy | **REASONED:** No disposable signing credentials or diagnostic workspace was supplied. Save a working fixture URL, revoke its applicable signer permission/key or Azure stored policy/delegation key, and repeat the same GET after documented propagation. For Azure, use a still-unexpired SAS whose interval exceeds the configured limit: `Log` permits it and diagnostics record out-of-policy use; `Block` denies supported requests. Include the documented HDFS and stored-policy exceptions. For Supabase, Auth-key rotation must not be reported as Storage URL revocation; compare expiry or support-assisted revocation instead. [S3 URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [Azure policy](https://learn.microsoft.com/en-us/azure/storage/common/sas-expiration-policy), [delegation revocation](https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas), [Supabase signing](https://supabase.com/docs/guides/storage/serving/downloads). |
| Encryption, retention, and audit | **REASONED:** No KMS keys, retention fixtures, or logging destinations were supplied. Inspect a new object's encryption metadata after selecting the intended default; compare an existing object's unchanged key before a deliberate rewrite. With S3 versioning enabled, overwrite a harmless fixture and retrieve its prior version. Compare permanent deletion of an unlocked version with a retained version, including authorized governance bypass versus compliance denial. For MFA Delete, attempt a permanent version deletion and a versioning-state change with no MFA token and require denial, then repeat with a valid root MFA token (root account, CLI or API only) and require success. For the `s3:signatureAge` limit, present a signed URL whose signature is older than the configured age but still within its own expiry window and require the policy to deny it, distinguishing signature-age denial from ordinary URL expiry, while a freshly signed URL to the same object succeeds. For Azure, on an unlocked disposable time-based retention policy, shorten it using its current ETag and require success (unlocked policies remain editable); then lock that policy, confirm the `Locked` state, and require that both shortening and deleting it are refused by immutability. Use current ETags so a stale-precondition failure cannot masquerade as enforcement. Issue a known S3 object GET/PUT and locate the data-event and access-log records after delivery. Inspect R2 lifecycle rules and observe a disposable expired object's eventual deletion; do not count the lifecycle deadline as immediate revocation. [S3 encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-encryption.html), [GCS CMEK](https://docs.cloud.google.com/storage/docs/encryption/customer-managed-keys), [Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [MFA Delete](https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiFactorAuthenticationDelete.html), [signature age](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [Azure retention](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-policy-configure-container-scope), [CloudTrail](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html), [access logging](https://docs.aws.amazon.com/AmazonS3/latest/userguide/enable-server-access-logging.html), [R2 lifecycle](https://developers.cloudflare.com/r2/buckets/object-lifecycles/). |

**REASONED:** No actual application credential inventory, repository deployment secrets, or client bundle was supplied. Application credentials must be scoped to one bucket or prefix, and no root, account-key, or service-role credential may appear in client code or the repository. Inspect the deployed bundle and its source maps, and compare with a disposable positive-control build containing a known dummy credential so the inspection can detect the condition it claims to exclude. See [machine-auth.md](machine-auth.md), [secrets.md](secrets.md), and [Supabase credential privileges](https://supabase.com/docs/guides/getting-started/api-keys).

### Verification scope and local observations

REASONED: Local observation provenance; the original authoring evidence is unavailable for authentication, so the following report of the original authoring runs is retained unauthenticated. This marking run independently passed bash -n and ShellCheck 0.11.0 on five blocks with no diagnostics, parsed seven JSON examples, passed two JavaScript syntax checks with no diagnostics, and observed 50 stubbed guard refusals without invoking curl. These runs establish local syntax and selected guards, not the provider comparisons. This marking run covered the five Bash blocks in an earlier form, whose guard refusals ended with status 0; none was re-run on the form that followed before 2026-11-29, whose guard refusals exit with status 2 and whose S3 block exits with status 3 when signing fails, returns an unsafe URL or returns a non-HTTPS URL, or the authorized control fails. Only the S3 block was re-run since, before its non-ASCII refusal, with the stubs recorded after step 2, and it now also exits 1 when the unsigned or expired request returns a 2xx, and 3 when either returns neither a 2xx nor a 403 that curl completed. The current S3 and step 3 blocks also refuse a value that holds a non-ASCII character with status 2 before any aws or curl call; no run of them is recorded here. The provider behavior rests on the following Sources entries together, listed across this sentence and the next: S3 Block Public Access (four settings, defaults, meaning of "public", IAM Access Analyzer); S3 presigned URL permissions, expiry, revocation, and signature age; Cloudflare R2 public buckets, API tokens, presigned URLs. The Sources entries continuing that list are Google Cloud Storage uniform bucket-level access, public access prevention, signed URLs, `gcloud storage sign-url`; Azure Blob anonymous access remediation and SAS overview; Supabase Storage buckets, access control, and downloads; Supabase createBucket; and createSignedUrl. Historical report: All five bash blocks passed ShellCheck 0.11.0 and `bash -n` during authoring. Local guard tests refused embedded `REPLACE_WITH_` placeholders, `example.com`, angle brackets, empty arguments, and omitted or shortened `set --` lines in 50 cases. The repository's guard-convention scanner reported no findings on these blocks. All seven JSON examples parsed, and the two JavaScript examples passed syntax checking. The historical bash -n, ShellCheck and guard runs also covered the five Bash blocks in an earlier form, whose guard refusals ended with status 0.

REASONED: Historical evidence boundary; no original authoring receipts, authorized cloud fixtures, or deployed bundle are available. A local Supabase stand-up opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. The preceding local reruns do not establish SQL policy enforcement or cloud outcomes. Per the guide's cited Supabase Storage buckets, access control, and downloads, exposed public retrieval serves bytes while fixed private retrieval requires authorization; this remains unobserved here. The following statement describes the original authoring report, not subsequent gate runs: These are local syntax and guard results only. SQL policies were source-traced but not executed against Supabase. No live cloud behavior, deployed-bundle inspection, or whole-corpus gate result is claimed.

| Check scope | Deployment comparison and prerequisites | Status |
| --- | --- | --- |
| Cloud and application checks | REASONED: Full cloud and application comparison inventory; the accounts, identities, objects, policies, networks, keys, logs, sessions, and client build listed here are unavailable. A local Supabase stand-up opens listeners; the authoring host forbids that without an isolated network namespace, and none was available. Per the guide's cited S3 presigned URL permissions, expiry, revocation, and signature age; Cloudflare R2 public buckets, API tokens, presigned URLs; GCS IAM conditions and listing limitations; Azure network restrictions; and Supabase Storage buckets, access control, and downloads, these comparisons require the exposed/fixed outcomes specified above, including successful authorized controls. Local Bash and JavaScript syntax checks passed without diagnostics, seven JSON examples parsed, and 50 stubbed guard cases refused inputs without invoking curl; provider enforcement remains unobserved. The Bash syntax checks and stubbed guard cases covered the five Bash blocks in an earlier form, whose guard refusals ended with status 0; none was re-run on the form that followed before 2026-11-29, whose guard refusals exit with status 2 and whose S3 block exits with status 3 when signing fails, returns an unsafe URL or returns a non-HTTPS URL, or the authorized control fails. Only the S3 block was re-run since, before its non-ASCII refusal, with the stubs recorded after step 2, and it now also exits 1 when the unsigned or expired request returns a 2xx, and 3 when either returns neither a 2xx nor a 403 that curl completed. The current S3 and step 3 blocks also refuse a value that holds a non-ASCII character with status 2 before any aws or curl call; no run of them is recorded here. Demonstrate every REASONED comparison above with controlled S3, R2, GCS, Azure, and Supabase accounts; harmless objects; narrowly scoped application and signing identities; organization-policy access; TLS and private-network fixtures; KMS keys; retention and logging fixtures; Azure diagnostics; two Supabase users and buckets; and the deployed client build. Record effective settings, CLI/SDK versions, operations, identities, response/error codes and request versions, object-byte controls, expiry/revocation timing, logs, and disposable-data cleanup. Include S3 account and bucket readbacks, ACL migration, transport and endpoint denials, signature-age policy, versioning/Object Lock/MFA Delete behavior, Azure SAS-policy exceptions and delegation revocation, GCS conditional IAM and signing modes, every R2 route and CORS flow, and Supabase cross-bucket and per-operation denials. Never retain usable signed URLs or credentials in the record. | REASONED from the cited vendor documentation; live behavior is not demonstrated. |

## Common mistakes

- Making a bucket public to fix a broken download link, when the fix was a signed URL.
- A presigned URL or SAS with a multi-day expiry pasted into a chat or ticket; it is a credential until it expires.
- Treating Block Public Access, encryption, HTTPS, a private endpoint, and retention as interchangeable controls.
- Assuming a new-bucket default proves the state of an existing bucket or account.
- Removing public grants only from the visible policy while leaving another route, ACL, inherited grant, or permissive RLS policy effective.
- Protecting an R2 custom domain while leaving `r2.dev` enabled.
- Calling GCS `inherited` public access prevention a pass without inspecting the effective organization policy.
- Expecting a GCS object-prefix condition to filter bucket listing.
- Disabling Azure Shared Key before granting and testing the replacement Entra data role.
- Treating Azure SAS `Log` as enforcement, or assuming Shared Key denial prevents offline SAS generation.
- Using an error for a nonexistent object as proof that anonymous access is blocked.
- Rotating Supabase Auth keys and assuming existing Storage signed URLs were revoked.
- Enabling irreversible retention before testing recovery, deletion, and operational requirements.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- S3 Block Public Access (four settings, defaults, meaning of "public", IAM Access Analyzer): https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html and https://docs.aws.amazon.com/AmazonS3/latest/userguide/configuring-block-public-access-bucket.html
- S3 Object Ownership (Bucket owner enforced default, ACLs disabled): https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html
- AWS CLI `s3 presign` (`--expires-in` default and maximum): https://docs.aws.amazon.com/cli/latest/reference/s3/presign.html
- Cloudflare R2 public buckets, API tokens, presigned URLs: https://developers.cloudflare.com/r2/buckets/public-buckets/ , https://developers.cloudflare.com/r2/api/tokens/ , https://developers.cloudflare.com/r2/api/s3/presigned-urls/
- Google Cloud Storage uniform bucket-level access, public access prevention, signed URLs, `gcloud storage sign-url`. Google Cloud documentation sources: https://docs.cloud.google.com/storage/docs/uniform-bucket-level-access , https://docs.cloud.google.com/storage/docs/using-uniform-bucket-level-access , https://docs.cloud.google.com/storage/docs/public-access-prevention , https://docs.cloud.google.com/storage/docs/access-control/signed-urls , https://docs.cloud.google.com/sdk/gcloud/reference/storage/sign-url
- Azure Blob anonymous access remediation and SAS overview: https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent and https://learn.microsoft.com/en-us/azure/storage/common/storage-sas-overview
- Supabase Storage buckets, access control, and downloads: https://supabase.com/docs/guides/storage/buckets/fundamentals , https://supabase.com/docs/guides/storage/security/access-control , https://supabase.com/docs/guides/storage/serving/downloads
- [S3 general purpose bucket defaults](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingBucket.html).
- [Account Block Public Access update](https://docs.aws.amazon.com/cli/latest/reference/s3control/put-public-access-block.html) and [readback](https://docs.aws.amazon.com/cli/latest/reference/s3control/get-public-access-block.html).
- [Bucket Block Public Access update](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-public-access-block.html), [readback](https://docs.aws.amazon.com/cli/latest/reference/s3api/get-public-access-block.html), and [policy status](https://docs.aws.amazon.com/cli/latest/reference/s3api/get-bucket-policy-status.html).
- [Ownership update](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-bucket-ownership-controls.html) and [readback](https://docs.aws.amazon.com/cli/latest/reference/s3api/get-bucket-ownership-controls.html).
- [IAM Access Analyzer for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-analyzer.html).
- [S3 application IAM policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-policies-s3.html).
- [S3 transport, service-principal exceptions, and prefix conditions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html).
- [S3 VPC endpoint policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html).
- [S3 presigned URL permissions, expiry, revocation, and signature age](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).
- [S3 default encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-encryption.html), [encryption CLI](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-bucket-encryption.html), [encryption-rule defaults](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ServerSideEncryptionRule.html), and [Bucket Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html).
- [S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html), [Object Lock modes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [irreversible Object Lock configuration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-configure.html), and [MFA Delete](https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiFactorAuthenticationDelete.html).
- [S3 server access logging](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerLogs.html), [destination policy and setup](https://docs.aws.amazon.com/AmazonS3/latest/userguide/enable-server-access-logging.html), and [CloudTrail S3 data events](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html).
- [R2 with Cloudflare Access](https://developers.cloudflare.com/r2/tutorials/cloudflare-access/), [CORS](https://developers.cloudflare.com/r2/buckets/cors/), and [object lifecycles](https://developers.cloudflare.com/r2/buckets/object-lifecycles/).
- [GCS CLI creation defaults](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/create), [bucket update](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/update), [bucket description](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/describe), and [bucket API fields](https://docs.cloud.google.com/storage/docs/json_api/v1/buckets).
- [GCS public access prevention and organization-policy setup](https://docs.cloud.google.com/storage/docs/using-public-access-prevention).
- [GCS IAM conditions and listing limitations](https://docs.cloud.google.com/storage/docs/access-control/iam) and [version-3 policy management](https://docs.cloud.google.com/storage/docs/access-control/using-iam-permissions).
- [GCS signed-URL authorization prerequisites](https://docs.cloud.google.com/storage/docs/access-control/signing-urls-with-helpers).
- [Google Cloud TLS-version organization policy and limitations](https://docs.cloud.google.com/docs/security/compliance/restrict-tls-versions).
- [GCS standard encryption](https://docs.cloud.google.com/storage/docs/encryption/default-keys), [CMEK behavior](https://docs.cloud.google.com/storage/docs/encryption/customer-managed-keys), and [service-agent and default-key setup](https://docs.cloud.google.com/storage/docs/encryption/using-customer-managed-keys).
- [Azure anonymous-access configuration and response-code caveat](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-configure).
- [Azure account property defaults](https://learn.microsoft.com/en-us/javascript/api/%40azure/arm-storage/storageaccountpropertiesupdateparameters?view=azure-node-latest) and [storage-account resource properties](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/storageaccounts).
- [Azure Shared Key prevention](https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent) and [scoped Blob data roles](https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access).
- [Azure secure transfer](https://learn.microsoft.com/en-us/azure/storage/common/storage-require-secure-transfer), [minimum TLS configuration](https://learn.microsoft.com/en-us/azure/storage/common/transport-layer-security-configure-minimum-version), and [February 2026 TLS migration](https://learn.microsoft.com/en-us/azure/storage/common/transport-layer-security-configure-migrate-to-tls2).
- [Azure network restrictions](https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security) and [private endpoints and DNS](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints).
- [Azure account CLI, SAS-policy flags, and delegation-key revocation](https://learn.microsoft.com/en-us/cli/azure/storage/account?view=azure-cli-latest) and [Blob CLI SAS parameters](https://learn.microsoft.com/en-us/cli/azure/storage/blob?view=azure-cli-latest).
- [Azure user delegation SAS CLI](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blob-user-delegation-sas-create-cli), [permissions and revocation semantics](https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas), [SAS expiration policy](https://learn.microsoft.com/en-us/azure/storage/common/sas-expiration-policy), and [stored access policy revocation](https://learn.microsoft.com/en-us/rest/api/storageservices/define-stored-access-policy).
- [Azure immutable storage](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview) and [container retention configuration](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-policy-configure-container-scope).
- [Supabase createBucket](https://supabase.com/docs/reference/javascript/file-buckets-createbucket) and [createSignedUrl](https://supabase.com/docs/reference/javascript/file-buckets-createsignedurl).
- [Supabase ownership](https://supabase.com/docs/guides/storage/security/ownership), [Storage path helpers](https://supabase.com/docs/guides/storage/schema/helper-functions), [RLS policy behavior](https://supabase.com/docs/guides/database/postgres/row-level-security), and [privileged API keys](https://supabase.com/docs/guides/getting-started/api-keys).
- [Supabase update](https://supabase.com/docs/reference/javascript/file-buckets-update), [move](https://supabase.com/docs/reference/javascript/file-buckets-move), [copy](https://supabase.com/docs/reference/javascript/file-buckets-copy), and [remove](https://supabase.com/docs/reference/javascript/file-buckets-remove).


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- s3: Amazon S3 documentation (unknown)
- r2: Cloudflare R2 documentation (unknown)
- gcs: Google Cloud Storage documentation (unknown)
- azure: Azure Blob documentation (unknown)
- supabase: Supabase Storage documentation (unknown)

Claims (full source mapping in the JSON block below):

- s3-default (REASONED; s3): New general purpose buckets/objects are private, Bucket owner enforced disables ACLs and all four bucket Block Public Access flags default enabled. Guide advice: inspect existing/account/organization settings.
- s3-public-block (REASONED; s3): AWS recommends that you turn on all four settings for block public access for your account, and also for each bucket to comply with AWS Security Hub Foundational Security Best Practices control S3.8. Guide advice: enable all four public-access flags at account and bucket. Most restrictive access-point/bucket/account/organization combination applies, but stored grants survive and can reactivate.
- s3-acl-migration (REASONED; s3): Migrate ACL grants/clients before BucketOwnerEnforced; no-ACL and bucket-owner-full-control uploads work, unsupported ACLs fail and stored ACLs are not erased.
- s3-readback (REASONED; s3): Read back account/bucket flags, ownership and attached policy IsPublic=false; missing policy differs from denied or failed inspection.
- s3-public-meaning (REASONED; s3): Wildcard-principal Allow is public without a qualifying fixed restriction; broad Deny is not a public grant.
- s3-analyzer (REASONED; s3): S3 external-access view needs account-level analyzers in each bucket Region; findings are asynchronous and archived findings need review, so an empty view proves no privacy.
- s3-app (REASONED; s3): Scope GetObject/PutObject to uploads/* and ListBucket through prefix conditions; omit unused write/list permissions and inspect additive effective grants.
- s3-transport (REASONED; s3): SecureTransport=false Deny covers bucket/objects; PrincipalIsAWSService=false avoids redacted-context service breakage without granting access.
- s3-endpoint (REASONED; s3): Optional SourceVpce Deny restricts all consumers to the chosen endpoint, including signed URLs, and can block console/integrations. Guide advice: establish recovery first.
- s3-presign (REASONED; s3): CLI GET presigning defaults 3600 seconds, maximum 604800; signer needs object permission and temporary credentials can expire sooner. Guide advice: use short explicit expiry.
- s3-signature-age (REASONED; s3): signatureAge above 600000 ms can deny a still-unexpired URL; credential revocation or effective policy denial stops access, without Azure-style stored access policies.
- s3-encryption (REASONED; s3): New writes receive SSE-S3 unless another supported mode applies; optional SSE-KMS needs key policy/permissions and default changes do not rewrite historical objects.
- s3-bucket-key (REASONED; s3): BucketKeyEnabled defaults disabled for general purpose buckets; enabling reduces KMS request costs and does not restrict public access.
- s3-versioning (REASONED; s3): Versioning defaults disabled; once enabled it can be suspended but cannot return to unversioned state.
- s3-lock (REASONED; s3): Object Lock requires versioning and cannot be disabled; versioning cannot then be suspended. Locks protect versions, not reads, new versions or delete markers.
- s3-retention (REASONED; s3): GOVERNANCE permits explicit authorized bypass; COMPLIANCE cannot be shortened/bypassed by ordinary admin or root. Guide advice: test before irreversible retention.
- s3-mfa-delete (REASONED; s3): Only bucket-owner root enables MFA Delete through CLI/API; it gates permanent version deletion and versioning changes, not reads, and conflicts with lifecycle configurations.
- s3-audit (REASONED; s3): Server access logging and CloudTrail object data events default off; management history is not an object log. Guide advice: enable independent log destinations and selected data events.
- s3-log-delivery (REASONED; s3): With ACLs disabled grant logging service PutObject on a constrained prefix; destination must share account/Region, lack Object Lock and avoid recursive logging; delivery is delayed.
- r2-routes (REASONED; r2): R2 defaults private. Guide advice: disable development r2.dev and review every custom/application route independently. Cloudflare's R2 documentation advises disabling public access to the r2.dev subdomain when using products like WAF or Cloudflare Access. Access/WAF on a custom domain does not protect an enabled r2.dev bypass.
- r2-tokens (REASONED; r2): Use bucket-scoped Object Read only/Read &amp; Write tokens; admin permissions are broader. Account/User ownership is separate from resource scope and secret key is shown once.
- r2-presign (REASONED; r2): SigV4 URLs support 1-604800 seconds with explicit expiresIn and work only on the S3 API domain, not custom domains.
- r2-cors (REASONED; r2): Dashboard CORS specifies exact origins, methods and headers; Wrangler format differs and CORS cannot stop a non-browser with a valid signature.
- r2-lifecycle (REASONED; r2): Default rule expires incomplete multipart uploads after seven days, not complete objects; object expiry is asynchronous, typically about 24 hours, and is not immediate revocation.
- gcs-uniform (REASONED; gcs): Uniform access disables ACLs and becomes irreversible after 90 consecutive days; CLI bucket creation defaults its flag false, so migrate ACL grants explicitly.
- gcs-public (REASONED; gcs): Google advises public access prevention if you know your data should never be exposed on the public internet. It advises enforcement at the highest possible level of your organization. Guide advice: enforce bucket/organization public-access prevention. Inherited API default needs effective organization enforcement. Public grants fail 412 and anonymous reads get 401/403; signed URLs remain usable.
- gcs-readback (REASONED; gcs): Boolean update flags enable uniform access and prevention; verify enabled=true and prevention=enforced in bucket description.
- gcs-conditions (REASONED; gcs): Prefix/time IAM conditions require uniform access; merge policy version 3 with current etag and required bindings, checking independent project grants.
- gcs-list (REASONED; gcs): Object-prefix conditions do not filter bucket-level objects.list. Guide advice: avoid an independent unrestricted listing grant when names are private.
- gcs-sign (REASONED; gcs): sign-url requires service-account signing and object permission, not ordinary user login alone; default 1h, system-managed maximum 12h, private-key/activated-account maximum 7d.
- gcs-tls (REASONED; gcs): Guide advice: use HTTPS and optionally deny TLS 1/1.1 through organization policy. This establishes no bucket HTTP-deny switch and excludes public objects served from Google Front End cache.
- gcs-encryption (REASONED; gcs): Google-managed encryption is default; CMEK needs compatible location and Storage service-agent encrypter/decrypter role before setting default key; only subsequent writes change absent rewrite.
- azure-anonymous (REASONED; azure): Resource Manager accounts and containers default private; account allowBlobPublicAccess=false overrides public containers, with Azure Policy available to audit/deny broader settings.
- azure-identity (REASONED; azure): Before denying Shared Key, grant and test narrow Entra Blob data roles; management-plane roles do not replace data permissions.
- azure-shared-key (REASONED; azure): Unset/null Shared Key permits use; false rejects account-key, service SAS and account SAS authorization but permits authorized user delegation SAS and does not prevent offline signing.
- azure-transport (REASONED; azure): Require supportsHttpsTrafficOnly and TLS1_2; CLI uses https-only/enableHttpsTrafficOnly. TLS 1.2 service minimum is documented from February 3, 2026.
- azure-network (REASONED; azure): Use defaultAction=Deny with narrow rules or publicNetworkAccess=Disabled for private endpoints; review exceptions and external SAS consumers.
- azure-private-endpoint (REASONED; azure): Approve blob private endpoint and private DNS while retaining normal Blob hostname; private endpoint alone leaves the public route available.
- azure-sas (REASONED; azure): Prefer user delegation SAS via login/as-user with least permissions, HTTPS, explicit start/expiry; maximum seven days and delegation-key lifetime both apply.
- azure-signer (REASONED; azure): Signer needs object data permission plus generateUserDelegationKey at account scope or above; a separate Blob Delegator role avoids broadening container data access.
- azure-sas-policy (REASONED; azure): Expiration Log default does not enforce and needs diagnostics; Block denies supported excess-duration/missing-start requests. Key creation times may require rotation first.
- azure-sas-exceptions (REASONED; azure): SAS expiration action excludes stored-policy service SAS and HDFS user-delegation requests; account policy cannot extend user-delegation seven-day maximum.
- azure-revoke (REASONED; azure): Stored policy revokes only associated service SAS; revoke-delegation-keys affects all account delegation keys with caching delays; account-key SAS needs rotation or Shared Key denial.
- azure-retention (REASONED; azure): Time-based container retention starts unlocked; locking prevents deletion/shortening irreversibly but permits extensions and does not restrict reads.
- supabase-private (REASONED; supabase): Buckets default public=false; public reads bypass access control while mutations still check it. A restrictive SELECT policy cannot protect public asset URLs.
- supabase-select (REASONED; supabase): Private Storage uses storage.objects RLS, not application-table policies; scope SELECT to bucket and owner JWT subject and review additive grants and service-created ownership.
- supabase-insert (REASONED; supabase): Uploads need separate INSERT checks for bucket, user UUID path and owner; without policies Storage grants no uploads.
- supabase-mutations (REASONED; supabase): Optional UPDATE checks existing and proposed bucket/owner state; upsert/move need SELECT+UPDATE, copy SELECT+INSERT and removal SELECT+DELETE.
- supabase-sign (REASONED; supabase): Authorize caller before createSignedUrl with explicit seconds; 3600 is an example. Public URL construction cannot authorize private reads; Auth-key rotation does not revoke Storage URLs.
- supabase-privileged (REASONED; supabase): Service-role/server secret keys bypass end-user restrictions and remain server-side; privileged signing endpoints must enforce bucket/object/caller access themselves.
- verify-s3 (REASONED; s3): Known-object authorized GET must return 200, same unsigned URL 403 after fixing public grants, then the saved 60-second URL must expire; errors or missing objects are inconclusive.
- verify-r2 (REASONED; r2): Compare the same fixture through signed S3 API, r2.dev and all custom routes; fixed development route cannot serve it and protected domain denies/challenges while authorized flow succeeds.
- verify-gcs (REASONED; gcs): Compare exposed anonymous fixture with enforced prevention 401/403 and a successful valid signed control; signed success does not mean prevention failed.
- verify-azure (REASONED; azure): Require anonymous denial and authorized success on the same blob; documented 401/409/403 depends on request/service version, so inspect errors and bytes.
- verify-supabase (REASONED; supabase): Public fixture URL serves bytes before privacy and returns an error afterwards while authorized private/signed download works; test actual user operation/bucket boundaries separately.
- verify-expiry (REASONED; s3, r2, gcs, azure, supabase): Guide advice: for every provider repeat the same saved short-lived GET URL before and after expiry, retaining a working object/identity control; do not substitute a fresh URL for the expiry test.
- verify-effective (REASONED; s3, r2, gcs, azure, supabase): Guide advice: inspect effective public-access settings and inherited grants with exposed fixtures. Inventory and deployed-bundle inspection remain unobserved.
- verify-scope-transport (REASONED; s3, r2, gcs, azure, supabase): Guide advice: compare allowed/forbidden prefixes, buckets, operations and time windows; test real HTTP/TLS/endpoint denials with positive controls, not local TLS-library failures.
- verify-revocation (REASONED; s3, azure, supabase): Repeat saved URLs after applicable revocation propagation; Azure Log/Block needs an unexpired excessive-duration fixture and exceptions, while Supabase Auth rotation is no Storage revocation.
- verify-encryption-retention (REASONED; s3, gcs, azure): Inspect new versus historical object encryption; compare unlocked deletion with retention and explicit governance bypass, and Azure editable versus locked policy with current ETags.
- verify-mfa-delete (REASONED; s3): Compare permanent deletion and versioning changes without MFA versus valid root MFA through CLI/API; unrelated failures do not establish enforcement.
- verify-signature-age (REASONED; s3): An older signature still within URL expiry must fail the age policy while a fresh URL to the same object succeeds.
- verify-audit-lifecycle (REASONED; s3, r2): Locate S3 fixture GET/PUT data events and access logs after delivery; observe R2 eventual expiry without equating its deadline to revocation.

````json
{
  "schema": 1,
  "checked": "2026-09-26",
  "documentation_checked": "2026-09",
  "body_sha256": "86f6eae634af8b17f497d16fc976f74cd176eb5a82aebcd8b3b826e7b3fa7b62",
  "components": {
    "s3": {
      "name": "Amazon S3 documentation",
      "basis": "unknown",
      "sources": {
        "se628d1970eb5": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingBucket.html",
        "s403772d7da93": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html",
        "s3402cc49aabf": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html",
        "sa1216f9e4a19": "https://docs.aws.amazon.com/cli/latest/reference/s3control/get-public-access-block.html",
        "sd883ca72fcc3": "https://docs.aws.amazon.com/cli/latest/reference/s3api/get-public-access-block.html",
        "s742ac34f928a": "https://docs.aws.amazon.com/cli/latest/reference/s3api/get-bucket-ownership-controls.html",
        "s42f66d943112": "https://docs.aws.amazon.com/cli/latest/reference/s3api/get-bucket-policy-status.html",
        "s1b0317b11178": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-analyzer.html",
        "sa45a1ad70632": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-policies-s3.html",
        "s15a0fd0f91bc": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html",
        "s75d763bbc87d": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html",
        "s492da65d00aa": "https://docs.aws.amazon.com/cli/latest/reference/s3/presign.html",
        "s3a070b6e701f": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html",
        "s2c093f4a6ecc": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-encryption.html",
        "s13bc14c030aa": "https://docs.aws.amazon.com/cli/latest/reference/s3api/put-bucket-encryption.html",
        "s1fd64086bfb0": "https://docs.aws.amazon.com/AmazonS3/latest/API/API_ServerSideEncryptionRule.html",
        "s4e5f400aef98": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html",
        "sd1400721c9b8": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html",
        "sb105a845c1ae": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html",
        "se3a6a0837037": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-configure.html",
        "seb4472df7637": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiFactorAuthenticationDelete.html",
        "saebd5e9383a5": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerLogs.html",
        "s3629ed4a70bb": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html",
        "sa284fcc5d680": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/enable-server-access-logging.html"
      }
    },
    "r2": {
      "name": "Cloudflare R2 documentation",
      "basis": "unknown",
      "sources": {
        "sb7a759b2ebe8": "https://developers.cloudflare.com/r2/buckets/public-buckets/",
        "s8d6c268180c2": "https://developers.cloudflare.com/r2/tutorials/cloudflare-access/",
        "sa2c9f0cbf3e8": "https://developers.cloudflare.com/r2/api/tokens/",
        "sb94531314aa1": "https://developers.cloudflare.com/r2/api/s3/presigned-urls/",
        "s148e84e6f9c5": "https://developers.cloudflare.com/r2/buckets/cors/",
        "se07bc6a61135": "https://developers.cloudflare.com/r2/buckets/object-lifecycles/"
      }
    },
    "gcs": {
      "name": "Google Cloud Storage documentation",
      "basis": "unknown",
      "sources": {
        "s42c2205b0738": "https://docs.cloud.google.com/storage/docs/uniform-bucket-level-access",
        "scda488e40bbb": "https://docs.cloud.google.com/storage/docs/using-uniform-bucket-level-access",
        "sd33bc897974f": "https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/create",
        "sb9d61cebffa0": "https://docs.cloud.google.com/storage/docs/public-access-prevention",
        "sc3765b42a898": "https://docs.cloud.google.com/storage/docs/using-public-access-prevention",
        "s457c739204db": "https://docs.cloud.google.com/storage/docs/json_api/v1/buckets",
        "sbcc8696a4e01": "https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/update",
        "sd970d5152bda": "https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/describe",
        "sdb7089445e31": "https://docs.cloud.google.com/storage/docs/access-control/iam",
        "sf76bc0245839": "https://docs.cloud.google.com/storage/docs/access-control/using-iam-permissions",
        "s685c316007d5": "https://docs.cloud.google.com/sdk/gcloud/reference/storage/sign-url",
        "sd1c119f40d43": "https://docs.cloud.google.com/storage/docs/access-control/signing-urls-with-helpers",
        "sfb023872a25b": "https://docs.cloud.google.com/docs/security/compliance/restrict-tls-versions",
        "s4f89c95012ff": "https://docs.cloud.google.com/storage/docs/encryption/default-keys",
        "s86e4b23db573": "https://docs.cloud.google.com/storage/docs/encryption/using-customer-managed-keys",
        "sabd7f559ae65": "https://docs.cloud.google.com/storage/docs/encryption/customer-managed-keys"
      }
    },
    "azure": {
      "name": "Azure Blob documentation",
      "basis": "unknown",
      "sources": {
        "sfd92831c28db": "https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent",
        "s4717f9763b79": "https://learn.microsoft.com/en-us/javascript/api/%40azure/arm-storage/storageaccountpropertiesupdateparameters?view=azure-node-latest",
        "scda1e91df2fe": "https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access",
        "seb224abe947c": "https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent",
        "s484800a6e4ba": "https://learn.microsoft.com/en-us/azure/storage/common/storage-require-secure-transfer",
        "se38a28ad1bae": "https://learn.microsoft.com/en-us/azure/storage/common/transport-layer-security-configure-migrate-to-tls2",
        "sc38fd7e9cefd": "https://learn.microsoft.com/en-us/azure/storage/common/storage-network-security",
        "sbd8fe80e3ff8": "https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints",
        "s67193cefbdea": "https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blob-user-delegation-sas-create-cli",
        "s3648b9b93183": "https://learn.microsoft.com/en-us/cli/azure/storage/blob?view=azure-cli-latest",
        "s6c70f60b7985": "https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas",
        "s353dcd86e363": "https://learn.microsoft.com/en-us/azure/storage/common/sas-expiration-policy",
        "s2ac1ebafc5e6": "https://learn.microsoft.com/en-us/rest/api/storageservices/define-stored-access-policy",
        "s4b9e1d3892dc": "https://learn.microsoft.com/en-us/cli/azure/storage/account?view=azure-cli-latest",
        "sb8cabf5ab8ba": "https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview",
        "s7dcf19862de9": "https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-policy-configure-container-scope",
        "s853e642c5356": "https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-configure"
      }
    },
    "supabase": {
      "name": "Supabase Storage documentation",
      "basis": "unknown",
      "sources": {
        "s1567fb838f20": "https://supabase.com/docs/guides/storage/buckets/fundamentals",
        "sd6febfd9d2f6": "https://supabase.com/docs/reference/javascript/file-buckets-createbucket",
        "s60e4fb6418a0": "https://supabase.com/docs/guides/storage/security/ownership",
        "s46cff2590323": "https://supabase.com/docs/guides/database/postgres/row-level-security",
        "sdba7d7b6dcf8": "https://supabase.com/docs/guides/storage/security/access-control",
        "s9e1484f46eff": "https://supabase.com/docs/guides/storage/schema/helper-functions",
        "s4473d833575f": "https://supabase.com/docs/reference/javascript/file-buckets-copy",
        "s759f4328cacd": "https://supabase.com/docs/reference/javascript/file-buckets-move",
        "s93f79ed28789": "https://supabase.com/docs/reference/javascript/file-buckets-remove",
        "s702e2dd69bbf": "https://supabase.com/docs/reference/javascript/file-buckets-createsignedurl",
        "sc29febbb230e": "https://supabase.com/docs/guides/storage/serving/downloads",
        "s65d5b8043bad": "https://supabase.com/docs/guides/getting-started/api-keys"
      }
    }
  },
  "claims": {
    "s3-default": {"text": "New general purpose buckets/objects are private, Bucket owner enforced disables ACLs and all four bucket Block Public Access flags default enabled. Guide advice: inspect existing/account/organization settings.", "components": ["s3"], "sources": ["s3:se628d1970eb5", "s3:s403772d7da93", "s3:s3402cc49aabf"], "status": "REASONED"},
    "s3-public-block": {"text": "AWS recommends that you turn on all four settings for block public access for your account, and also for each bucket to comply with AWS Security Hub Foundational Security Best Practices control S3.8. Guide advice: enable all four public-access flags at account and bucket. Most restrictive access-point/bucket/account/organization combination applies, but stored grants survive and can reactivate.", "components": ["s3"], "sources": ["s3:s3402cc49aabf"], "status": "REASONED"},
    "s3-acl-migration": {"text": "Migrate ACL grants/clients before BucketOwnerEnforced; no-ACL and bucket-owner-full-control uploads work, unsupported ACLs fail and stored ACLs are not erased.", "components": ["s3"], "sources": ["s3:s403772d7da93"], "status": "REASONED"},
    "s3-readback": {"text": "Read back account/bucket flags, ownership and attached policy IsPublic=false; missing policy differs from denied or failed inspection.", "components": ["s3"], "sources": ["s3:sa1216f9e4a19", "s3:sd883ca72fcc3", "s3:s742ac34f928a", "s3:s42f66d943112"], "status": "REASONED"},
    "s3-public-meaning": {"text": "Wildcard-principal Allow is public without a qualifying fixed restriction; broad Deny is not a public grant.", "components": ["s3"], "sources": ["s3:s3402cc49aabf"], "status": "REASONED"},
    "s3-analyzer": {"text": "S3 external-access view needs account-level analyzers in each bucket Region; findings are asynchronous and archived findings need review, so an empty view proves no privacy.", "components": ["s3"], "sources": ["s3:s1b0317b11178"], "status": "REASONED"},
    "s3-app": {"text": "Scope GetObject/PutObject to uploads/* and ListBucket through prefix conditions; omit unused write/list permissions and inspect additive effective grants.", "components": ["s3"], "sources": ["s3:sa45a1ad70632", "s3:s15a0fd0f91bc"], "status": "REASONED"},
    "s3-transport": {"text": "SecureTransport=false Deny covers bucket/objects; PrincipalIsAWSService=false avoids redacted-context service breakage without granting access.", "components": ["s3"], "sources": ["s3:s15a0fd0f91bc"], "status": "REASONED"},
    "s3-endpoint": {"text": "Optional SourceVpce Deny restricts all consumers to the chosen endpoint, including signed URLs, and can block console/integrations. Guide advice: establish recovery first.", "components": ["s3"], "sources": ["s3:s75d763bbc87d"], "status": "REASONED"},
    "s3-presign": {"text": "CLI GET presigning defaults 3600 seconds, maximum 604800; signer needs object permission and temporary credentials can expire sooner. Guide advice: use short explicit expiry.", "components": ["s3"], "sources": ["s3:s492da65d00aa", "s3:s3a070b6e701f"], "status": "REASONED"},
    "s3-signature-age": {"text": "signatureAge above 600000 ms can deny a still-unexpired URL; credential revocation or effective policy denial stops access, without Azure-style stored access policies.", "components": ["s3"], "sources": ["s3:s3a070b6e701f"], "status": "REASONED"},
    "s3-encryption": {"text": "New writes receive SSE-S3 unless another supported mode applies; optional SSE-KMS needs key policy/permissions and default changes do not rewrite historical objects.", "components": ["s3"], "sources": ["s3:s2c093f4a6ecc", "s3:s13bc14c030aa"], "status": "REASONED"},
    "s3-bucket-key": {"text": "BucketKeyEnabled defaults disabled for general purpose buckets; enabling reduces KMS request costs and does not restrict public access.", "components": ["s3"], "sources": ["s3:s1fd64086bfb0", "s3:s4e5f400aef98"], "status": "REASONED"},
    "s3-versioning": {"text": "Versioning defaults disabled; once enabled it can be suspended but cannot return to unversioned state.", "components": ["s3"], "sources": ["s3:sd1400721c9b8"], "status": "REASONED"},
    "s3-lock": {"text": "Object Lock requires versioning and cannot be disabled; versioning cannot then be suspended. Locks protect versions, not reads, new versions or delete markers.", "components": ["s3"], "sources": ["s3:sb105a845c1ae", "s3:se3a6a0837037"], "status": "REASONED"},
    "s3-retention": {"text": "GOVERNANCE permits explicit authorized bypass; COMPLIANCE cannot be shortened/bypassed by ordinary admin or root. Guide advice: test before irreversible retention.", "components": ["s3"], "sources": ["s3:sb105a845c1ae"], "status": "REASONED"},
    "s3-mfa-delete": {"text": "Only bucket-owner root enables MFA Delete through CLI/API; it gates permanent version deletion and versioning changes, not reads, and conflicts with lifecycle configurations.", "components": ["s3"], "sources": ["s3:seb4472df7637"], "status": "REASONED"},
    "s3-audit": {"text": "Server access logging and CloudTrail object data events default off; management history is not an object log. Guide advice: enable independent log destinations and selected data events.", "components": ["s3"], "sources": ["s3:saebd5e9383a5", "s3:s3629ed4a70bb"], "status": "REASONED"},
    "s3-log-delivery": {"text": "With ACLs disabled grant logging service PutObject on a constrained prefix; destination must share account/Region, lack Object Lock and avoid recursive logging; delivery is delayed.", "components": ["s3"], "sources": ["s3:sa284fcc5d680"], "status": "REASONED"},
    "r2-routes": {"text": "R2 defaults private. Guide advice: disable development r2.dev and review every custom/application route independently. Cloudflare's R2 documentation advises disabling public access to the r2.dev subdomain when using products like WAF or Cloudflare Access. Access/WAF on a custom domain does not protect an enabled r2.dev bypass.", "components": ["r2"], "sources": ["r2:sb7a759b2ebe8", "r2:s8d6c268180c2"], "status": "REASONED"},
    "r2-tokens": {"text": "Use bucket-scoped Object Read only/Read & Write tokens; admin permissions are broader. Account/User ownership is separate from resource scope and secret key is shown once.", "components": ["r2"], "sources": ["r2:sa2c9f0cbf3e8"], "status": "REASONED"},
    "r2-presign": {"text": "SigV4 URLs support 1-604800 seconds with explicit expiresIn and work only on the S3 API domain, not custom domains.", "components": ["r2"], "sources": ["r2:sb94531314aa1"], "status": "REASONED"},
    "r2-cors": {"text": "Dashboard CORS specifies exact origins, methods and headers; Wrangler format differs and CORS cannot stop a non-browser with a valid signature.", "components": ["r2"], "sources": ["r2:s148e84e6f9c5"], "status": "REASONED"},
    "r2-lifecycle": {"text": "Default rule expires incomplete multipart uploads after seven days, not complete objects; object expiry is asynchronous, typically about 24 hours, and is not immediate revocation.", "components": ["r2"], "sources": ["r2:se07bc6a61135"], "status": "REASONED"},
    "gcs-uniform": {"text": "Uniform access disables ACLs and becomes irreversible after 90 consecutive days; CLI bucket creation defaults its flag false, so migrate ACL grants explicitly.", "components": ["gcs"], "sources": ["gcs:s42c2205b0738", "gcs:scda488e40bbb", "gcs:sd33bc897974f"], "status": "REASONED"},
    "gcs-public": {"text": "Google advises public access prevention if you know your data should never be exposed on the public internet. It advises enforcement at the highest possible level of your organization. Guide advice: enforce bucket/organization public-access prevention. Inherited API default needs effective organization enforcement. Public grants fail 412 and anonymous reads get 401/403; signed URLs remain usable.", "components": ["gcs"], "sources": ["gcs:sb9d61cebffa0", "gcs:sc3765b42a898", "gcs:s457c739204db"], "status": "REASONED"},
    "gcs-readback": {"text": "Boolean update flags enable uniform access and prevention; verify enabled=true and prevention=enforced in bucket description.", "components": ["gcs"], "sources": ["gcs:sbcc8696a4e01", "gcs:sd970d5152bda", "gcs:scda488e40bbb"], "status": "REASONED"},
    "gcs-conditions": {"text": "Prefix/time IAM conditions require uniform access; merge policy version 3 with current etag and required bindings, checking independent project grants.", "components": ["gcs"], "sources": ["gcs:sdb7089445e31", "gcs:sf76bc0245839"], "status": "REASONED"},
    "gcs-list": {"text": "Object-prefix conditions do not filter bucket-level objects.list. Guide advice: avoid an independent unrestricted listing grant when names are private.", "components": ["gcs"], "sources": ["gcs:sdb7089445e31"], "status": "REASONED"},
    "gcs-sign": {"text": "sign-url requires service-account signing and object permission, not ordinary user login alone; default 1h, system-managed maximum 12h, private-key/activated-account maximum 7d.", "components": ["gcs"], "sources": ["gcs:s685c316007d5", "gcs:sd1c119f40d43"], "status": "REASONED"},
    "gcs-tls": {"text": "Guide advice: use HTTPS and optionally deny TLS 1/1.1 through organization policy. This establishes no bucket HTTP-deny switch and excludes public objects served from Google Front End cache.", "components": ["gcs"], "sources": ["gcs:sfb023872a25b"], "status": "REASONED"},
    "gcs-encryption": {"text": "Google-managed encryption is default; CMEK needs compatible location and Storage service-agent encrypter/decrypter role before setting default key; only subsequent writes change absent rewrite.", "components": ["gcs"], "sources": ["gcs:s4f89c95012ff", "gcs:s86e4b23db573", "gcs:sabd7f559ae65"], "status": "REASONED"},
    "azure-anonymous": {"text": "Resource Manager accounts and containers default private; account allowBlobPublicAccess=false overrides public containers, with Azure Policy available to audit/deny broader settings.", "components": ["azure"], "sources": ["azure:sfd92831c28db", "azure:s4717f9763b79"], "status": "REASONED"},
    "azure-identity": {"text": "Before denying Shared Key, grant and test narrow Entra Blob data roles; management-plane roles do not replace data permissions.", "components": ["azure"], "sources": ["azure:scda1e91df2fe"], "status": "REASONED"},
    "azure-shared-key": {"text": "Unset/null Shared Key permits use; false rejects account-key, service SAS and account SAS authorization but permits authorized user delegation SAS and does not prevent offline signing.", "components": ["azure"], "sources": ["azure:seb224abe947c"], "status": "REASONED"},
    "azure-transport": {"text": "Require supportsHttpsTrafficOnly and TLS1_2; CLI uses https-only/enableHttpsTrafficOnly. TLS 1.2 service minimum is documented from February 3, 2026.", "components": ["azure"], "sources": ["azure:s484800a6e4ba", "azure:se38a28ad1bae"], "status": "REASONED"},
    "azure-network": {"text": "Use defaultAction=Deny with narrow rules or publicNetworkAccess=Disabled for private endpoints; review exceptions and external SAS consumers.", "components": ["azure"], "sources": ["azure:sc38fd7e9cefd"], "status": "REASONED"},
    "azure-private-endpoint": {"text": "Approve blob private endpoint and private DNS while retaining normal Blob hostname; private endpoint alone leaves the public route available.", "components": ["azure"], "sources": ["azure:sbd8fe80e3ff8"], "status": "REASONED"},
    "azure-sas": {"text": "Prefer user delegation SAS via login/as-user with least permissions, HTTPS, explicit start/expiry; maximum seven days and delegation-key lifetime both apply.", "components": ["azure"], "sources": ["azure:s67193cefbdea", "azure:s3648b9b93183"], "status": "REASONED"},
    "azure-signer": {"text": "Signer needs object data permission plus generateUserDelegationKey at account scope or above; a separate Blob Delegator role avoids broadening container data access.", "components": ["azure"], "sources": ["azure:s6c70f60b7985"], "status": "REASONED"},
    "azure-sas-policy": {"text": "Expiration Log default does not enforce and needs diagnostics; Block denies supported excess-duration/missing-start requests. Key creation times may require rotation first.", "components": ["azure"], "sources": ["azure:s353dcd86e363"], "status": "REASONED"},
    "azure-sas-exceptions": {"text": "SAS expiration action excludes stored-policy service SAS and HDFS user-delegation requests; account policy cannot extend user-delegation seven-day maximum.", "components": ["azure"], "sources": ["azure:s353dcd86e363"], "status": "REASONED"},
    "azure-revoke": {"text": "Stored policy revokes only associated service SAS; revoke-delegation-keys affects all account delegation keys with caching delays; account-key SAS needs rotation or Shared Key denial.", "components": ["azure"], "sources": ["azure:s2ac1ebafc5e6", "azure:s6c70f60b7985", "azure:s4b9e1d3892dc", "azure:seb224abe947c"], "status": "REASONED"},
    "azure-retention": {"text": "Time-based container retention starts unlocked; locking prevents deletion/shortening irreversibly but permits extensions and does not restrict reads.", "components": ["azure"], "sources": ["azure:sb8cabf5ab8ba", "azure:s7dcf19862de9"], "status": "REASONED"},
    "supabase-private": {"text": "Buckets default public=false; public reads bypass access control while mutations still check it. A restrictive SELECT policy cannot protect public asset URLs.", "components": ["supabase"], "sources": ["supabase:s1567fb838f20", "supabase:sd6febfd9d2f6"], "status": "REASONED"},
    "supabase-select": {"text": "Private Storage uses storage.objects RLS, not application-table policies; scope SELECT to bucket and owner JWT subject and review additive grants and service-created ownership.", "components": ["supabase"], "sources": ["supabase:s60e4fb6418a0", "supabase:s46cff2590323"], "status": "REASONED"},
    "supabase-insert": {"text": "Uploads need separate INSERT checks for bucket, user UUID path and owner; without policies Storage grants no uploads.", "components": ["supabase"], "sources": ["supabase:sdba7d7b6dcf8", "supabase:s9e1484f46eff"], "status": "REASONED"},
    "supabase-mutations": {"text": "Optional UPDATE checks existing and proposed bucket/owner state; upsert/move need SELECT+UPDATE, copy SELECT+INSERT and removal SELECT+DELETE.", "components": ["supabase"], "sources": ["supabase:sdba7d7b6dcf8", "supabase:s4473d833575f", "supabase:s759f4328cacd", "supabase:s93f79ed28789"], "status": "REASONED"},
    "supabase-sign": {"text": "Authorize caller before createSignedUrl with explicit seconds; 3600 is an example. Public URL construction cannot authorize private reads; Auth-key rotation does not revoke Storage URLs.", "components": ["supabase"], "sources": ["supabase:s702e2dd69bbf", "supabase:sc29febbb230e"], "status": "REASONED"},
    "supabase-privileged": {"text": "Service-role/server secret keys bypass end-user restrictions and remain server-side; privileged signing endpoints must enforce bucket/object/caller access themselves.", "components": ["supabase"], "sources": ["supabase:s65d5b8043bad"], "status": "REASONED"},
    "verify-s3": {"text": "Known-object authorized GET must return 200, same unsigned URL 403 after fixing public grants, then the saved 60-second URL must expire; errors or missing objects are inconclusive.", "components": ["s3"], "sources": ["s3:s3a070b6e701f", "s3:s3402cc49aabf"], "status": "REASONED", "verify": [1]},
    "verify-r2": {"text": "Compare the same fixture through signed S3 API, r2.dev and all custom routes; fixed development route cannot serve it and protected domain denies/challenges while authorized flow succeeds.", "components": ["r2"], "sources": ["r2:sb7a759b2ebe8", "r2:s8d6c268180c2"], "status": "REASONED", "verify": [2]},
    "verify-gcs": {"text": "Compare exposed anonymous fixture with enforced prevention 401/403 and a successful valid signed control; signed success does not mean prevention failed.", "components": ["gcs"], "sources": ["gcs:sb9d61cebffa0", "gcs:sc3765b42a898"], "status": "REASONED", "verify": [2]},
    "verify-azure": {"text": "Require anonymous denial and authorized success on the same blob; documented 401/409/403 depends on request/service version, so inspect errors and bytes.", "components": ["azure"], "sources": ["azure:sfd92831c28db", "azure:s853e642c5356"], "status": "REASONED", "verify": [2]},
    "verify-supabase": {"text": "Public fixture URL serves bytes before privacy and returns an error afterwards while authorized private/signed download works; test actual user operation/bucket boundaries separately.", "components": ["supabase"], "sources": ["supabase:s1567fb838f20", "supabase:sdba7d7b6dcf8"], "status": "REASONED", "verify": [2]},
    "verify-expiry": {"text": "Guide advice: for every provider repeat the same saved short-lived GET URL before and after expiry, retaining a working object/identity control; do not substitute a fresh URL for the expiry test.", "components": ["s3", "r2", "gcs", "azure", "supabase"], "sources": ["s3:s3a070b6e701f", "r2:sb94531314aa1", "gcs:s685c316007d5", "azure:s67193cefbdea", "supabase:sc29febbb230e"], "status": "REASONED", "verify": [2]},
    "verify-effective": {"text": "Guide advice: inspect effective public-access settings and inherited grants with exposed fixtures. Inventory and deployed-bundle inspection remain unobserved.", "components": ["s3", "r2", "gcs", "azure", "supabase"], "sources": ["s3:s1b0317b11178", "r2:sb7a759b2ebe8", "gcs:sc3765b42a898", "azure:sfd92831c28db", "supabase:s65d5b8043bad"], "status": "REASONED"},
    "verify-scope-transport": {"text": "Guide advice: compare allowed/forbidden prefixes, buckets, operations and time windows; test real HTTP/TLS/endpoint denials with positive controls, not local TLS-library failures.", "components": ["s3", "r2", "gcs", "azure", "supabase"], "sources": ["s3:s15a0fd0f91bc", "r2:s148e84e6f9c5", "gcs:sfb023872a25b", "azure:sbd8fe80e3ff8", "supabase:sdba7d7b6dcf8"], "status": "REASONED"},
    "verify-revocation": {"text": "Repeat saved URLs after applicable revocation propagation; Azure Log/Block needs an unexpired excessive-duration fixture and exceptions, while Supabase Auth rotation is no Storage revocation.", "components": ["s3", "azure", "supabase"], "sources": ["s3:s3a070b6e701f", "azure:s353dcd86e363", "supabase:sc29febbb230e"], "status": "REASONED", "verify": [2]},
    "verify-encryption-retention": {"text": "Inspect new versus historical object encryption; compare unlocked deletion with retention and explicit governance bypass, and Azure editable versus locked policy with current ETags.", "components": ["s3", "gcs", "azure"], "sources": ["s3:s2c093f4a6ecc", "s3:s13bc14c030aa", "s3:sb105a845c1ae", "gcs:sabd7f559ae65", "azure:s7dcf19862de9"], "status": "REASONED"},
    "verify-mfa-delete": {"text": "Compare permanent deletion and versioning changes without MFA versus valid root MFA through CLI/API; unrelated failures do not establish enforcement.", "components": ["s3"], "sources": ["s3:seb4472df7637"], "status": "REASONED"},
    "verify-signature-age": {"text": "An older signature still within URL expiry must fail the age policy while a fresh URL to the same object succeeds.", "components": ["s3"], "sources": ["s3:s3a070b6e701f"], "status": "REASONED"},
    "verify-audit-lifecycle": {"text": "Locate S3 fixture GET/PUT data events and access logs after delivery; observe R2 eventual expiry without equating its deadline to revocation.", "components": ["s3", "r2"], "sources": ["s3:s3629ed4a70bb", "s3:sa284fcc5d680", "r2:se07bc6a61135"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
