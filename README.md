# fedora server config

self hosting some stuff, all custom, and all [nord theme](https://github.com/nordtheme/nord)

```
.
├── caddy
│   └── caddyfile
├── compose.yml
├── .env.example
├── forgejo
│   ├── app.ini.example
│   └── forgejo
│       └── gitea
│           └── public
│               └── assets
│                   └── css
│                       └── theme-nord.css
├── .gitignore
├── jellyfin
│   ├── config
│   │   └── config
│   │       └── branding.xml
│   └── mediabar.js
├── LICENSE
├── README.md
└── study
    ├── study.py
    └── study.sh
```

> `git rm -r --cached .` `git add .` and `git ls-files | tree --fromfile .` to make the cool tree

## pre-install

### ignore lid closing

```
sudo mkdir -p /etc/systemd/logind.conf.d
sudo nano /etc/systemd/logind.conf.d/login.conf
```

```
[Login]
HandleLidSwitch=ignore
```

### hostname

```
sudo hostnamectl set-hostname fedora-server
```

### disable SElinux, for both jellyfin and qbittorrent work together - i will find better solution later

```
sudo grubby --update-kernel ALL --args="selinux=0"
```

```
sudo reboot
```

## install

```
sudo dnf install neovim git -y
git clone https://github.com/hcg-leo/fedora-server ~/fedora-server
```

### docker

```
sudo dnf config-manager addrepo --from-repofile https://download.docker.com/linux/fedora/docker-ce.repo
```

```
sudo dnf install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin -y
```

```
sudo systemctl enable --now docker
```

### router

forward ports 80 and 443 to the server at http://192.168.1.254/

### settings

```
cd ~/fedora-server
mkdir -p qbittorrent/downloads jellyfin/media/admin/{movies,music,shows} forgejo/forgejo/gitea/conf
cp forgejo/app.ini.example forgejo/forgejo/gitea/conf/app.ini
cp .env.example .env
chmod 600 .env
nvim .env
```

get the wireguard key from https://account.protonvpn.com/downloads wireguard configuration, or whatever vpn provider you use

### start everything

```
sudo docker compose up -d
```

run it again after changing compose.yml or .env. after changing the caddyfile, mediabar.js, branding.xml or study.py, restart them

```
sudo docker compose restart caddy jellyfin study
```

## update

```
cd ~/fedora-server
git pull
sudo docker compose pull
sudo docker compose up -d
```

## first time

### jellyfin

configure user spaces yourself sorry

the media bar needs the media bar and file transformation plugins. its settings are in jellyfin/mediabar.js, its look is at the end of branding.xml

### qbittorrent

get the temporary web ui password

```
sudo docker compose logs qbittorrent
```

Settings --> Web UI --> Authentication - tick "bypass authentication for clients on localhost", then change your password

Settings --> BitTorrent - uncheck "torrent queueing"

Settings --> Advanced --> Network Interface - select tun0 to bind your VPN

```
sudo docker compose up -d --force-recreate gluetun qbittorrent
```

test at https://ipleak.net/ with their torrent address detection

### forgejo

```
sudo docker compose exec -u git forgejo forgejo admin user create --admin --username hcg-leo --password 'password' --email 'email'
```

then go to https://forgejo.hcg-leo.duckdns.org/user/settings

for an open with zed option, add this at https://forgejo.hcg-leo.duckdns.org/admin/config/settings

```
zed = zed://git/clone?repo={url}
```

### webdav for obsidian sync

config for the remotely save plugin:
- server address: https://webdav.hcg-leo.duckdns.org
- run on startup: 1 second
- save on sync: enabled

### study graphs

adding someone, which prints their invite link

```
sudo sh study/study.sh add leo
```

removing someone

```
sudo sh study/study.sh remove leo
```
