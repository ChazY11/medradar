#!/bin/bash
# 修 tc 上的 authorized_keys：删掉格式不对的行，再把 tc2 的公钥按标准格式追加一次。
set -uo pipefail
AK=/root/.ssh/authorized_keys
cp "$AK" "$AK.bak.$(date +%s)"

echo "=== 修前 ==="
awk '{print NR": fields="NF": "substr($0,1,60)}' "$AK"

# 只保留字段数 >= 2 且能被 ssh-keygen 解析的行
TMP=$(mktemp)
while IFS= read -r line; do
  [ -z "$line" ] && continue
  echo "$line" > /tmp/_one.pub
  if ssh-keygen -l -f /tmp/_one.pub >/dev/null 2>&1; then
    printf '%s\n' "$line" >> "$TMP"
  else
    echo "  丢弃无法解析的行: $(printf '%s' "$line" | cut -c1-50)"
  fi
done < "$AK"

# 追加 tc2 的公钥（如果还没有）
if [ -f /tmp/tc_pull.pub ]; then
  BODY=$(awk '{print $2}' /tmp/tc_pull.pub)
  if grep -qF "$BODY" "$TMP"; then
    echo "  tc2 公钥已在"
  else
    printf 'restrict,from="119.45.119.164" %s\n' "$(cat /tmp/tc_pull.pub)" >> "$TMP"
    echo "  已追加 tc2 公钥"
  fi
fi

mv "$TMP" "$AK"
chmod 600 "$AK"
echo "=== 修后 ==="
awk '{print NR": fields="NF": "substr($0,1,50)}' "$AK"
rm -f /tmp/_one.pub
