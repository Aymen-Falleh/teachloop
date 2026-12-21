# Security

## How TeachLoop is meant to run

TeachLoop is a local tool for one person. It has **no login**, so:

- Run it only on your own computer. It listens on `127.0.0.1` only. Don't put it on a server
  or open its port to a network.
- Don't teach it with private or secret data: training examples are uploaded to your
  Kaggle account for each round. Kaggle jobs are created as private.
- Keep your Kaggle token in `~/.kaggle/`, readable only by you. Never put it in `.env`
  or in the repo.

The app refuses requests that pose as another host name and requests from other websites.
The model server behind it needs a new secret each time it starts. The
[threat model](THREAT_MODEL.md) lists the risks and what handles each one.

## Report a problem

Please don't open a public issue for a security problem. Use GitHub's
[private vulnerability reporting](https://github.com/Aymen-Falleh/teachloop/security/advisories/new)
instead. Say what you found, how to reproduce it and what an attacker could do with it.
You'll get an answer within a week.

Only the latest version on `main` gets fixes.
