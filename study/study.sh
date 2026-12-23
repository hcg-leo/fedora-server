#!/bin/sh
set -e
cd "$(dirname "$0")/.."
users=caddy/config/study
name=$2

case $name in
    '' | *[!a-z0-9]*) echo "study.sh add|remove name (lowercase letters and numbers only)"; exit 1 ;;
esac

case $1 in
    add)
        pass=$(tr -dc a-z0-9 < /dev/urandom | head -c $((26 - ${#name} % 3)))
        hash=$(docker compose exec -T caddy caddy hash-password --plaintext "$pass")
        touch "$users"
        chmod 600 "$users"
        sed -i "/^$name /d" "$users"
        echo "$name $hash" >> "$users"
        ;;
    remove)
        sed -i "/^$name /d" "$users"
        rm -f "study/data/$name.json"
        ;;
    *) echo "study.sh add|remove name"; exit 1 ;;
esac

docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile
[ "$1" = remove ] || echo "https://study.hcg-leo.duckdns.org/?key=$(printf %s "$name:$pass" | base64)"
