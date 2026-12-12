---
title: Choose a VPS for a self-hosted VPN
description: Compare network routes, latency and bandwidth for VPN exits and relays. Test a VPS address before paying for a longer term.
sidebar:
  label: Choosing hosting
---

Meridian configures the server correctly, but it can't change where the server lives. A perfect Reality setup on an address that your users' network blocks still doesn't connect. This page helps you pick and test hosting before you spend much on it.

You rent two kinds of servers, and they have different needs:

- **Exit**: carries all traffic to the open internet. It should be outside the censored country.
- **Relay**: a small TCP forwarder in front of an exit, see [Relay nodes](/en/relay/). It needs a clean address that users can reach, and little else.

## Why small private fleets survive longer

Large VPN services are blocked by their traffic signatures and by the subnets they use. Small private fleets often last longer: they have few users, attract less attention, and, with a suitable Reality camouflage target, look like ordinary HTTPS sites. A block on the hosting subnet can still take down every address in it.

## What to look at

**Address and network reputation.** Censors can block or throttle a single IP, a subnet, or everything from one hosting network. A September 2026 wave in Russia blocked whole hosting subnets, including neighboring customers who never ran a VPN. A bad neighbor can make your address unusable too. A smaller host in a less obvious location often lasts longer, but a host that everyone recommends stops being obscure. Test the actual address; a provider's name is not enough. Mobile networks are stricter than home connections: the same IP can work on a home line and fail on every mobile operator.

**Location and latency.** Pick a country with good routing to your users, close enough for low latency. Measure from the users' own network, not from your laptop abroad. Use `meridian check` before you deploy to see how the server reaches its camouflage target.

**Bandwidth and fair use.** "Unlimited" usually comes with a fair-use clause, often at several terabytes a month, and some hosts shape cheap or free plans to a low speed. Read the terms, and check the port speed you'll really get. A relay carries as much traffic as the users send through it, so size it the same way.

**IPv4.** Plan on a public IPv4 address, and expect to pay extra for it on some hosts. Some tools, such as `meridian scan`, work on IPv4 only.

**Payment and account.** Choose a provider whose payment methods and signup requirements you are comfortable with, and keep the account details separate from your personal accounts if privacy matters. Hourly billing is worth more than a small discount, because it lets you test cheaply.

**Clean OS and root access.** Meridian expects a fresh Debian or Ubuntu server with SSH key login. Avoid hosts that preinstall control panels or firewalls you don't control.

## Test the IP before you pay a lot

1. Ask for a test address **before paying**. If that is unavailable, rent the smallest plan with **hourly billing** or a refund window and test as soon as you receive it.
2. Run `meridian check IP` for the pre-flight checks: camouflage target, port 443, outside reachability, OS, disk, and clock.
3. Deploy, then run `meridian test` and `meridian test --probe` **from inside the network your users are on**, on both a home connection and a mobile one. `--probe` also reports whether the server IP or the camouflage SNI looks blocked. Results from outside the censored network prove very little.
4. Compare a small HTTPS page with a download larger than **32 KB from the same server**. On a burned subnet, TLS can complete normally and a small page can load, while a larger transfer stalls after roughly **16 KB**. A successful handshake or ping does not rule this out. Use a provider's test page before buying, or test your deployed server immediately afterward.
5. Leave it running for a few days and test again. Some addresses work at first and get throttled later.
6. If it fails, try a different subnet or provider and repeat the tests. Another address in the same burned subnet may fail in exactly the same way.

Public multi-city ping services can help check reachability from inside Russia. The service learns the address you test, and ping cannot prove that TLS transfers work. Submit the address directly to the test service; never paste your server IP into public chats.

For how DPI, active probing, and 16–24 KB byte-count throttling work — and how each Meridian layer responds — see [How blocking works](/en/how-blocking-works/). When a server stops working after it was fine, see [IP blocked recovery](/en/recovery/).

## Hosting field reports

**Subnet reachability changes fast.** These are community field reports, not endorsements or guarantees for every address a provider sells. Test your own IP on your users' networks.

| Use | Reports |
|-----|---------|
| Exits reported reachable | **Webdock**, **noez**, **FirstVDS Netherlands**. noez was reported clean, but a bad neighbor can still burn its subnet. |
| Exits reported burned or risky | **DigitalOcean**: the roughly 16 KB TLS block. **gcore Almaty**: addresses already banned when allocated. **Yandex Cloud**: addresses often already blocked. |
| Russian relay candidates in use | **cloud.ru**, **Selectel**, **RUVDS**, **JustHost**, **FirstVDS**, **VDSina**, **Timeweb**. Availability under mobile whitelists depends on the particular subnet and operator. |
| Kazakhstan candidates in use | **hoster.kz**, **Selectel**. Check routes from your users and from any relay separately. |

## Where not to put an exit

An exit inside Russia is fragile. The host operates under local rules, can see and act on your server, and reports from Russian hosts describe identity verification and takedowns of VPN servers. Keep exits abroad. Meridian's domestic relays are Realm port forwarders: they forward encrypted bytes and run no VPN software.

## Domestic relays carry risk

A relay on a domestic host helps when foreign IPs are blocked, but the person who rents it carries the risk. It is rented in their name, under local law, and the host can ask for identity checks or end the service. The relay only forwards TCP that is encrypted end to end between the client and the exit, so the host sees client and exit addresses and traffic volume, not the content. Abuse complaints about what users do online go to the exit's provider.

The “Antifraud 3.0” draft published on **1 October 2026** would require Russian hosters to identify clients and ask what their servers are for, and bar VPN hosters from Russian hosting for a year; the earliest proposed entry into force is **March 2028**.

## Don't depend on one path

Blocks change quickly, so plan for them:

- Deploy with the defaults (Reality, XHTTP, and Hysteria2), and add [domain mode](/en/domain-mode/) so XHTTP and WSS travel through Cloudflare.
- Keep a second exit at a different provider and network (`meridian node add`), so one blocked address range doesn't take everything down.
- Add a relay for networks that block your exit's address.

Every client's subscription lists all of them, and apps that use the Xray JSON or Mihomo subscription switch paths automatically.

## Camouflage target

The host's network also shapes the best camouflage target. Pick an ordinary site with TLS 1.3 and HTTP/2 that plausibly belongs next to your server: `meridian scan` finds candidates in the server's own neighborhood. Meridian refuses `apple.com` and `icloud.com` because their networks (ASNs) don't match VPS providers, and `www.microsoft.com` because its certificate chain is too large for Reality to pass traffic. Avoid conspicuous or novelty SNIs such as `max.ru`. See [Choosing a camouflage target](/en/deploy/#choosing-a-camouflage-target).
