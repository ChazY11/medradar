# Audit 19 — rounds 180–189

Nineteenth audit. The ten rounds before it were about handing the product over: one threshold instead of two, the
exports completed, a manual build wired into the nightly, server-only files brought into the repo, the second public
endpoint published, dataset ages in one table. This audit asked the question those rounds were circling:

> if someone else took over tomorrow, **which steps exist only in my head?**

## 1. What the question turned up

Three things, in ascending order of how much they would cost a successor.

**a) The runbook describes a deployment that is not the one running.**
`docs/radar/LAUNCH_001_RUNBOOK.md` documents `releases/<sha>` + an `app` symlink, `deploy_radar.sh`, and the ledger
backup. It does not mention `reference_slim.db`, `public_tunnel.sh`, `rising_terms.py`, the drift tool, or the second
tunnel. Reality: releases are named `intel-v4-…` and most deploys are a tarball copied over that tree.

**b) `DEPLOYED_SHA` had been lying for 37 commits.**

```
DEPLOYED_SHA   ecb10dae…   (2026-11-21)
HEAD           ff0bbe5f…   (2026-11-29, and 37 commits deployed in between)
```

The cause is not a bug in the file: `deploy/scripts/deploy_radar.sh` writes it correctly. The cause is that the
deploys since have been done by hand, and the hand path never touched the stamp. A stale answer here is worse than
none, because it looks authoritative.

**c) A misspelled unit was running beside the correct one.**

```
medaradar-radar-tunnel.service   (extra "a")  enabled, active
medradar-radar-tunnel.service                 enabled, active
```

Two `cloudflared` processes, two quick tunnels, both wrappers writing the **same** `cloudflare_url.txt`. Whichever
wrote last owned the address the page showed, so the other endpoint was invisible - and this is also why several
attempts to fix "the tunnel" this session appeared not to take effect.

## 2. What was done

- `docs/radar/OPS.md`: layout, units, the two deploy paths (and which one writes the stamp), where each dataset comes
  from, the four self-checks, the gate, and a short "已知会骗人的地方" section. Written from measurements, not intent.
- `tools/deploy_stamp.py`: records a deploy, and `--check` compares the stamp with the release directory's age so a
  skipped stamp is visible.
- Nightly gained a `deploy stamp` step: older than a week → warn, reported on `/sources` the next night.
- The duplicate unit was stopped, disabled and removed (kept at `/root/removed-medaradar-radar-tunnel.service.*`).
  One `cloudflared` process remains, address `https://ranking-figures-presents-holiday.trycloudflare.com`, 401
  without the gate and 200 in 0.36 s with it.
- A test asserts OPS.md names every unit in the drift manifest, and that the misspelling cannot come back.

## 3. The honest limit of this audit

OPS.md is a **snapshot**. It will drift exactly the way the runbook did, and nothing in it prevents that - only the
one test (unit names) is enforced. The structural answer is to generate the file from the manifest, the units and
the nightly script; that is not what was built, and it should not be claimed as done.

## 4. What the next audit should ask

1. Which parts of OPS.md are facts a machine already knows (units, nightly steps, dataset paths)? Those can be
   generated and diffed; the prose cannot.
2. `/sources` shows the dataset inventory; does anything show the **stamp**? A reader asking "what version is this"
   should not have to ssh in.
3. The `/root/removed-*` convention: is there anything else on this host that is running and unreferenced that a
   `systemctl` sweep would miss, the way the three intel scripts were missed?
