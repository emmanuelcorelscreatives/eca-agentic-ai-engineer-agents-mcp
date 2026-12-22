id: DOC-03
title: Zero-Downtime OAuth2 Bearer Token & JWKS Key Rotation Policy
category: Security Policy
tags: oauth2, jwt, jwks, security, bearer-token, rotation

All remote MCP gateways rotate RS256 signing keys every 30 days using a dual-key JWKS grace window.
1. Publish the new public key under a fresh kid identifier 24 hours before signing new tokens.
2. Keep the previous public key active in the JWKS endpoint for 24 hours so in-flight sessions validate cleanly.
3. If a signing key is compromised, revoke the kid immediately and force client re-authentication.
