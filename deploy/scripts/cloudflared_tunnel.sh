#!/bin/sh
# The second public endpoint: a Cloudflare quick tunnel, recorded the same way as the localhost.run one.
#
# Why two tunnels
# ---------------
# localhost.run is an outbound SSH connection to a relay on its own domain; verified reachable from the operator's
# network in China (401 in 0.67 s, the alpha gate answering). trycloudflare.com resolves to anycast addresses that
# the same network could not reach when measured, but it works from outside China - so it is kept as the address to
# give a colleague abroad, and the /sources page states which is which rather than implying both are equivalent.
#
# What this wrapper adds
# ----------------------
# cloudflared prints its assigned hostname on stderr once, then says nothing again. Without capturing it the
# address existed only in the journal, which is why it never appeared on the page. Here it is written to URL_FILE
# and appended to HISTORY_FILE exactly like the localhost.run script does, so the page can read both.
set -u
TARGET=${TARGET:-http://127.0.0.1:8791}
URL_FILE=${URL_FILE:-/srv/medradar/data/radar/cloudflare_url.txt}
HISTORY_FILE=${HISTORY_FILE:-/srv/medradar/data/radar/cloudflare_url_history.tsv}
HISTORY_KEEP=${HISTORY_KEEP:-40}
BIN=${BIN:-/usr/local/bin/cloudflared}

"$BIN" tunnel --no-autoupdate --url "$TARGET" 2>&1 | while IFS= read -r line; do
  printf '%s %s\n' "$(date -Is)" "$line"
  case "$line" in
    *https://*.trycloudflare.com*)
      NEW_URL=$(printf '%s' "$line" | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | head -1)
      [ -n "$NEW_URL" ] || continue
      OLD_URL=$(cat "$URL_FILE" 2>/dev/null || true)
      printf '%s\n' "$NEW_URL" > "$URL_FILE"
      if [ "$NEW_URL" != "$OLD_URL" ]; then
        printf '%s\t%s\n' "$(date -Is)" "$NEW_URL" >> "$HISTORY_FILE" 2>/dev/null || true
        tail -n "$HISTORY_KEEP" "$HISTORY_FILE" > "$HISTORY_FILE.tmp" 2>/dev/null && \
          mv "$HISTORY_FILE.tmp" "$HISTORY_FILE" 2>/dev/null || true
      fi
      ;;
  esac
done
