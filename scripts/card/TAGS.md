# SecureConfig.ai link-preview tags

- og:title: `Home | SecureConfig.ai` on the home page; scripts/build-site.py writes `<page title> | SecureConfig.ai` on every indexable page
- og:description: Guides your AI assistant follows so that every deployment decision is the secure one.
- og:image:alt: SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.
- Image URL: https://secureconfig.ai/images/secureconfig-card.png
- Download for review: https://card-review.auditthis.pages.dev/card-review/secureconfig/card.png
- card.png SHA-256: d75bca77a18040fc318a639de2675172d28ef019fe26762df93ef1c45cd07a0e (112966 bytes)

## Tag block for the page head

```html
<link rel="canonical" href="https://secureconfig.ai/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SecureConfig.ai">
<meta property="og:url" content="https://secureconfig.ai/">
<meta property="og:title" content="Home | SecureConfig.ai">
<meta property="og:description" content="Guides your AI assistant follows so that every deployment decision is the secure one.">
<meta property="og:image" content="https://secureconfig.ai/images/secureconfig-card.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Home | SecureConfig.ai">
<meta name="twitter:description" content="Guides your AI assistant follows so that every deployment decision is the secure one.">
<meta name="twitter:image" content="https://secureconfig.ai/images/secureconfig-card.png">
<meta name="twitter:image:alt" content="SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.">
```

## Instructions

Instructions for the SecureConfig.ai agent: download card.png from the branch preview at https://card-review.auditthis.pages.dev/card-review/secureconfig/card.png and verify that its SHA-256 equals the card.png SHA-256 recorded above (d75bca77a18040fc318a639de2675172d28ef019fe26762df93ef1c45cd07a0e). Commit it to the SecureConfig.ai site as images/secureconfig-card.png, so that it is served at https://secureconfig.ai/images/secureconfig-card.png. Add the tag block above to the head of every page, with canonical and og:url set to that page's own URL and og:title and twitter:title set to that page's title followed by ` | SecureConfig.ai`, as scripts/build-site.py writes them. After deployment, verify that https://secureconfig.ai/images/secureconfig-card.png returns HTTP 200 with Content-Type image/png and the same SHA-256. The sources for regeneration are card.html and illustration.svg in this folder, rendered by scripts/card/build-sibling-cards.js on the card-review branch of the auditthis.ai repository.
