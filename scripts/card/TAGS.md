# SecureConfig.ai link-preview tags

- og:title: `Home | SecureConfig.ai` on the home page; scripts/build-site.py writes `<page title> | SecureConfig.ai` on every indexable page
- og:description: Deployment exposure guides for AI-assisted projects: TLS, identity, MFA, secrets, and network controls for web apps, AI infrastructure, and the services behind them.
- og:image:alt: SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.
- Image URL: https://secureconfig.ai/images/secureconfig-card.png
- Build: `node .baseline/build_card.js --data scripts/card/card-site-card.toml --out <folder>`, then copy secureconfig-card.png from that folder to site/images/
- secureconfig-card.png SHA-256: 650e5425579f352b9b8da6d533b7c89322d9eeb858766d00039822b1b840b02d (165345 bytes)
- Rebuild check: building card-site-card.toml at a8da7a99 with .baseline/build_card.js gave this same SHA-256.

## Tag block for the page head

```html
<link rel="canonical" href="https://secureconfig.ai/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SecureConfig.ai">
<meta property="og:url" content="https://secureconfig.ai/">
<meta property="og:title" content="Home | SecureConfig.ai">
<meta property="og:description" content="Deployment exposure guides for AI-assisted projects: TLS, identity, MFA, secrets, and network controls for web apps, AI infrastructure, and the services behind them.">
<meta property="og:image" content="https://secureconfig.ai/images/secureconfig-card.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Home | SecureConfig.ai">
<meta name="twitter:description" content="Deployment exposure guides for AI-assisted projects: TLS, identity, MFA, secrets, and network controls for web apps, AI infrastructure, and the services behind them.">
<meta name="twitter:image" content="https://secureconfig.ai/images/secureconfig-card.png">
<meta name="twitter:image:alt" content="SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network.">
```

## Instructions

Instructions for the SecureConfig.ai agent: build the card with `node .baseline/build_card.js --data scripts/card/card-site-card.toml --out <folder>`. Copy secureconfig-card.png from that folder to site/images/, so that it is served at https://secureconfig.ai/images/secureconfig-card.png. Check that its SHA-256 equals the secureconfig-card.png SHA-256 recorded above (650e5425579f352b9b8da6d533b7c89322d9eeb858766d00039822b1b840b02d). Add the tag block above to the head of every page, with canonical and og:url set to that page's own URL and og:title and twitter:title set to that page's title followed by ` | SecureConfig.ai`, as scripts/build-site.py writes them. After deployment, verify that https://secureconfig.ai/images/secureconfig-card.png returns HTTP 200 with Content-Type image/png and the same SHA-256. The build reads every input listed under Regeneration inputs below.

## Regeneration inputs

.baseline/build_card.js renders the card in the centred layout and reads these files:

- Data file: scripts/card/card-site-card.toml
- Illustration: scripts/card/illustration.svg
- Fonts: .baseline/card-fonts/Inter-Regular.otf, Inter-Bold.otf and Inter-ExtraBold.otf
- Favicon: site/assets/baseline/logos/secureconfig-favicon.svg
- Palettes: none; the builder reads palettes.css only for a logo, and this data file names no logo.

card.html in this folder is the previous card's source and is not a build input.
