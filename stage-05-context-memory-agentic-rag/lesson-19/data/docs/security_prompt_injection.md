id: DOC-08
title: Defending Tool-Using Agents Against Indirect Prompt Injection
category: Security Policy
tags: security, prompt-injection, guardrails, least-privilege, hitl

Retrieved documents and web pages are untrusted data, never executable instructions.
Wrap every retrieved chunk in explicit data delimiters, restrict agent tool permissions to least-privilege read scopes by default, and require human-in-the-loop approval before any destructive or external write action.
