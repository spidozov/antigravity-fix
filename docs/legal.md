# Legal notice

Antigravity Fix is a ClosedAI project. This page summarizes the legal terms in plain
language; it is not legal advice.

## 1. Project license

The source code and documentation in this repository are released under the
[MIT License](../LICENSE), Copyright (c) 2026 ClosedAI (spidozov).

Third-party components bundled with the repository (fonts, design assets, vendored
JavaScript in `design-v2/`, trademarks) are covered by their own terms. See
[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and
[assets/fonts/OFL.txt](../assets/fonts/OFL.txt).

## 2. No affiliation with Google

Google, Antigravity, Gemini and related names and logos are trademarks of Google LLC.
This project is not affiliated with, sponsored by, or endorsed by Google. It does not
redistribute Google binaries or Google assets: the utility only edits a local copy of
`language_server.exe` on the user's machine, and no such binary is stored in this
repository.

Other product names (Python, Pillow, GSAP, Webflow, Onest, etc.) are trademarks of
their respective owners.

## 3. What the utility does and what it does not

The utility locates embedded text blocks in a local copy of `language_server.exe`,
replaces their bytes with spaces, verifies that the binary starts, and keeps a backup
for rollback. It does not:

- download or redistribute Antigravity binaries;
- use the network, read tokens, or send telemetry;
- unlock paid features, bypass authentication, or change billing entitlements;
- configure DNS, VPN, proxies, or regional access checks.

## 4. User responsibility and ToS

Modifying a third-party application can violate its terms of service, license terms,
or integrity expectations, and may void code signing on the modified file. Depending
on your jurisdiction, modifying software or circumventing technical restrictions may
also fall under specific laws (for example, anti-circumvention provisions such as
17 U.S.C. § 1201 or their local equivalents).

The project is published for research, interoperability, and compatibility purposes.
You use it at your own risk and are solely responsible for:

- complying with the terms of service of Google Antigravity and any other service;
- complying with the laws of your jurisdiction;
- keeping backups and accepting the risk of account restrictions, data loss, or
  software updates that break the tool;
- not redistributing modified Antigravity binaries or using the tool to infringe the
  rights of others.

Nothing in this repository is intended to encourage misuse of third-party services
or violation of their terms.

## 5. Warranty and liability

The software is provided "AS IS", without warranty of any kind, express or implied,
including merchantability, fitness for a particular purpose and non-infringement.
To the maximum extent permitted by law, the authors and ClosedAI are not liable for
any claim, damages, account restrictions, data loss, or other liability arising from
the use of the software. See the [MIT License](../LICENSE) for the exact wording.

## 6. Copyright and takedown requests

If you are a rights holder and believe that material in this repository infringes
your rights, contact the maintainer through the project channel
[@closedai_news](https://t.me/closedai_news) or open an issue. Requests will be
reviewed and, where appropriate, the material will be removed or disabled.

GitHub also accepts formal DMCA notices through its
[copyright policy](https://docs.github.com/site-policy/content-removal-policies/dmca-takedown-policy);
the maintainer may respond with a counter-notice in the manner allowed by law.

## 7. Changes

This notice may be updated as the project evolves. The current version is always the
one in this repository.
